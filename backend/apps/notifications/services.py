from django.conf import settings
from django.db import transaction

from apps.core.models import StoreSettings

from .models import Notification

TRACK = "Track it: {site}/order/{number}?token={token}"
TEMPLATES = {
    "verify_account": ("Your verification code", "Your {store} verification code is {code}. It expires in 10 minutes."),
    "password_reset": ("Reset your password", "Your {store} password reset code is {code}. It expires in 10 minutes."),
    "order_confirmation": ("Order {number} confirmed", "Thank you. Order {number} for Rs {total} is confirmed. " + TRACK),
    "payment_success": ("Payment received for {number}", "We received Rs {total} for order {number}."),
    "payment_failed": ("Payment failed for {number}", "Your payment for {number} did not go through. Retry: {site}/order/{number}?token={token}"),
    "order_shipped": ("Order {number} has shipped", "Order {number} is on its way with {carrier}, tracking {tracking}. " + TRACK),
    "order_delivered": ("Order {number} delivered", "Order {number} has been delivered. We hope you love it."),
    "order_cancelled": ("Order {number} cancelled", "Order {number} has been cancelled. Any amount paid will be refunded. " + TRACK),
    "refund_processed": ("Refund for {number}", "A refund of Rs {amount} for order {number} has been processed."),
    "abandoned_cart": ("You left something behind", "Your bag at {store} is waiting: {site}/cart\nStop these reminders: {site}/cart?reminders=off"),
    "back_in_stock": ("Back in stock: {product}", "{product} is available again: {site}/products/{slug}"),
    "newsletter_welcome": ("Welcome to {store}", "Thank you for subscribing. Unsubscribe: {site}/unsubscribe?token={token}"),
    "low_stock": ("Low stock alert", "These items are low or out of stock:\n{lines}"),
    "support_reply": ("Re: {subject}", "{reply}"),
}
WHATSAPP_TEMPLATES = {"order_confirmation", "order_shipped", "order_delivered"}


def notify(template, *, user=None, email="", phone="", context=None, sensitive=False, dedupe=None):
    """Queue email (and SMS when there is no email, or for key order events)."""
    ctx = {"store": StoreSettings.load().store_name, "site": settings.SITE_URL, **(context or {})}
    subject, body = (t.format(**ctx) for t in TEMPLATES[template])
    email = email or (user.email if user else "") or ""
    phone = phone or (user.phone if user else "") or ""
    targets = []
    if email:
        targets.append(("email", email))
    if phone and (not email or template in ("order_confirmation", "order_shipped")):
        targets.append(("sms", phone))
    if phone and template in WHATSAPP_TEMPLATES and settings.TWILIO_WHATSAPP_FROM:
        targets.append(("whatsapp", phone))
    for channel, to in targets:
        key = f"{dedupe}:{channel}" if dedupe else None
        defaults = {"user": user, "channel": channel, "to": to, "template": template,
                    "subject": subject[:200], "body": body, "sensitive": sensitive}
        if key:
            row, created = Notification.objects.get_or_create(dedupe_key=key, defaults=defaults)
        else:
            row, created = Notification.objects.create(**defaults), True
        if created:
            from .tasks import deliver

            transaction.on_commit(lambda pk=row.pk: deliver.delay(pk))
