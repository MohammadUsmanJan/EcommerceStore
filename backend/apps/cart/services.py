from django.db import transaction

from apps.inventory.services import available_for

from .models import Cart, CartItem

MAX_QTY = 10


def get_cart(request, create=False):
    """The signed-in user's cart, or the guest cart remembered in the session."""
    if request.user.is_authenticated:
        if create:
            return Cart.objects.get_or_create(user=request.user)[0]
        return Cart.objects.filter(user=request.user).first()
    cart = Cart.objects.filter(pk=request.session.get("cart_id"), user=None).first()
    if not cart and create:
        cart = Cart.objects.create()
        request.session["cart_id"] = cart.pk
    return cart


@transaction.atomic
def merge_session_cart(user, cart_id):
    guest = Cart.objects.filter(pk=cart_id, user=None).first()
    if not guest:
        return
    mine = Cart.objects.filter(user=user).first()
    if not mine:
        guest.user = user
        guest.save()
        return
    for item in guest.items.all():
        row, created = CartItem.objects.get_or_create(
            cart=mine, variant=item.variant,
            defaults={"quantity": item.quantity, "saved_for_later": item.saved_for_later})
        if not created:
            row.quantity = min(row.quantity + item.quantity, MAX_QTY)
            row.saved_for_later = row.saved_for_later and item.saved_for_later
            row.save()
    mine.coupon = mine.coupon or guest.coupon
    mine.save()
    guest.delete()


def cart_items(cart, saved=False):
    if not cart:
        return []
    return list(cart.items.filter(saved_for_later=saved)
                .select_related("variant__product", "variant__inventory")
                .prefetch_related("variant__product__images"))


def problem_with(item):
    v = item.variant
    if not v.is_active or v.product.status != "published":
        return "No longer available"
    left = available_for(v)
    if left <= 0:
        return "Out of stock"
    if item.quantity > left:
        return f"Only {left} left"
    return ""
