import uuid

import pytest
from django.core.cache import cache
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.catalog.models import Category, Product, ProductVariant
from apps.core.models import StoreSettings
from apps.inventory.models import Inventory
from apps.shipping.models import Zone

ADDRESS = {"full_name": "Test Buyer", "phone": "9876543210", "line1": "1 Loom Street", "city": "Delhi",
           "state": "Delhi", "pincode": "110001", "country": "IN"}


@pytest.fixture(autouse=True)
def clean_cache():
    cache.clear()


@pytest.fixture
def shop(db):
    StoreSettings.load()
    Zone.objects.create(name="India", pincode_prefix="", charge=99)
    cat = Category.objects.create(name="Stoles", slug="stoles")
    product = Product.objects.create(name="Test Stole", slug="test-stole", category=cat, status="published")
    variant = ProductVariant.objects.create(product=product, sku="T-1", colour="Ivory", price=1000)
    Inventory.objects.create(variant=variant, on_hand=5)
    return variant


@pytest.fixture
def client():
    return APIClient()


@pytest.fixture
def admin_client(db):
    user = User.objects.create_user(email="boss@example.com", password="x-Strong-pass-1", role="admin")
    c = APIClient()
    c.force_login(user, backend="apps.accounts.backends.EmailOrPhoneBackend")
    return c


class Buyer:
    def __init__(self, client, variant):
        self.client, self.variant = client, variant

    def add(self, qty=1):
        return self.client.post("/api/cart/items", {"variant_id": self.variant.pk, "quantity": qty}, format="json")

    def checkout(self, method="online", key=None):
        return self.client.post("/api/checkout", {
            "email": "buyer@example.com", "address": ADDRESS, "payment_method": method},
            format="json", HTTP_IDEMPOTENCY_KEY=key or uuid.uuid4().hex)

    def post(self, order, action, data=None):
        return self.client.post(f"/api/orders/{order['number']}/{action}", data or {}, format="json",
                                HTTP_X_ORDER_TOKEN=order["token"])

    def pay(self, order, outcome="success"):
        started = self.post(order, "pay")
        assert started.status_code == 200, started.data
        result = self.post(order, "mock-pay", {"outcome": outcome})
        return self.post(order, "verify", result.data), result.data


@pytest.fixture
def buyer(client, shop):
    return Buyer(client, shop)
