import secrets

from django.db import models
from django.utils import timezone


class Status(models.TextChoices):
    PENDING_PAYMENT = "pending_payment", "Pending Payment"
    CONFIRMED = "confirmed", "Confirmed"
    PROCESSING = "processing", "Processing"
    PACKED = "packed", "Packed"
    SHIPPED = "shipped", "Shipped"
    OUT_FOR_DELIVERY = "out_for_delivery", "Out for Delivery"
    DELIVERED = "delivered", "Delivered"
    CANCELLED = "cancelled", "Cancelled"
    RETURN_REQUESTED = "return_requested", "Return Requested"
    RETURNED = "returned", "Returned"
    REFUNDED = "refunded", "Refunded"


PAYMENT_STATUS = [(s, s.replace("_", " ").title()) for s in
                  ("pending", "paid", "failed", "cod_due", "refund_pending", "partially_refunded",
                   "refunded", "void")]
SHIPMENT_STATUS = [(s, s.replace("_", " ").title()) for s in
                   ("not_shipped", "booked", "in_transit", "out_for_delivery", "delivered", "returned")]


def new_number():
    return f"SJ{timezone.localdate():%y%m%d}{secrets.token_hex(4).upper()}"


def new_token():
    return secrets.token_urlsafe(24)


def money_field(**kw):
    return models.DecimalField(max_digits=12, decimal_places=2, default=0, **kw)


class Order(models.Model):
    number = models.CharField(max_length=20, unique=True, default=new_number)
    access_token = models.CharField(max_length=40, default=new_token)
    user = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.PROTECT,
                             related_name="orders")
    cart_id_ref = models.BigIntegerField(null=True, blank=True, db_index=True)
    idempotency_key = models.CharField(max_length=100, unique=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=16)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING_PAYMENT)
    payment_status = models.CharField(max_length=20, choices=PAYMENT_STATUS, default="pending")
    shipment_status = models.CharField(max_length=20, choices=SHIPMENT_STATUS, default="not_shipped")
    payment_method = models.CharField(max_length=10, choices=[("online", "Online"), ("cod", "Cash on Delivery")])
    # Snapshots: later edits to addresses or products never change an existing order.
    shipping_address = models.JSONField()
    coupon_code = models.CharField(max_length=30, blank=True)
    subtotal = money_field()
    discount = money_field()
    tax_included = money_field()
    shipping_fee = money_field()
    cod_fee = money_field()
    total = money_field()
    weight_grams = models.PositiveIntegerField(default=0)
    estimated_delivery = models.DateField(null=True, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["status", "-created_at"]), models.Index(fields=["user", "-created_at"]),
                   models.Index(fields=["email"]), models.Index(fields=["phone"])]


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    variant = models.ForeignKey("catalog.ProductVariant", on_delete=models.PROTECT)
    name = models.CharField(max_length=160)
    option = models.CharField(max_length=120, blank=True)
    sku = models.CharField(max_length=40)
    category = models.CharField(max_length=80)
    hsn_code = models.CharField(max_length=10)
    image = models.CharField(max_length=500, blank=True)
    quantity = models.PositiveIntegerField()
    unit_price = money_field()
    discount = money_field()
    tax_rate = models.DecimalField(max_digits=4, decimal_places=2)
    tax = money_field()
    total = money_field()


class OrderEvent(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="events")
    status = models.CharField(max_length=20, choices=Status.choices)
    note = models.CharField(max_length=300, blank=True)
    actor = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]


class Payment(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="payments")
    provider = models.CharField(max_length=10)
    gateway_order_id = models.CharField(max_length=60, unique=True, null=True, blank=True)
    gateway_payment_id = models.CharField(max_length=60, unique=True, null=True, blank=True)
    amount = money_field()
    method = models.CharField(max_length=30, blank=True)
    status = models.CharField(max_length=12, default="created", choices=[(s, s) for s in
                              ("created", "pending", "captured", "failed", "refunded")])
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)


class PaymentTransaction(models.Model):
    payment = models.ForeignKey(Payment, null=True, on_delete=models.CASCADE, related_name="transactions")
    kind = models.CharField(max_length=40)
    event_id = models.CharField(max_length=80, unique=True, null=True, blank=True)
    payload = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)


class Shipment(models.Model):
    order = models.OneToOneField(Order, on_delete=models.CASCADE, related_name="shipment")
    carrier = models.CharField(max_length=60, blank=True)
    tracking_number = models.CharField(max_length=60, blank=True, db_index=True)
    tracking_url = models.URLField(blank=True)
    external_id = models.CharField(max_length=60, blank=True)
    status = models.CharField(max_length=20, choices=SHIPMENT_STATUS, default="booked")
    created_at = models.DateTimeField(auto_now_add=True)


class ShipmentEvent(models.Model):
    shipment = models.ForeignKey(Shipment, on_delete=models.CASCADE, related_name="events")
    status = models.CharField(max_length=20, choices=SHIPMENT_STATUS)
    note = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)


class ReturnRequest(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="returns")
    reason = models.CharField(max_length=500)
    status = models.CharField(max_length=10, default="requested", choices=[(s, s) for s in
                              ("requested", "approved", "rejected", "received")])
    staff_note = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)


class Refund(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="refunds")
    payment = models.ForeignKey(Payment, null=True, blank=True, on_delete=models.PROTECT, related_name="refunds")
    amount = money_field()
    reason = models.CharField(max_length=200)
    key = models.CharField(max_length=80, unique=True)
    status = models.CharField(max_length=10, default="pending", choices=[(s, s) for s in
                              ("pending", "processing", "processed", "failed", "manual")])
    gateway_refund_id = models.CharField(max_length=60, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
