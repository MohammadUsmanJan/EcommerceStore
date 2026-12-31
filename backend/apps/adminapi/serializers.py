from django.utils.text import slugify
from rest_framework import serializers

from apps.accounts.models import User
from apps.cart.models import Coupon
from apps.catalog.models import Category, Collection, Product, ProductImage, ProductVariant, Review
from apps.core.models import AuditLog, StoreSettings
from apps.inventory.models import Inventory, InventoryTransaction
from apps.marketing.models import (Banner, NewsletterSubscriber, SeasonalSale, SupportTicket, Testimonial)
from apps.orders.models import Order
from apps.orders.serializers import OrderSerializer
from apps.shipping.models import Zone


def model_serializer(model_, fields_="__all__", read=()):
    meta = type("Meta", (), {"model": model_, "fields": fields_, "read_only_fields": list(read)})
    return type(f"{model_.__name__}AdminSerializer", (serializers.ModelSerializer,), {"Meta": meta})


class UniqueSlugMixin:
    def validate(self, data):
        if not self.instance and not data.get("slug"):
            base = slugify(data.get("name", "")) or "item"
            slug, n = base, 2
            while self.Meta.model.objects.filter(slug=slug).exists():
                slug, n = f"{base}-{n}", n + 1
            data["slug"] = slug
        return data


class CategorySerializer(UniqueSlugMixin, serializers.ModelSerializer):
    slug = serializers.SlugField(required=False)

    class Meta:
        model = Category
        fields = "__all__"


class CollectionSerializer(UniqueSlugMixin, serializers.ModelSerializer):
    slug = serializers.SlugField(required=False)

    class Meta:
        model = Collection
        fields = "__all__"


class VariantSerializer(serializers.ModelSerializer):
    on_hand = serializers.IntegerField(source="inventory.on_hand", read_only=True, default=0)
    reserved = serializers.IntegerField(source="inventory.reserved", read_only=True, default=0)
    initial_stock = serializers.IntegerField(write_only=True, required=False, min_value=0)

    class Meta:
        model = ProductVariant
        fields = ["id", "product", "sku", "colour", "colour_hex", "design", "price", "compare_at_price",
                  "is_active", "on_hand", "reserved", "initial_stock"]

    def validate(self, data):
        price = data.get("price", getattr(self.instance, "price", None))
        compare = data.get("compare_at_price", getattr(self.instance, "compare_at_price", None))
        if price is not None and price <= 0:
            raise serializers.ValidationError({"price": "Must be above zero."})
        if compare and price and compare < price:
            raise serializers.ValidationError({"compare_at_price": "Must not be below the selling price."})
        return data


class ImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductImage
        fields = ["id", "product", "image", "alt", "colour", "position"]

    def to_representation(self, obj):
        # The storage URL as-is (relative locally, CDN in production), never the internal API host.
        return {**super().to_representation(obj), "image": obj.image.url if obj.image else None}


class ProductSerializer(UniqueSlugMixin, serializers.ModelSerializer):
    slug = serializers.SlugField(required=False)
    variants = VariantSerializer(many=True, read_only=True)
    images = ImageSerializer(many=True, read_only=True)
    category_name = serializers.CharField(source="category.name", read_only=True)

    class Meta:
        model = Product
        fields = "__all__"
        read_only_fields = ["sales_count", "rating_avg", "rating_count"]


class InventorySerializer(serializers.ModelSerializer):
    sku = serializers.CharField(source="variant.sku", read_only=True)
    product = serializers.CharField(source="variant.product.name", read_only=True)
    option = serializers.CharField(source="variant.label", read_only=True)
    available = serializers.IntegerField(read_only=True)

    class Meta:
        model = Inventory
        fields = ["id", "variant", "sku", "product", "option", "on_hand", "reserved", "available",
                  "low_stock_threshold"]
        read_only_fields = ["variant", "on_hand", "reserved"]


class StockHistorySerializer(serializers.ModelSerializer):
    sku = serializers.CharField(source="variant.sku")
    order = serializers.CharField(source="order.number", default=None)

    class Meta:
        model = InventoryTransaction
        fields = ["id", "sku", "kind", "on_hand_change", "reserved_change", "note", "order", "created_at"]


class OrderRowSerializer(serializers.ModelSerializer):
    customer = serializers.CharField(source="shipping_address.full_name")

    class Meta:
        model = Order
        fields = ["number", "customer", "email", "phone", "total", "status", "payment_status",
                  "shipment_status", "payment_method", "created_at"]


class AdminOrderSerializer(OrderSerializer):
    transitions = serializers.SerializerMethodField()
    payments = serializers.SerializerMethodField()

    class Meta(OrderSerializer.Meta):
        fields = OrderSerializer.Meta.fields + ["transitions", "payments"]

    def get_transitions(self, o):
        from apps.orders.services import TRANSITIONS

        if o.status == "return_requested":
            return []
        return sorted(TRANSITIONS[o.status] - {"return_requested", "refunded", "confirmed"})

    def get_payments(self, o):
        return list(o.payments.values("provider", "gateway_order_id", "gateway_payment_id", "amount",
                                      "method", "status", "created_at"))


class CustomerSerializer(serializers.ModelSerializer):
    order_count = serializers.IntegerField(read_only=True)
    spent = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)

    class Meta:
        model = User
        fields = ["id", "email", "phone", "first_name", "last_name", "is_active", "date_joined",
                  "order_count", "spent", "role"]
        read_only_fields = ["email", "phone", "date_joined", "role"]


CouponSerializer = model_serializer(Coupon, read=["used_count"])
BannerSerializer = model_serializer(Banner)
TestimonialSerializer = model_serializer(Testimonial)
ReviewSerializer = type("ReviewAdminSerializer", (serializers.ModelSerializer,), {
    "product_name": serializers.CharField(source="product.name", read_only=True),
    "Meta": type("Meta", (), {
        "model": Review, "fields": ["id", "product_name", "rating", "title", "body", "status",
                                    "verified_purchase", "created_at"],
        "read_only_fields": ["rating", "title", "body", "verified_purchase"]})})
SubscriberSerializer = model_serializer(NewsletterSubscriber, ["id", "email", "is_active", "created_at"], ["email"])
TicketSerializer = model_serializer(SupportTicket, read=["user", "name", "email", "order_number", "subject", "message"])
ZoneSerializer = model_serializer(Zone)
SettingsSerializer = model_serializer(StoreSettings)
AuditSerializer = model_serializer(AuditLog)


class SaleSerializer(serializers.ModelSerializer):
    percent = serializers.IntegerField(min_value=1, max_value=90)

    class Meta:
        model = SeasonalSale
        exclude = ["originals"]
        read_only_fields = ["applied"]

    def validate(self, data):
        start = data.get("starts_at", getattr(self.instance, "starts_at", None))
        end = data.get("ends_at", getattr(self.instance, "ends_at", None))
        if start and end and end <= start:
            raise serializers.ValidationError({"ends_at": "Must be after the start."})
        return data
