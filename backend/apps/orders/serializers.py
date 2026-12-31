from rest_framework import serializers

from .models import Order, OrderEvent, OrderItem, Refund, ReturnRequest, Shipment


class ItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrderItem
        fields = ["name", "option", "sku", "image", "quantity", "unit_price", "discount", "tax_rate", "tax", "total"]


class EventSerializer(serializers.ModelSerializer):
    label = serializers.CharField(source="get_status_display")

    class Meta:
        model = OrderEvent
        fields = ["status", "label", "note", "created_at"]


class ShipmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Shipment
        fields = ["carrier", "tracking_number", "tracking_url", "status"]


class RefundSerializer(serializers.ModelSerializer):
    class Meta:
        model = Refund
        fields = ["id", "amount", "reason", "status", "created_at"]


class ReturnSerializer(serializers.ModelSerializer):
    class Meta:
        model = ReturnRequest
        fields = ["id", "reason", "status", "staff_note", "created_at"]


class OrderSerializer(serializers.ModelSerializer):
    items = ItemSerializer(many=True)
    timeline = EventSerializer(source="events", many=True)
    shipment = serializers.SerializerMethodField()
    refunds = RefundSerializer(many=True)
    returns = ReturnSerializer(many=True)
    status_label = serializers.CharField(source="get_status_display")
    can_cancel = serializers.SerializerMethodField()
    can_return = serializers.SerializerMethodField()
    can_pay = serializers.SerializerMethodField()

    class Meta:
        model = Order
        fields = ["number", "status", "status_label", "payment_status", "shipment_status", "payment_method",
                  "email", "phone", "shipping_address", "coupon_code", "subtotal", "discount", "tax_included",
                  "shipping_fee", "cod_fee", "total", "estimated_delivery", "created_at", "items", "timeline",
                  "shipment", "refunds", "returns", "can_cancel", "can_return", "can_pay"]

    def get_shipment(self, o):
        s = getattr(o, "shipment", None)
        return ShipmentSerializer(s).data if s else None

    def get_can_cancel(self, o):
        from .services import CUSTOMER_CANCELLABLE

        return o.status in CUSTOMER_CANCELLABLE

    def get_can_return(self, o):
        from datetime import timedelta

        from django.utils import timezone

        from apps.core.models import StoreSettings

        return bool(o.status == "delivered" and o.delivered_at and o.delivered_at > timezone.now()
                    - timedelta(days=StoreSettings.load().return_window_days))

    def get_can_pay(self, o):
        return o.status == "pending_payment" and o.payment_method == "online"
