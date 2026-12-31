from django.db.models import Q
from django.utils import timezone
from rest_framework import serializers
from rest_framework.decorators import api_view, throttle_classes
from rest_framework.response import Response

from apps.accounts.views import scoped
from apps.cart.services import get_cart
from apps.catalog.models import Category, Collection, ProductVariant
from apps.catalog.serializers import CategorySerializer, CollectionSerializer, ProductCardSerializer
from apps.catalog.views import published
from apps.core.models import StoreSettings
from apps.notifications.services import notify
from apps.shipping.services import quote

from .models import Banner, NewsletterSubscriber, StockAlert, SupportTicket, Testimonial


def banners():
    now = timezone.now()
    qs = Banner.objects.filter(Q(starts_at=None) | Q(starts_at__lte=now), Q(ends_at=None) | Q(ends_at__gt=now),
                               is_active=True)
    return [{"id": b.id, "placement": b.placement, "title": b.title, "subtitle": b.subtitle,
             "cta_text": b.cta_text, "link": b.link, "image": b.image.url if b.image else None} for b in qs]


@api_view(["GET"])
def store_config(request):
    c = StoreSettings.load()
    fields = ["store_name", "support_email", "support_phone", "business_address", "instagram_url",
              "facebook_url", "free_shipping_threshold", "cod_enabled", "cod_fee", "return_window_days",
              "international_enabled"]
    return Response({f: getattr(c, f) for f in fields})


@api_view(["GET"])
def home(request):
    cards = lambda qs: ProductCardSerializer(qs[:8], many=True).data
    return Response({
        "banners": banners(),
        "categories": CategorySerializer(Category.objects.all(), many=True).data,
        "new_arrivals": cards(published().order_by("-created_at", "-id")),
        "best_sellers": cards(published().order_by("-sales_count", "-id")),
        "featured": cards(published().filter(is_featured=True).order_by("-id")),
        "collections": CollectionSerializer(
            Collection.objects.filter(Q(is_featured=True) | Q(is_seasonal=True), is_active=True), many=True).data,
        "testimonials": list(Testimonial.objects.filter(is_active=True).values("name", "location", "quote")[:6]),
    })


@api_view(["GET"])
def delivery_check(request):
    q = quote(request.query_params.get("pincode", ""), request.query_params.get("country", "IN").upper())
    return Response({**q, "charge": str(q["charge"])})


@api_view(["POST"])
@throttle_classes([scoped("forms")])
def subscribe(request):
    email = serializers.EmailField().run_validation(request.data.get("email", "")).lower()
    row, created = NewsletterSubscriber.objects.get_or_create(email=email)
    if created or not row.is_active:
        row.is_active = True
        row.save()
        notify("newsletter_welcome", email=email, context={"token": row.token})
    return Response({"detail": "You are on the list."}, status=201)


@api_view(["POST"])
def unsubscribe(request):
    NewsletterSubscriber.objects.filter(token=str(request.data.get("token", ""))).update(is_active=False)
    return Response({"detail": "You have been unsubscribed."})


@api_view(["POST"])
def reminders_off(request):
    cart = get_cart(request)
    if cart:
        cart.reminder_consent = False
        cart.save()
    return Response({"detail": "Bag reminders are off."})


class TicketSerializer(serializers.ModelSerializer):
    class Meta:
        model = SupportTicket
        fields = ["name", "email", "order_number", "subject", "message"]


@api_view(["POST"])
@throttle_classes([scoped("forms")])
def contact(request):
    s = TicketSerializer(data=request.data)
    s.is_valid(raise_exception=True)
    s.save(user=request.user if request.user.is_authenticated else None)
    return Response({"detail": "Thank you. We will reply by email."}, status=201)


@api_view(["POST"])
@throttle_classes([scoped("forms")])
def stock_alert(request):
    email = serializers.EmailField().run_validation(request.data.get("email", "")).lower()
    variant = ProductVariant.objects.filter(pk=serializers.IntegerField().run_validation(
        request.data.get("variant_id")), product__status="published").first()
    if not variant:
        return Response({"detail": "Not found."}, status=404)
    StockAlert.objects.get_or_create(variant=variant, email=email, notified_at=None)
    return Response({"detail": "We will email you when it is back."}, status=201)
