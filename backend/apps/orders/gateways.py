"""Payment providers. Both sign the same way Razorpay does, so one verification path serves both."""
import hashlib
import hmac
import secrets

import requests
from django.conf import settings
from django.core.cache import cache


def _sign(secret, message):
    return hmac.new(secret.encode(), message, hashlib.sha256).hexdigest()


def to_paise(amount):
    return int((amount * 100).to_integral_value())


class Razorpay:
    name = "razorpay"
    base = "https://api.razorpay.com/v1"

    @property
    def key_id(self):
        return settings.RAZORPAY_KEY_ID

    @property
    def secret(self):
        return settings.RAZORPAY_KEY_SECRET

    @property
    def webhook_secret(self):
        return settings.RAZORPAY_WEBHOOK_SECRET

    def _call(self, method, path, **kw):
        res = requests.request(method, self.base + path, auth=(self.key_id, self.secret), timeout=15, **kw)
        res.raise_for_status()
        return res.json()

    def create_order(self, amount, receipt):
        return self._call("POST", "/orders", json={
            "amount": to_paise(amount), "currency": "INR", "receipt": receipt, "payment_capture": 1})["id"]

    def fetch_payment(self, payment_id):
        return self._call("GET", f"/payments/{requests.utils.quote(payment_id, safe='')}")

    def order_payments(self, order_id):
        return self._call("GET", f"/orders/{order_id}/payments").get("items", [])

    def capture(self, payment_id, paise):
        return self._call("POST", f"/payments/{payment_id}/capture", json={"amount": paise, "currency": "INR"})

    def refund(self, payment_id, amount, key):
        # `receipt` must be unique per refund at Razorpay, which stops a retry paying out twice.
        existing = self._call("GET", f"/payments/{payment_id}/refunds").get("items", [])
        for r in existing:
            if r.get("receipt") == key:
                return r
        return self._call("POST", f"/payments/{payment_id}/refund",
                          json={"amount": to_paise(amount), "receipt": key})

    def verify_payment_signature(self, order_id, payment_id, signature):
        return hmac.compare_digest(_sign(self.secret, f"{order_id}|{payment_id}".encode()), signature or "")

    def verify_webhook(self, body, signature):
        return hmac.compare_digest(_sign(self.webhook_secret, body), signature or "")


class Mock(Razorpay):
    """Local stand-in for demos and tests. No money moves."""

    name = "mock"
    key_id = "mock_key"

    @property
    def secret(self):
        return "mock:" + settings.SECRET_KEY

    webhook_secret = secret

    def create_order(self, amount, receipt):
        return f"order_mock_{secrets.token_hex(8)}"

    def simulate(self, order_id, amount, status):
        payment_id = f"pay_mock_{secrets.token_hex(8)}"
        entity = {"id": payment_id, "order_id": order_id, "amount": to_paise(amount), "status": status,
                  "method": "upi"}
        cache.set(f"mockpay:{payment_id}", entity, 86400)
        cache.set(f"mockorder:{order_id}", (cache.get(f"mockorder:{order_id}") or []) + [payment_id], 86400)
        return payment_id, _sign(self.secret, f"{order_id}|{payment_id}".encode())

    def fetch_payment(self, payment_id):
        return cache.get(f"mockpay:{payment_id}") or {"id": payment_id, "status": "failed"}

    def order_payments(self, order_id):
        return [self.fetch_payment(p) for p in cache.get(f"mockorder:{order_id}") or []]

    def capture(self, payment_id, paise):
        entity = {**self.fetch_payment(payment_id), "status": "captured"}
        cache.set(f"mockpay:{payment_id}", entity, 86400)
        return entity

    def refund(self, payment_id, amount, key):
        return {"id": f"rfnd_mock_{key}", "status": "processed"}


def gateway(name=None):
    return {"razorpay": Razorpay, "mock": Mock}[name or settings.PAYMENT_PROVIDER]()
