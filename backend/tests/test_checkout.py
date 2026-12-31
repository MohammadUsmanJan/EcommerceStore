import json
from datetime import timedelta

import pytest
from django.utils import timezone

from apps.accounts.models import User
from apps.cart.models import Coupon
from apps.inventory.models import Inventory
from apps.orders import services
from apps.orders.gateways import gateway, to_paise
from apps.orders.models import Order
from apps.orders.tasks import expire_pending_orders

pytestmark = pytest.mark.django_db(transaction=True)


def stock(v):
    i = Inventory.objects.get(variant=v)
    return i.on_hand, i.reserved


def make_order(buyer, qty=1, method="online"):
    assert buyer.add(qty).status_code == 201
    res = buyer.checkout(method)
    assert res.status_code == 201, res.data
    return res.data


def webhook(client, event, payload):
    body = json.dumps({"event": event, "payload": payload}).encode()
    gw = gateway("mock")
    from apps.orders.gateways import _sign

    return client.post("/api/webhooks/razorpay", body, content_type="application/json",
                       HTTP_X_RAZORPAY_SIGNATURE=_sign(gw.webhook_secret, body))


def test_online_order_reserves_then_sells(buyer):
    order = make_order(buyer, 2)
    assert stock(buyer.variant) == (5, 2)
    res, _ = buyer.pay(order)
    assert res.data == {"status": "confirmed", "payment_status": "paid"}
    assert stock(buyer.variant) == (3, 0)
    assert buyer.client.get("/api/cart").data["count"] == 0


def test_totals_include_shipping_and_gst(buyer):
    order = Order.objects.get(number=make_order(buyer)["number"])
    assert (order.subtotal, order.shipping_fee, order.total) == (1000, 99, 1099)
    assert str(order.tax_included) == "47.62"


def test_same_idempotency_key_gives_one_order(buyer):
    buyer.add()
    a = buyer.checkout(key="same-key-123")
    b = buyer.checkout(key="same-key-123")
    assert a.data["number"] == b.data["number"]
    assert Order.objects.count() == 1 and stock(buyer.variant) == (5, 1)


def test_new_attempt_releases_earlier_hold(buyer):
    buyer.add()
    buyer.checkout()
    buyer.checkout()
    assert stock(buyer.variant) == (5, 1)
    assert Order.objects.filter(status="pending_payment").count() == 1


def test_cannot_oversell(buyer, shop):
    from rest_framework.test import APIClient

    from conftest import Buyer

    make_order(buyer, 4)
    other = Buyer(APIClient(), shop)
    assert other.add(2).status_code == 409
    assert other.add(1).status_code == 201
    assert other.checkout().status_code == 201
    assert stock(shop) == (5, 5)


@pytest.mark.django_db(transaction=True)
def test_parallel_checkouts_take_last_piece_once(shop):
    from concurrent.futures import ThreadPoolExecutor

    from django.db import connections
    from rest_framework.test import APIClient

    from conftest import Buyer

    Inventory.objects.filter(variant=shop).update(on_hand=1)
    buyers = [Buyer(APIClient(), shop) for _ in range(4)]
    for b in buyers:
        b.add()

    def go(b):
        try:
            return b.checkout().status_code
        finally:
            connections.close_all()

    with ThreadPoolExecutor(4) as pool:
        codes = sorted(pool.map(go, buyers))
    assert codes == [201, 409, 409, 409]
    assert stock(shop) == (1, 1)


def test_forged_signature_rejected(buyer):
    order = make_order(buyer)
    buyer.post(order, "pay")
    data = buyer.post(order, "mock-pay", {"outcome": "success"}).data
    data["razorpay_signature"] = "0" * 64
    assert buyer.post(order, "verify", data).status_code == 409
    assert Order.objects.get().status == "pending_payment"


def test_failure_then_retry(buyer):
    order = make_order(buyer)
    res, _ = buyer.pay(order, "failure")
    assert res.data["payment_status"] == "failed"
    res, _ = buyer.pay(order, "success")
    assert res.data["status"] == "confirmed"
    assert stock(buyer.variant) == (4, 0)


def test_webhook_confirms_once_and_checks_signature(buyer):
    order = make_order(buyer)
    buyer.post(order, "pay")
    buyer.post(order, "mock-pay", {"outcome": "pending"})
    payment = Order.objects.get().payments.get()
    entity = {"id": "pay_x1", "order_id": payment.gateway_order_id, "amount": to_paise(payment.amount),
              "status": "captured", "method": "upi"}
    bad = buyer.client.post("/api/webhooks/razorpay", b"{}", content_type="application/json",
                            HTTP_X_RAZORPAY_SIGNATURE="nope")
    assert bad.status_code == 400
    for _ in range(3):
        assert webhook(buyer.client, "payment.captured", {"payment": {"entity": entity}}).status_code == 200
    assert stock(buyer.variant) == (4, 0)
    assert Order.objects.get().status == "confirmed"


def test_wrong_amount_is_not_accepted(buyer):
    order = make_order(buyer)
    buyer.post(order, "pay")
    payment = Order.objects.get().payments.get()
    entity = {"id": "pay_low", "order_id": payment.gateway_order_id, "amount": 100, "status": "captured"}
    webhook(buyer.client, "payment.captured", {"payment": {"entity": entity}})
    assert Order.objects.get().status == "pending_payment"


def test_duplicate_charge_is_refunded(buyer):
    order = make_order(buyer)
    buyer.pay(order)
    payment = Order.objects.get().payments.get(status="captured")
    entity = {"id": "pay_second", "order_id": payment.gateway_order_id, "amount": to_paise(payment.amount),
              "status": "captured"}
    webhook(buyer.client, "payment.captured", {"payment": {"entity": entity}})
    o = Order.objects.get()
    refund = o.refunds.get()
    assert refund.reason == "Duplicate payment" and refund.status == "processed"
    assert o.status == "confirmed" and o.payment_status == "paid"
    assert stock(buyer.variant) == (4, 0)


def test_expiry_releases_stock(buyer):
    make_order(buyer, 2)
    Order.objects.update(expires_at=timezone.now() - timedelta(minutes=1))
    assert expire_pending_orders() == 1
    assert stock(buyer.variant) == (5, 0)


def test_late_payment_after_sellout_is_refunded(buyer):
    order = make_order(buyer, 2)
    buyer.post(order, "pay")
    data = buyer.post(order, "mock-pay", {"outcome": "pending"}).data
    services.cancel(Order.objects.get(), note="expired")
    Inventory.objects.update(on_hand=1)
    payment = Order.objects.get().payments.get()
    gateway("mock").capture(data["razorpay_payment_id"], to_paise(payment.amount))
    services.verify_callback(Order.objects.get(), data["razorpay_order_id"], data["razorpay_payment_id"],
                             data["razorpay_signature"])
    o = Order.objects.get()
    assert o.status == "refunded" and stock(buyer.variant) == (1, 0)


def test_cancel_paid_order_refunds_and_restocks(buyer):
    order = make_order(buyer, 2)
    buyer.pay(order)
    assert buyer.post(order, "cancel").status_code == 204
    o = Order.objects.get()
    assert (o.status, o.payment_status) == ("refunded", "refunded")
    assert stock(buyer.variant) == (5, 0)


def test_cod_fulfilment_and_return(buyer, admin_client):
    order = make_order(buyer, 1, "cod")
    assert order["status"] == "confirmed" and stock(buyer.variant) == (4, 0)
    url = f"/api/admin/orders/{order['number']}/status"
    for status in ("packed", "shipped", "delivered"):
        res = admin_client.post(url, {"status": status}, format="json")
        assert res.status_code == 200, res.data
    assert Order.objects.get().payment_status == "paid"
    assert buyer.post(order, "return", {"reason": "Colour differs"}).status_code == 201
    ret = Order.objects.get().returns.get()
    for action in ("approve", "receive"):
        assert admin_client.post(f"/api/admin/returns/{ret.pk}/resolve", {"action": action},
                                 format="json").status_code == 200
    assert stock(buyer.variant) == (5, 0)
    refund = Order.objects.get().refunds.get()
    assert refund.status == "manual" and refund.amount == 1000
    assert admin_client.post(f"/api/admin/returns/{refund.pk}/refund-paid").status_code == 200
    assert Order.objects.get().status == "refunded"


def test_cannot_skip_statuses(buyer, admin_client):
    order = make_order(buyer, 1, "cod")
    res = admin_client.post(f"/api/admin/orders/{order['number']}/status", {"status": "delivered"}, format="json")
    assert res.status_code == 409


def test_coupon_limit_and_release(buyer):
    coupon = Coupon.objects.create(code="ONCE", kind="percent", value=10, usage_limit=1)
    buyer.add()
    assert buyer.client.post("/api/cart/coupon", {"code": "once"}, format="json").status_code == 200
    res = buyer.checkout()
    assert res.status_code == 201
    order = Order.objects.get()
    assert order.discount == 100 and order.total == 999
    services.cancel(order)
    coupon.refresh_from_db()
    assert coupon.used_count == 0


def test_orders_are_private(buyer, client):
    order = make_order(buyer)
    url = f"/api/orders/{order['number']}"
    assert client.get(url).status_code == 404
    assert client.get(url, HTTP_X_ORDER_TOKEN="wrong").status_code == 404
    assert client.get(url, HTTP_X_ORDER_TOKEN=order["token"]).status_code == 200


def test_customers_cannot_use_admin_api(client, shop):
    assert client.get("/api/admin/analytics").status_code == 401
    user = User.objects.create_user(email="c@example.com", password="x-Strong-pass-1")
    client.force_login(user, backend="apps.accounts.backends.EmailOrPhoneBackend")
    assert client.get("/api/admin/orders").status_code == 403


def test_invoice_and_analytics(buyer, admin_client):
    order = make_order(buyer, 1, "cod")
    pdf = buyer.client.get(f"/api/orders/{order['number']}/invoice?token={order['token']}")
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
    for period in ("day", "week", "month"):
        data = admin_client.get(f"/api/admin/analytics?period={period}").data
        assert data["orders"] == 1 and data["series"]
