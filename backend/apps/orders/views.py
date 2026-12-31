import hashlib
import json
import logging
import uuid

from django.conf import settings
from django.db import IntegrityError, transaction
from django.http import HttpResponse
from django.utils.crypto import constant_time_compare
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from rest_framework import generics, serializers
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.exceptions import NotFound
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.accounts.models import Address
from apps.accounts.serializers import AddressSerializer
from apps.accounts.utils import normalize_phone
from apps.accounts.views import scoped
from apps.cart.services import get_cart
from apps.core.models import StoreSettings

from . import services
from .gateways import gateway, to_paise
from .invoice import invoice_pdf
from .models import Order, PaymentTransaction
from .serializers import OrderSerializer

log = logging.getLogger(__name__)


def fail(e):
    return Response({"detail": str(e)}, status=getattr(e, "status", 409))


def find_order(request, number):
    """Owners see their order; guests need the secret token from their confirmation."""
    order = Order.objects.filter(number=number).first()
    token = request.headers.get("X-Order-Token") or request.query_params.get("token") or ""
    if order and ((request.user.is_authenticated and order.user_id == request.user.id)
                  or constant_time_compare(token, order.access_token)):
        return order
    raise NotFound("Order not found.")


class CheckoutSerializer(serializers.Serializer):
    email = serializers.EmailField(required=False, allow_blank=True)
    address_id = serializers.IntegerField(required=False)
    address = serializers.DictField(required=False)
    payment_method = serializers.ChoiceField(choices=["online", "cod"])
    save_address = serializers.BooleanField(required=False)
    reminder_consent = serializers.BooleanField(required=False)


@api_view(["POST"])
@throttle_classes([scoped("checkout")])
def checkout(request):
    s = CheckoutSerializer(data=request.data)
    s.is_valid(raise_exception=True)
    d = s.validated_data
    key = request.headers.get("Idempotency-Key", "")
    if not 8 <= len(key) <= 64:
        return Response({"detail": "Missing Idempotency-Key header."}, status=400)
    user = request.user if request.user.is_authenticated else None
    cart = get_cart(request)
    if not cart:
        return Response({"detail": "Your bag is empty."}, status=409)
    if user and d.get("address_id"):
        row = Address.objects.filter(pk=d["address_id"], user=user).first()
        if not row:
            return Response({"detail": "Address not found."}, status=404)
        address = AddressSerializer(row).data
        address = {k: v for k, v in address.items() if k not in ("id", "is_default")}
    else:
        a = AddressSerializer(data=d.get("address") or {})
        a.is_valid(raise_exception=True)
        address = dict(a.validated_data)
        address.pop("is_default", None)
        if user and d.get("save_address"):
            Address.objects.create(user=user, **address)
    email = d.get("email") or (user.email if user else "") or ""
    if not user and not email:
        return Response({"email": ["Enter an email for your order updates."]}, status=400)
    phone = normalize_phone(address["phone"])
    try:
        order = services.create_order(
            cart=cart, user=user, email=email.lower(), phone=phone, address=address,
            payment_method=d["payment_method"], key=f"{cart.pk}:{key}")
    except services.CheckoutError as e:
        return fail(e)
    cart.refresh_from_db()
    cart.email, cart.reminder_consent = email, bool(d.get("reminder_consent"))
    cart.save(update_fields=["email", "reminder_consent"])
    return Response({"number": order.number, "token": order.access_token, "status": order.status,
                     "payment_method": order.payment_method}, status=201)


@api_view(["POST"])
@throttle_classes([scoped("checkout")])
def pay(request, number):
    order = find_order(request, number)
    try:
        payment = services.start_payment(order)
    except services.CheckoutError as e:
        return fail(e)
    gw = gateway(payment.provider)
    return Response({
        "provider": payment.provider, "key_id": gw.key_id, "gateway_order_id": payment.gateway_order_id,
        "amount": to_paise(payment.amount), "currency": "INR", "name": StoreSettings.load().store_name,
        "prefill": {"name": order.shipping_address["full_name"], "email": order.email, "contact": order.phone},
    })


@api_view(["POST"])
@throttle_classes([scoped("checkout")])
def verify(request, number):
    order = find_order(request, number)
    d = request.data
    try:
        order = services.verify_callback(
            order, str(d.get("razorpay_order_id", "")), str(d.get("razorpay_payment_id", "")),
            str(d.get("razorpay_signature", "")))
    except services.CheckoutError as e:
        return fail(e)
    return Response({"status": order.status, "payment_status": order.payment_status})


@api_view(["POST"])
@throttle_classes([scoped("checkout")])
def mock_pay(request, number):
    """Stands in for the gateway's payment window. Only exists with the mock provider."""
    if settings.PAYMENT_PROVIDER != "mock":
        raise NotFound()
    order = find_order(request, number)
    status = {"success": "captured", "failure": "failed", "pending": "pending"}.get(request.data.get("outcome"))
    payment = order.payments.filter(provider="mock", gateway_order_id__isnull=False).first()
    if not status or not payment:
        return Response({"detail": "Start the payment first."}, status=400)
    pid, sig = gateway("mock").simulate(payment.gateway_order_id, payment.amount, status)
    return Response({"razorpay_order_id": payment.gateway_order_id, "razorpay_payment_id": pid,
                     "razorpay_signature": sig})


@csrf_exempt
@require_POST
def razorpay_webhook(request):
    gw = gateway()
    body = request.body
    if not gw.verify_webhook(body, request.headers.get("X-Razorpay-Signature", "")):
        return HttpResponse(status=400)
    try:
        event = json.loads(body)
        kind = event["event"]
    except (ValueError, KeyError, TypeError):
        return HttpResponse(status=400)
    # The signed body identifies the delivery; the event-id header is not covered by the signature.
    event_id = hashlib.sha256(body).hexdigest()
    try:
        with transaction.atomic():  # a processing error rolls the marker back so Razorpay retries
            PaymentTransaction.objects.create(kind=f"webhook:{kind}"[:40], event_id=event_id, payload={})
            payload = event.get("payload", {})
            if kind in ("payment.captured", "payment.failed", "payment.authorized"):
                entity = payload["payment"]["entity"]
                if kind == "payment.authorized":
                    entity = gw.fetch_payment(entity["id"])
                services.apply_payment(entity, "webhook")
            elif kind == "refund.processed":
                services.refund_processed(payload["refund"]["entity"]["id"])
            elif kind == "refund.failed":
                services.refund_failed(payload["refund"]["entity"]["id"])
    except IntegrityError:
        if not PaymentTransaction.objects.filter(event_id=event_id).exists():
            raise
    return HttpResponse(status=200)


@csrf_exempt
@require_POST
def shiprocket_webhook(request):
    from apps.shipping.providers import map_status

    from .models import Shipment

    token = settings.SHIPROCKET_WEBHOOK_TOKEN
    if not token or not constant_time_compare(request.headers.get("X-Api-Key", ""), token):
        return HttpResponse(status=401)
    try:
        data = json.loads(request.body)
        awb, status = str(data["awb"]), map_status(str(data["current_status"]))
    except (ValueError, KeyError, TypeError):
        return HttpResponse(status=400)
    shipment = Shipment.objects.filter(tracking_number=awb).first()
    if shipment and status:
        services.courier_update(shipment, status)
    return HttpResponse(status=200)


class MyOrders(generics.ListAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = OrderSerializer

    def get_queryset(self):
        return (Order.objects.filter(user=self.request.user).select_related("shipment")
                .prefetch_related("items", "events", "refunds", "returns"))


@api_view(["GET"])
def order_detail(request, number):
    return Response(OrderSerializer(find_order(request, number)).data)


@api_view(["POST"])
@throttle_classes([scoped("forms")])
def track(request):
    number = str(request.data.get("number", "")).strip().upper()
    contact = str(request.data.get("contact", "")).strip().lower()
    order = Order.objects.filter(number=number).first()
    if not order or not contact or contact not in (order.email, order.phone) \
            and normalize_phone(contact) != order.phone:
        return Response({"detail": "No order matches those details."}, status=404)
    return Response({"number": order.number, "token": order.access_token})


@api_view(["POST"])
def cancel_order(request, number):
    order = find_order(request, number)
    if order.status not in services.CUSTOMER_CANCELLABLE:
        return Response({"detail": "This order can no longer be cancelled. Contact support."}, status=409)
    try:
        services.cancel(order, note="Cancelled by customer")
    except services.CheckoutError as e:
        return fail(e)
    return Response(status=204)


@api_view(["POST"])
def return_order(request, number):
    order = find_order(request, number)
    reason = str(request.data.get("reason", "")).strip()
    if not reason:
        return Response({"detail": "Tell us why you are returning it."}, status=400)
    try:
        services.request_return(order, reason)
    except services.CheckoutError as e:
        return fail(e)
    return Response(status=201)


@api_view(["GET"])
def invoice(request, number):
    order = find_order(request, number)
    if order.status == "pending_payment":
        return Response({"detail": "The invoice is available once the order is confirmed."}, status=409)
    res = HttpResponse(invoice_pdf(order), content_type="application/pdf")
    res["Content-Disposition"] = f'attachment; filename="invoice-{order.number}.pdf"'
    return res
