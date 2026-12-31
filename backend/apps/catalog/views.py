from decimal import Decimal, InvalidOperation

from django.db.models import Exists, F, Min, OuterRef, Q
from rest_framework import generics
from rest_framework.decorators import api_view
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from apps.inventory.models import Inventory
from apps.orders.models import OrderItem

from .models import Category, Collection, Product, ProductVariant, Review, refresh_rating
from .serializers import (CategorySerializer, CollectionSerializer, ProductCardSerializer,
                          ProductDetailSerializer, ReviewSerializer)


def published():
    return (Product.objects.filter(status="published", variants__is_active=True)
            .annotate(min_price=Min("variants__price"))
            .select_related("category").prefetch_related("images", "variants__inventory"))


def _decimal(value, name):
    try:
        d = Decimal(value)
    except InvalidOperation:
        raise ValidationError({name: "Must be a number."})
    if not d.is_finite():
        raise ValidationError({name: "Must be a number."})
    return d


def apply_filters(qs, params):
    q = params.get("q", "").strip()[:80]
    if q:
        qs = qs.filter(Q(name__icontains=q) | Q(description__icontains=q) | Q(material__icontains=q)
                       | Q(pattern__icontains=q) | Q(category__name__icontains=q)
                       | Q(name__trigram_similar=q))
    if params.get("category"):
        qs = qs.filter(category__slug__in=params["category"].split(","))
    if params.get("collection"):
        qs = qs.filter(collections__slug=params["collection"])
    for field in ("material", "pattern"):
        if params.get(field):
            qs = qs.filter(**{f"{field}__in": params[field].split(",")})
    variants = ProductVariant.objects.filter(product=OuterRef("pk"), is_active=True)
    narrowed = False
    if params.get("colour"):
        variants, narrowed = variants.filter(colour__in=params["colour"].split(",")), True
    if params.get("min_price"):
        variants, narrowed = variants.filter(price__gte=_decimal(params["min_price"], "min_price")), True
    if params.get("max_price"):
        variants, narrowed = variants.filter(price__lte=_decimal(params["max_price"], "max_price")), True
    if params.get("available") in ("1", "true"):
        variants, narrowed = variants.filter(inventory__on_hand__gt=F("inventory__reserved")), True
    if narrowed:
        qs = qs.filter(Exists(variants))
    order = {
        "popular": ["-sales_count", "-id"],
        "price_asc": ["min_price", "-id"],
        "price_desc": ["-min_price", "-id"],
        "newest": ["-created_at", "-id"],
        "rating": ["-rating_avg", "-rating_count", "-id"],
    }.get(params.get("sort"), ["-is_featured", "-sales_count", "-id"])
    return qs.order_by(*order)


class ProductList(generics.ListAPIView):
    serializer_class = ProductCardSerializer

    def get_queryset(self):
        return apply_filters(published(), self.request.query_params)


class ProductDetail(generics.RetrieveAPIView):
    serializer_class = ProductDetailSerializer
    lookup_field = "slug"

    def get_queryset(self):
        return published()


@api_view(["GET"])
def autocomplete(request):
    q = request.query_params.get("q", "").strip()[:80]
    if len(q) < 2:
        return Response([])
    qs = published().filter(Q(name__icontains=q) | Q(name__trigram_similar=q)).order_by("-sales_count")[:6]
    out = []
    for p in qs:
        img = next(iter(p.images.all()), None)
        out.append({"name": p.name, "slug": p.slug, "price": str(p.min_price),
                    "image": img.image.url if img else None})
    return Response(out)


@api_view(["GET"])
def facets(request):
    base = Product.objects.filter(status="published")
    if request.query_params.get("category"):
        base = base.filter(category__slug=request.query_params["category"])
    values = lambda f: sorted(set(base.exclude(**{f: ""}).values_list(f, flat=True)))
    colours = (ProductVariant.objects.filter(product__in=base, is_active=True)
               .values_list("colour", "colour_hex"))
    return Response({
        "materials": values("material"),
        "patterns": values("pattern"),
        "colours": [{"name": n, "hex": h} for n, h in sorted(dict(colours).items())],
        "categories": CategorySerializer(Category.objects.all(), many=True).data,
    })


class CategoryList(generics.ListAPIView):
    queryset = Category.objects.all()
    serializer_class = CategorySerializer
    pagination_class = None


class CollectionList(generics.ListAPIView):
    queryset = Collection.objects.filter(is_active=True).order_by("id")
    serializer_class = CollectionSerializer
    pagination_class = None


@api_view(["POST"])
def add_review(request, slug):
    if not request.user.is_authenticated:
        return Response({"detail": "Sign in to leave a review."}, status=401)
    product = generics.get_object_or_404(Product, slug=slug, status="published")
    s = ReviewSerializer(data=request.data)
    s.is_valid(raise_exception=True)
    verified = OrderItem.objects.filter(
        order__user=request.user, variant__product=product, order__delivered_at__isnull=False).exists()
    Review.objects.update_or_create(
        product=product, user=request.user,
        defaults={**s.validated_data, "verified_purchase": verified, "status": "pending"})
    refresh_rating(product.pk)
    return Response({"detail": "Thank you. Your review will appear once approved."}, status=201)
