import logging
import math
import re
from datetime import timedelta

from django.utils import timezone

from apps.core.models import StoreSettings
from apps.core.money import ZERO

from .models import Zone

log = logging.getLogger(__name__)


def valid_pincode(pincode, country):
    return bool(re.fullmatch(r"[1-9]\d{5}" if country == "IN" else r"[A-Za-z0-9 \-]{3,12}", pincode or ""))


def quote(pincode, country="IN", goods_total=ZERO, lines=()):
    cfg = StoreSettings.load()
    no = {"serviceable": False, "charge": ZERO, "cod_available": False, "eta_from": None, "eta_to": None,
          "message": "We do not deliver to this postal code yet."}
    if not valid_pincode(pincode, country) or (country != "IN" and not cfg.international_enabled):
        return no
    zones = [z for z in Zone.objects.filter(country=country) if pincode.startswith(z.pincode_prefix)]
    if not zones:
        return no
    zone = max(zones, key=lambda z: len(z.pincode_prefix))
    if not zone.serviceable:
        return no
    weight = sum(v.product.weight_grams * q for v, q in lines) or 500
    charge = zone.charge + zone.charge_per_extra_500g * max(math.ceil(weight / 500) - 1, 0)
    if zone.free_shipping_eligible and goods_total >= cfg.free_shipping_threshold:
        charge = ZERO
    cod = zone.cod_available and cfg.cod_enabled and country == "IN"
    min_days, max_days = zone.min_days, zone.max_days

    from . import providers

    if country == "IN" and providers.shiprocket_enabled():
        try:
            live = providers.serviceability(pincode, weight, cod)
            if live is None:
                return no
            cod = cod and live["cod"]
            min_days, max_days = live["days"], live["days"] + 2
        except Exception:  # courier outage must not stop checkout; fall back to the zone table
            log.exception("Shiprocket serviceability failed")
    today = timezone.localdate()
    return {"serviceable": True, "charge": charge, "cod_available": cod,
            "eta_from": str(today + timedelta(days=min_days)), "eta_to": str(today + timedelta(days=max_days)),
            "message": ""}
