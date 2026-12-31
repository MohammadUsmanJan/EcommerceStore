"""One place computes money, for the cart page and for the order alike."""
from decimal import Decimal

from django.db.models import F, Q
from django.utils import timezone

from apps.core.models import StoreSettings
from apps.core.money import ZERO, money
from apps.shipping.services import quote

from .models import Coupon, CouponRedemption


class CouponError(Exception):
    pass


def check_coupon(coupon, subtotal, user=None, email="", phone=""):
    now = timezone.now()
    if not coupon.is_active:
        raise CouponError("This code is not active.")
    if coupon.starts_at and coupon.starts_at > now:
        raise CouponError("This code is not active yet.")
    if coupon.expires_at and coupon.expires_at <= now:
        raise CouponError("This code has expired.")
    if coupon.usage_limit is not None and coupon.used_count >= coupon.usage_limit:
        raise CouponError("This code has been fully used.")
    if subtotal < coupon.min_subtotal:
        raise CouponError(f"Add items worth ₹{coupon.min_subtotal - subtotal:.0f} more to use this code.")
    if coupon.per_customer_limit:
        who = Q(pk__in=[])
        if user and user.is_authenticated:
            who |= Q(order__user=user)
        if email:
            who |= Q(email__iexact=email)
        if phone:
            who |= Q(phone=phone)
        used = CouponRedemption.objects.filter(who, coupon=coupon, released=False).count()
        if used >= coupon.per_customer_limit:
            raise CouponError("You have already used this code.")


def discount_for(coupon, subtotal):
    d = subtotal * coupon.value / 100 if coupon.kind == "percent" else coupon.value
    if coupon.max_discount:
        d = min(d, coupon.max_discount)
    return money(min(d, subtotal))


def claim_coupon(coupon):
    """Atomically take one use; returns False when the limit is reached."""
    return bool(Coupon.objects.filter(
        Q(usage_limit__isnull=True) | Q(used_count__lt=F("usage_limit")), pk=coupon.pk
    ).update(used_count=F("used_count") + 1))


def price(lines, coupon=None, pincode="", country="IN", payment_method="online", user=None, email="", phone=""):
    """lines: list of (variant, quantity). Prices include GST."""
    cfg = StoreSettings.load()
    subtotal = sum((v.price * q for v, q in lines), ZERO)
    mrp = sum(((v.compare_at_price or v.price) * q for v, q in lines), ZERO)
    discount, coupon_error = ZERO, ""
    if coupon:
        try:
            check_coupon(coupon, subtotal, user, email, phone)
            discount = discount_for(coupon, subtotal)
        except CouponError as e:
            coupon_error = str(e)

    detail, left, tax = [], discount, ZERO
    for i, (v, q) in enumerate(lines):
        gross = v.price * q
        share = left if i == len(lines) - 1 else money(discount * gross / subtotal) if subtotal else ZERO
        share = min(share, left, gross)
        left -= share
        net = gross - share
        rate = cfg.gst_rate_low if net / q <= cfg.gst_threshold else cfg.gst_rate_high
        line_tax = money(net - net * 100 / (100 + rate)) if country == "IN" else ZERO  # exports are zero-rated
        tax += line_tax
        detail.append({"variant": v, "quantity": q, "unit_price": v.price, "discount": share,
                       "tax_rate": rate if country == "IN" else Decimal(0), "tax": line_tax, "total": net})

    goods = subtotal - discount
    delivery = quote(pincode, country, goods, lines) if pincode else None
    if delivery and delivery["serviceable"]:
        shipping = delivery["charge"]
    else:
        shipping = ZERO
    cod_fee = cfg.cod_fee if payment_method == "cod" else ZERO
    return {
        "lines": detail, "subtotal": subtotal, "mrp_total": mrp, "savings": mrp - subtotal,
        "discount": discount, "coupon_error": coupon_error, "tax_included": tax, "shipping": shipping,
        "shipping_known": bool(delivery), "cod_fee": cod_fee, "total": goods + shipping + cod_fee,
        "delivery": delivery, "free_shipping_threshold": cfg.free_shipping_threshold,
    }
