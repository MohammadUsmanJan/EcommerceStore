"""Order lifecycle. Every state change locks the order row first, so webhooks, the browser
callback, the expiry job and staff actions cannot act on stale state."""
import logging
from datetime import timedelta

import requests
from django.db import IntegrityError, transaction
from django.db.models import F as models_F
from django.utils import timezone

from apps.cart.models import Cart, CartItem, CouponRedemption
from apps.cart.pricing import claim_coupon, price
from apps.cart.services import cart_items, problem_with
from apps.catalog.models import Product
from apps.core.models import StoreSettings
from apps.core.money import ZERO
from apps.inventory import services as stock
from apps.notifications.services import notify

from .gateways import gateway, to_paise
from .models import (Order, OrderEvent, OrderItem, Payment, PaymentTransaction, Refund, ReturnRequest,
                     Shipment, ShipmentEvent, Status)

log = logging.getLogger(__name__)


class CheckoutError(Exception):
    status = 409


TRANSITIONS = {
    "pending_payment": {"confirmed", "cancelled"},
    "confirmed": {"processing", "packed", "cancelled"},
    "processing": {"packed", "cancelled"},
    "packed": {"shipped", "cancelled"},
    "shipped": {"out_for_delivery", "delivered", "returned"},
    "out_for_delivery": {"delivered", "returned"},
    "delivered": {"return_requested"},
    "return_requested": {"returned", "delivered"},
    "returned": {"refunded"},
    "cancelled": {"refunded"},
    "refunded": set(),
}
CUSTOMER_CANCELLABLE = {"pending_payment", "confirmed", "processing"}


def _locked(order):
    return Order.objects.select_for_update().get(pk=order.pk)


def _tell(order, template, **context):
    notify(template, user=order.user, email=order.email, phone=order.phone,
           context={"number": order.number, "total": order.total, "token": order.access_token, **context},
           dedupe=f"{template}:{order.pk}")


def _set_status(order, status, note="", actor=None):
    order.status = status
    order.save()
    OrderEvent.objects.create(order=order, status=status, note=note, actor=actor)


# --- checkout ---------------------------------------------------------------

def create_order(*, cart, user, email, phone, address, payment_method, key):
    existing = Order.objects.filter(idempotency_key=key).first()
    if existing:
        return existing
    try:
        with transaction.atomic():
            return _create_order(cart, user, email, phone, address, payment_method, key)
    except IntegrityError:
        existing = Order.objects.filter(idempotency_key=key).first()
        if existing:
            return existing
        raise
    except stock.OutOfStock as e:
        raise CheckoutError(f"{e.variant.product.name} ({e.variant.label}) just sold out.")


def _create_order(cart, user, email, phone, address, payment_method, key):
    cfg = StoreSettings.load()
    cart = Cart.objects.select_for_update().get(pk=cart.pk)
    items = cart_items(cart)
    if not items:
        raise CheckoutError("Your bag is empty.")
    for item in items:
        if problem_with(item):
            raise CheckoutError(f"{item.variant.product.name}: {problem_with(item)}.")
    # An abandoned attempt from this bag must not keep holding stock.
    for old in Order.objects.filter(cart_id_ref=cart.pk, status="pending_payment"):
        cancel(old, note="Replaced by a new checkout", quiet=True)

    country = address.get("country", "IN")
    q = price([(i.variant, i.quantity) for i in items], coupon=cart.coupon, pincode=address["pincode"],
              country=country, payment_method=payment_method, user=user, email=email, phone=phone)
    if cart.coupon and q["coupon_error"]:
        raise CheckoutError(q["coupon_error"])
    delivery = q["delivery"]
    if not delivery["serviceable"]:
        raise CheckoutError(delivery["message"])
    if payment_method == "cod":
        if not delivery["cod_available"]:
            raise CheckoutError("Cash on Delivery is not available for this address.")
        if q["total"] > cfg.cod_max_order:
            raise CheckoutError(f"Cash on Delivery is limited to orders up to ₹{cfg.cod_max_order:.0f}.")

    order = Order.objects.create(
        user=user, cart_id_ref=cart.pk, idempotency_key=key, email=email, phone=phone,
        payment_method=payment_method, shipping_address=address,
        coupon_code=cart.coupon.code if cart.coupon else "",
        subtotal=q["subtotal"], discount=q["discount"], tax_included=q["tax_included"],
        shipping_fee=q["shipping"], cod_fee=q["cod_fee"], total=q["total"],
        weight_grams=sum(i.variant.product.weight_grams * i.quantity for i in items),
        estimated_delivery=delivery["eta_to"],
        expires_at=timezone.now() + timedelta(minutes=cfg.reservation_minutes))
    for line in q["lines"]:
        v = line["variant"]
        img = next(iter(v.product.images.all()), None)
        OrderItem.objects.create(
            order=order, variant=v, name=v.product.name, option=v.label, sku=v.sku,
            category=v.product.category.name, hsn_code=v.product.hsn_code,
            image=img.image.url if img else "", quantity=line["quantity"], unit_price=line["unit_price"],
            discount=line["discount"], tax_rate=line["tax_rate"], tax=line["tax"], total=line["total"])
    OrderEvent.objects.create(order=order, status=Status.PENDING_PAYMENT, note="Order placed")
    if cart.coupon:
        if not claim_coupon(cart.coupon):
            raise CheckoutError("This code has been fully used.")
        CouponRedemption.objects.create(coupon=cart.coupon, order=order, email=email, phone=phone)
    stock.reserve(order)
    if payment_method == "cod":
        order.payment_status = "cod_due"
        _confirm(order, "Cash on Delivery")
    return order


def start_payment(order):
    """Open (or reuse) the gateway order. One gateway order accepts repeated attempts."""
    with transaction.atomic():
        order = _locked(order)
        if order.status != "pending_payment":
            raise CheckoutError("This order is not awaiting payment.")
        if order.expires_at and order.expires_at < timezone.now():
            raise CheckoutError("This order has expired. Please check out again.")
        gw = gateway()
        payment = order.payments.filter(provider=gw.name, gateway_order_id__isnull=False).first()
        if not payment:
            try:
                gateway_order_id = gw.create_order(order.total, order.number)
            except requests.RequestException:
                log.exception("Gateway order creation failed for %s", order.number)
                raise CheckoutError("The payment service is not responding. Please retry.")
            payment = Payment.objects.create(
                order=order, provider=gw.name, amount=order.total, gateway_order_id=gateway_order_id)
    return payment


# --- payment results --------------------------------------------------------

def apply_payment(entity, source):
    """Single entry point for a gateway payment object, from callback, webhook or reconcile."""
    with transaction.atomic():
        payment = Payment.objects.filter(gateway_order_id=entity.get("order_id")).first()
        if not payment:
            return None
        order = _locked(payment.order)
        payment = Payment.objects.get(pk=payment.pk)
        status, pid = entity.get("status"), entity.get("id")
        PaymentTransaction.objects.create(payment=payment, kind=f"{source}:{status}", payload={
            k: entity.get(k) for k in ("id", "order_id", "amount", "status", "method", "error_description")})
        if status == "captured":
            _captured(order, payment, entity)
        elif status == "failed" and payment.status != "captured":
            payment.status = "failed"
            payment.save()
            if order.status == "pending_payment":
                order.payment_status = "failed"
                order.save(update_fields=["payment_status"])
                notify("payment_failed", user=order.user, email=order.email, phone=order.phone,
                       context={"number": order.number, "token": order.access_token},
                       dedupe=f"payment_failed:{pid}")
        elif status in ("authorized", "created", "pending") and payment.status != "captured":
            payment.status = "pending"
            payment.save()
            if order.status == "pending_payment":
                order.payment_status = "pending"
                order.save(update_fields=["payment_status"])
        return Order.objects.get(pk=order.pk)


def _captured(order, payment, entity):
    pid = entity["id"]
    if payment.status in ("captured", "refunded"):
        if payment.gateway_payment_id != pid:  # customer was charged twice: return the second charge
            _duplicate_refund(order, payment, entity)
        return
    if int(entity.get("amount", 0)) != to_paise(payment.amount):
        log.error("Amount mismatch on %s: %s", order.number, entity.get("amount"))
        return
    payment.status, payment.gateway_payment_id = "captured", pid
    payment.method = entity.get("method", "")[:30]
    payment.save()
    if order.status == "pending_payment":
        try:
            with transaction.atomic():
                order.payment_status = "paid"
                _confirm(order, "Payment received")
            return
        except stock.OutOfStock:
            order.refresh_from_db()
    elif order.status not in ("cancelled", "refunded"):
        order.payment_status = "paid"
        order.save(update_fields=["payment_status"])
        return
    # Money arrived after the order lapsed and the stock is gone: give it back.
    order.payment_status = "refund_pending"
    if order.status not in ("cancelled", "refunded"):
        stock.release(order, "sold out before payment arrived")
        _release_coupon(order)
        _set_status(order, "cancelled", "Sold out before payment arrived; refunding in full")
    else:
        order.save(update_fields=["payment_status"])
    request_refund(order, payment, payment.amount, "Order lapsed before payment", f"late-{payment.pk}")


def _duplicate_refund(order, payment, entity):
    extra, created = Payment.objects.get_or_create(
        gateway_payment_id=entity["id"],
        defaults={"order": order, "provider": payment.provider, "status": "captured",
                  "amount": payment.amount})
    if created:
        request_refund(order, extra, extra.amount, "Duplicate payment", f"dup-{entity['id']}")


def _confirm(order, note):
    stock.commit(order)
    order.expires_at = None
    _set_status(order, "confirmed", note)
    for item in order.items.all():
        Product.objects.filter(variants__pk=item.variant_id).update(
            sales_count=models_F("sales_count") + item.quantity)
        CartItem.objects.filter(cart_id=order.cart_id_ref, variant_id=item.variant_id,
                                saved_for_later=False).delete()
    Cart.objects.filter(pk=order.cart_id_ref).update(coupon=None)
    _tell(order, "order_confirmation")
    if order.payment_method == "online":
        _tell(order, "payment_success")


def verify_callback(order, gateway_order_id, payment_id, signature):
    """Browser returns from checkout. Trust nothing but the signature and the gateway's own record."""
    payment = order.payments.filter(gateway_order_id=gateway_order_id).first()
    if not payment:
        raise CheckoutError("Unknown payment.")
    gw = gateway(payment.provider)
    if not gw.verify_payment_signature(gateway_order_id, payment_id, signature):
        raise CheckoutError("Payment could not be verified.")
    try:
        entity = gw.fetch_payment(payment_id)
        if entity.get("status") == "authorized":
            entity = gw.capture(payment_id, to_paise(payment.amount))
    except requests.RequestException:
        log.exception("Could not fetch payment %s", payment_id)
        return order  # the webhook or reconcile job will finish it
    if entity.get("order_id") != gateway_order_id:
        raise CheckoutError("Payment does not belong to this order.")
    return apply_payment(entity, "callback")


def reconcile(order):
    """Ask the gateway before giving up on an unpaid order."""
    for payment in order.payments.filter(gateway_order_id__isnull=False):
        for entity in gateway(payment.provider).order_payments(payment.gateway_order_id):
            if entity.get("status") == "captured":
                apply_payment(entity, "reconcile")
                return True
    return False


# --- cancel, returns, refunds ------------------------------------------------

def _release_coupon(order):
    r = CouponRedemption.objects.select_for_update().filter(order=order, released=False).first()
    if r:
        r.released = True
        r.save()
        type(r.coupon).objects.filter(pk=r.coupon_id, used_count__gt=0).update(
            used_count=models_F("used_count") - 1)


@transaction.atomic
def cancel(order, note="", actor=None, quiet=False):
    order = _locked(order)
    if order.status == "cancelled":
        return order
    if "cancelled" not in TRANSITIONS[order.status]:
        raise CheckoutError("This order can no longer be cancelled.")
    was_pending = order.status == "pending_payment"
    if was_pending:
        stock.release(order, "cancelled")
    else:
        stock.restock(order, "order cancelled", actor)
        for item in order.items.all():
            Product.objects.filter(variants__pk=item.variant_id, sales_count__gte=item.quantity).update(
                sales_count=models_F("sales_count") - item.quantity)
    _release_coupon(order)
    paid = order.payments.filter(status="captured").first()
    order.payment_status = "refund_pending" if paid else "void"
    order.expires_at = None
    _set_status(order, "cancelled", note or "Cancelled", actor)
    if paid:
        request_refund(order, paid, paid.amount, "Order cancelled", f"cancel-{order.pk}")
    if not quiet:
        _tell(order, "order_cancelled")
    return order


def request_refund(order, payment, amount, reason, key):
    """Record the refund in the current transaction; send it only after commit."""
    refund, created = Refund.objects.get_or_create(key=key, defaults={
        "order": order, "payment": payment, "amount": amount, "reason": reason,
        "status": "pending" if payment else "manual"})
    if created and payment:
        from .tasks import process_refund

        transaction.on_commit(lambda: process_refund.delay(refund.pk))
    return refund


def send_refund(refund_id):
    with transaction.atomic():
        refund = Refund.objects.select_for_update().get(pk=refund_id)
        if refund.status not in ("pending", "failed") or not refund.payment:
            return refund
        try:
            res = gateway(refund.payment.provider).refund(
                refund.payment.gateway_payment_id, refund.amount, refund.key)
        except requests.RequestException:
            log.exception("Refund %s failed; will retry", refund.key)
            refund.status = "failed"
            refund.save()
            return refund
        refund.gateway_refund_id = res["id"]
        refund.status = "processing"
        refund.save()
    if res.get("status") == "processed":
        refund_processed(refund.gateway_refund_id)
    return refund


@transaction.atomic
def refund_processed(gateway_refund_id):
    refund = Refund.objects.filter(gateway_refund_id=gateway_refund_id).first()
    if not refund:
        return
    order = _locked(refund.order)
    refund = Refund.objects.get(pk=refund.pk)
    if refund.status == "processed":
        return
    refund.status = "processed"
    refund.save()
    _after_refund(order, refund)


def _after_refund(order, refund):
    captured = sum((p.amount for p in order.payments.filter(status__in=("captured", "refunded"))), ZERO)
    done = sum((r.amount for r in order.refunds.filter(status="processed")), ZERO)
    if refund.payment and refund.amount >= refund.payment.amount:
        refund.payment.status = "refunded"
        refund.payment.save()
    if refund.reason == "Duplicate payment":
        _tell(order, "refund_processed", amount=refund.amount)
        return
    order.payment_status = "refunded" if done >= captured else "partially_refunded"
    if done >= captured and order.status in ("cancelled", "returned"):
        _set_status(order, "refunded", f"₹{refund.amount} refunded")
    else:
        order.save(update_fields=["payment_status"])
    _tell(order, "refund_processed", amount=refund.amount)


def refund_failed(gateway_refund_id):
    """The bank rejected it: hand it to staff to pay by another route."""
    Refund.objects.filter(gateway_refund_id=gateway_refund_id).exclude(status="processed").update(status="manual")


@transaction.atomic
def mark_refund_done(refund, actor):
    """For Cash on Delivery orders: staff transferred the money outside the gateway."""
    order = _locked(refund.order)
    refund = Refund.objects.get(pk=refund.pk)
    if refund.status != "manual":
        raise CheckoutError("Only manual refunds can be marked as paid.")
    refund.status = "processed"
    refund.save()
    order.payment_status = "refunded"
    if order.status in ("cancelled", "returned"):
        _set_status(order, "refunded", "Refunded outside the gateway", actor)
    else:
        order.save()
    _tell(order, "refund_processed", amount=refund.amount)


@transaction.atomic
def request_return(order, reason):
    order = _locked(order)
    window = StoreSettings.load().return_window_days
    if order.status != "delivered":
        raise CheckoutError("Only delivered orders can be returned.")
    if order.delivered_at < timezone.now() - timedelta(days=window):
        raise CheckoutError(f"The {window}-day return window has closed.")
    ReturnRequest.objects.create(order=order, reason=reason[:500])
    _set_status(order, "return_requested", "Return requested")


@transaction.atomic
def resolve_return(ret, action, actor, note="", restock=True):
    order = _locked(ret.order)
    ret = ReturnRequest.objects.get(pk=ret.pk)
    ret.staff_note = note[:500] or ret.staff_note
    if action == "approve" and ret.status == "requested":
        ret.status = "approved"
    elif action == "reject" and ret.status in ("requested", "approved"):
        ret.status = "rejected"
        _set_status(order, "delivered", "Return request declined", actor)
    elif action == "receive" and ret.status == "approved":
        ret.status = "received"
        if restock:
            stock.restock(order, "return received", actor)
        _set_status(order, "returned", "Returned items received", actor)
        # Delivery and COD charges are not returned.
        amount = order.total - order.shipping_fee - order.cod_fee
        paid = order.payments.filter(status="captured").first()
        order.payment_status = "refund_pending"
        order.save(update_fields=["payment_status"])
        request_refund(order, paid, min(amount, paid.amount) if paid else amount, "Return", f"return-{ret.pk}")
    else:
        raise CheckoutError("That action is not possible for this return.")
    ret.save()


# --- fulfilment ----------------------------------------------------------------

@transaction.atomic
def advance(order, status, actor=None, note=""):
    """Staff or courier moves an order along."""
    order = _locked(order)
    if status == "cancelled":
        return cancel(order, note, actor)
    if status not in TRANSITIONS[order.status] or status in ("return_requested", "refunded", "confirmed") \
            or order.status == "return_requested":
        raise CheckoutError(f"Cannot move from {order.get_status_display()} to {status.replace('_', ' ')}.")
    if status == "returned":  # undelivered parcel came back to us
        stock.restock(order, "undelivered parcel returned", actor)
        paid = order.payments.filter(status="captured").first()
        order.shipment_status = "returned"
        order.payment_status = "refund_pending" if paid else "void"
        if paid:
            request_refund(order, paid, paid.amount, "Undelivered", f"rto-{order.pk}")
    if status in ("shipped", "out_for_delivery", "delivered", "returned"):
        ship_status = {"shipped": "in_transit"}.get(status, status)
        shipment, _ = Shipment.objects.get_or_create(order=order)
        shipment.status = order.shipment_status = ship_status
        shipment.save()
        ShipmentEvent.objects.create(shipment=shipment, status=ship_status, note=note)
    if status == "delivered":
        order.delivered_at = timezone.now()
        if order.payment_method == "cod":
            order.payment_status = "paid"
    _set_status(order, status, note, actor)
    if status == "shipped":
        shipment = order.shipment
        _tell(order, "order_shipped", carrier=shipment.carrier or "our courier",
              tracking=shipment.tracking_number or "to follow")
    if status == "delivered":
        _tell(order, "order_delivered")
    return order


@transaction.atomic
def set_shipment(order, *, carrier, tracking_number, tracking_url="", external_id=""):
    order = _locked(order)
    if order.status not in ("confirmed", "processing", "packed", "shipped", "out_for_delivery"):
        raise CheckoutError("Shipment details can only be set on an open order.")
    shipment, _ = Shipment.objects.update_or_create(order=order, defaults={
        "carrier": carrier, "tracking_number": tracking_number, "tracking_url": tracking_url,
        "external_id": external_id})
    if order.shipment_status == "not_shipped":
        order.shipment_status = "booked"
        order.save(update_fields=["shipment_status"])
        ShipmentEvent.objects.create(shipment=shipment, status="booked", note=carrier)
    return shipment


def courier_update(shipment, status):
    """Apply a courier status, walking forward only."""
    path = {"in_transit": ["shipped"], "out_for_delivery": ["shipped", "out_for_delivery"],
            "delivered": ["shipped", "delivered"], "returned": ["shipped", "returned"]}.get(status, [])
    for step in path:
        order = Order.objects.get(pk=shipment.order_id)
        if step in TRANSITIONS[order.status]:
            advance(order, step, note="Courier update")

