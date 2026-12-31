import logging
from datetime import timedelta

import requests
from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from .models import Notification
from .services import notify

log = logging.getLogger(__name__)


def _send(n):
    if n.channel == "email":
        send_mail(n.subject, n.body, settings.DEFAULT_FROM_EMAIL, [n.to])
        return
    sender = settings.TWILIO_SMS_FROM if n.channel == "sms" else settings.TWILIO_WHATSAPP_FROM
    if not (settings.TWILIO_ACCOUNT_SID and sender):
        if settings.DEBUG:
            log.warning("[%s to %s] %s", n.channel, n.to, n.body)
        else:
            raise RuntimeError(f"{n.channel} provider is not configured")
        return
    to = n.to if n.channel == "sms" else f"whatsapp:{n.to}"
    if n.channel == "whatsapp" and not sender.startswith("whatsapp:"):
        sender = f"whatsapp:{sender}"
    requests.post(
        f"https://api.twilio.com/2010-04-01/Accounts/{settings.TWILIO_ACCOUNT_SID}/Messages.json",
        data={"To": to, "From": sender, "Body": n.body},
        auth=(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN), timeout=10).raise_for_status()


@shared_task
def deliver(pk):
    with transaction.atomic():
        n = Notification.objects.select_for_update(skip_locked=True).filter(pk=pk).exclude(status="sent").first()
        if not n:
            return
        n.attempts += 1
        try:
            _send(n)
            n.status, n.error = "sent", ""
            if n.sensitive:
                n.body = "[redacted]"
        except Exception as e:  # recorded and retried by retry_failed
            log.warning("Notification %s failed: %s", pk, type(e).__name__)
            n.status, n.error = "failed", str(e)[:300]
        n.save()


@shared_task
def retry_failed():
    since = timezone.now() - timedelta(days=1)
    for pk in Notification.objects.filter(status__in=("failed", "queued"), attempts__lt=5,
                                          created_at__gt=since).values_list("pk", flat=True)[:200]:
        deliver(pk)


@shared_task
def abandoned_carts():
    from apps.cart.models import Cart

    now = timezone.now()
    carts = Cart.objects.filter(
        reminder_consent=True, reminder_sent_at=None, updated_at__lt=now - timedelta(hours=4),
        updated_at__gt=now - timedelta(days=7), items__saved_for_later=False).distinct()
    for cart in carts[:200]:
        email = cart.email or (cart.user.email if cart.user else "")
        if email:
            notify("abandoned_cart", user=cart.user, email=email)
        Cart.objects.filter(pk=cart.pk).update(reminder_sent_at=now)


@shared_task
def back_in_stock(variant_id):
    from apps.inventory.models import Inventory
    from apps.marketing.models import StockAlert

    if not Inventory.objects.filter(variant_id=variant_id, on_hand__gt=F("reserved")).exists():
        return
    for a in StockAlert.objects.filter(variant_id=variant_id, notified_at=None)\
            .select_related("variant__product"):
        notify("back_in_stock", email=a.email, context={
            "product": str(a.variant), "slug": a.variant.product.slug})
        a.notified_at = timezone.now()
        a.save()


@shared_task
def low_stock_digest():
    from apps.inventory.models import Inventory

    if not settings.ADMIN_ALERT_EMAIL:
        return
    low = Inventory.objects.filter(on_hand__lte=F("reserved") + F("low_stock_threshold"),
                                   variant__is_active=True).select_related("variant__product")[:200]
    if low:
        notify("low_stock", email=settings.ADMIN_ALERT_EMAIL, context={
            "lines": "\n".join(f"{i.variant.sku}: {i.available} left" for i in low)})


@shared_task
def apply_sales():
    from apps.marketing.services import sync_sales

    sync_sales()
