"""Shiprocket adapter (https://apidocs.shiprocket.in). Used only when SHIPPING_PROVIDER=shiprocket.
It has not been run against a live Shiprocket account."""
import requests
from django.conf import settings
from django.core.cache import cache

BASE = "https://apiv2.shiprocket.in/v1/external"


def shiprocket_enabled():
    return settings.SHIPPING_PROVIDER == "shiprocket" and bool(settings.SHIPROCKET_EMAIL)


def _token():
    token = cache.get("shiprocket_token")
    if not token:
        res = requests.post(f"{BASE}/auth/login", json={
            "email": settings.SHIPROCKET_EMAIL, "password": settings.SHIPROCKET_PASSWORD}, timeout=10)
        res.raise_for_status()
        token = res.json()["token"]
        cache.set("shiprocket_token", token, 60 * 60 * 24 * 8)
    return token


def _call(method, path, **kw):
    res = requests.request(method, BASE + path, headers={"Authorization": f"Bearer {_token()}"},
                           timeout=15, **kw)
    res.raise_for_status()
    return res.json()


def serviceability(pincode, weight_grams, cod):
    data = _call("GET", "/courier/serviceability/", params={
        "pickup_postcode": settings.SHIPROCKET_PICKUP_PINCODE, "delivery_postcode": pincode,
        "weight": max(weight_grams / 1000, 0.1), "cod": int(cod)})
    couriers = (data.get("data") or {}).get("available_courier_companies") or []
    if not couriers:
        return None
    return {"days": min(int(c.get("estimated_delivery_days") or 5) for c in couriers),
            "cod": any(c.get("cod") for c in couriers)}


def create_shipment(order):
    a = order.shipping_address
    first, _, last = a["full_name"].partition(" ")
    body = {
        "order_id": order.number, "order_date": order.created_at.strftime("%Y-%m-%d %H:%M"),
        "pickup_location": settings.SHIPROCKET_PICKUP_LOCATION,
        "billing_customer_name": first, "billing_last_name": last, "billing_address": a["line1"],
        "billing_address_2": a.get("line2", ""), "billing_city": a["city"], "billing_pincode": a["pincode"],
        "billing_state": a["state"], "billing_country": a.get("country", "IN"),
        "billing_email": order.email or settings.DEFAULT_FROM_EMAIL, "billing_phone": a["phone"][-10:],
        "shipping_is_billing": True,
        "order_items": [{"name": i.name, "sku": i.sku, "units": i.quantity,
                         "selling_price": str(i.total / i.quantity), "hsn": i.hsn_code}
                        for i in order.items.all()],
        "payment_method": "COD" if order.payment_method == "cod" else "Prepaid",
        "sub_total": str(order.total), "length": 30, "breadth": 25, "height": 5,
        "weight": max(order.weight_grams / 1000, 0.1),
    }
    created = _call("POST", "/orders/create/adhoc", json=body)
    shipment_id = created["shipment_id"]
    awb = _call("POST", "/courier/assign/awb", json={"shipment_id": shipment_id})
    data = awb["response"]["data"]
    return {"external_id": str(shipment_id), "tracking_number": data["awb_code"],
            "carrier": data.get("courier_name", "Shiprocket"),
            "tracking_url": f"https://shiprocket.co/tracking/{data['awb_code']}"}


def track(awb):
    data = _call("GET", f"/courier/track/awb/{awb}")
    rows = (data.get("tracking_data") or {}).get("shipment_track") or []
    return rows[0].get("current_status", "") if rows else ""


def map_status(text):
    t = (text or "").strip().lower()
    return {"delivered": "delivered", "out for delivery": "out_for_delivery", "in transit": "in_transit",
            "shipped": "in_transit", "picked up": "in_transit", "rto delivered": "returned"}.get(t)
