from django.shortcuts import get_object_or_404
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.accounts.views import scoped
from apps.catalog.models import Product, ProductVariant
from apps.catalog.serializers import ProductCardSerializer
from apps.inventory.services import available_for

from .models import CartItem, Coupon, WishlistItem
from .pricing import CouponError, check_coupon, price
from .services import MAX_QTY, cart_items, get_cart, problem_with


def item_data(item):
    v = item.variant
    img = next((i for i in v.product.images.all() if i.colour == v.colour), None) \
        or next(iter(v.product.images.all()), None)
    return {
        "id": item.id, "variant_id": v.id, "name": v.product.name, "slug": v.product.slug,
        "option": v.label, "sku": v.sku, "quantity": item.quantity, "price": str(v.price),
        "compare_at_price": str(v.compare_at_price) if v.compare_at_price else None,
        "line_total": str(v.price * item.quantity), "image": img.image.url if img else None,
        "problem": problem_with(item), "max": min(available_for(v), MAX_QTY),
    }


def cart_response(request, status=200):
    cart = get_cart(request)
    items = cart_items(cart)
    p = request.query_params
    pincode, country = p.get("pincode", ""), p.get("country", "IN").upper()
    method = p.get("payment_method", "online")
    user = request.user if request.user.is_authenticated else None
    totals = price([(i.variant, i.quantity) for i in items if not problem_with(i)],
                   coupon=cart.coupon if cart else None, pincode=pincode, country=country,
                   payment_method=method, user=user)
    totals.pop("lines")
    delivery = totals.pop("delivery")
    out = {k: (str(v) if k not in ("coupon_error", "shipping_known") else v) for k, v in totals.items()}
    return Response({
        "items": [item_data(i) for i in items],
        "saved": [item_data(i) for i in cart_items(cart, saved=True)],
        "coupon": cart.coupon.code if cart and cart.coupon else None,
        "totals": out,
        "delivery": {**delivery, "charge": str(delivery["charge"])} if delivery else None,
        "count": sum(i.quantity for i in items),
    }, status=status)


def _qty(value):
    try:
        return max(1, min(int(value), MAX_QTY))
    except (TypeError, ValueError):
        return 1


@api_view(["GET"])
def cart_view(request):
    return cart_response(request)


@api_view(["POST"])
def add_item(request):
    try:
        variant_id = int(request.data.get("variant_id"))
    except (TypeError, ValueError):
        return Response({"detail": "Choose a product option."}, status=400)
    variant = get_object_or_404(ProductVariant, pk=variant_id, is_active=True, product__status="published")
    cart = get_cart(request, create=True)
    item = CartItem.objects.filter(cart=cart, variant=variant).first()
    qty = _qty(request.data.get("quantity", 1))
    if item and not item.saved_for_later:
        qty = min(item.quantity + qty, MAX_QTY)
    if qty > available_for(variant):
        return Response({"detail": f"Only {available_for(variant)} available."
                         if available_for(variant) else "This option is out of stock."}, status=409)
    CartItem.objects.update_or_create(
        cart=cart, variant=variant, defaults={"quantity": qty, "saved_for_later": False})
    cart.reminder_sent_at = None
    cart.save()
    return cart_response(request, 201)


@api_view(["PATCH", "DELETE"])
def change_item(request, pk):
    cart = get_cart(request)
    item = get_object_or_404(CartItem, pk=pk, cart=cart) if cart else None
    if not item:
        return Response({"detail": "Not found."}, status=404)
    if request.method == "DELETE":
        item.delete()
    else:
        if "quantity" in request.data:
            qty = _qty(request.data["quantity"])
            if qty > available_for(item.variant):
                return Response({"detail": f"Only {available_for(item.variant)} available."}, status=409)
            item.quantity = qty
        if "saved_for_later" in request.data:
            item.saved_for_later = bool(request.data["saved_for_later"])
        item.save()
    cart.save()
    return cart_response(request)


@api_view(["POST", "DELETE"])
@throttle_classes([scoped("checkout")])
def coupon_view(request):
    cart = get_cart(request, create=True)
    if request.method == "DELETE":
        cart.coupon = None
        cart.save()
        return cart_response(request)
    coupon = Coupon.objects.filter(code=str(request.data.get("code", "")).strip().upper()).first()
    if not coupon:
        return Response({"detail": "That code is not valid."}, status=400)
    subtotal = sum((i.variant.price * i.quantity for i in cart_items(cart)), 0)
    try:
        check_coupon(coupon, subtotal, request.user)
    except CouponError as e:
        return Response({"detail": str(e)}, status=400)
    cart.coupon = coupon
    cart.save()
    return cart_response(request)


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def wishlist(request):
    if request.method == "POST":
        product = get_object_or_404(Product, pk=request.data.get("product_id"), status="published")
        row, created = WishlistItem.objects.get_or_create(user=request.user, product=product)
        if not created:
            row.delete()
        return Response({"saved": created})
    items = (WishlistItem.objects.filter(user=request.user, product__status="published")
             .select_related("product__category")
             .prefetch_related("product__images", "product__variants__inventory"))
    return Response(ProductCardSerializer([w.product for w in items], many=True).data)
