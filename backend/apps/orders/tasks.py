import logging

from celery import shared_task
from django.utils import timezone

from apps.shipping import providers

from . import services
from .models import Order, Refund, Shipment

log = logging.getLogger(__name__)


@shared_task
def process_refund(refund_id):
    services.send_refund(refund_id)


@shared_task
def retry_refunds():
    for pk in Refund.objects.filter(status__in=("pending", "failed")).values_list("pk", flat=True)[:100]:
        services.send_refund(pk)


@shared_task
def expire_pending_orders():
    """Release stock held by unpaid orders, unless the gateway says they were in fact paid."""
    n = 0
    for order in Order.objects.filter(status="pending_payment", expires_at__lt=timezone.now())[:200]:
        try:
            if services.reconcile(order):
                continue
            services.cancel(order, note="Payment not completed in time")
            n += 1
        except Exception:
            log.exception("Could not expire %s", order.number)
    return n


@shared_task
def sync_shipments():
    if not providers.shiprocket_enabled():
        return
    for s in Shipment.objects.filter(status__in=("booked", "in_transit", "out_for_delivery"))\
            .exclude(tracking_number="")[:200]:
        try:
            status = providers.map_status(providers.track(s.tracking_number))
            if status:
                services.courier_update(s, status)
        except Exception:
            log.exception("Tracking failed for %s", s.tracking_number)
