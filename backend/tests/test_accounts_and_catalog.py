import re

import pytest
from django.core import mail
from rest_framework.test import APIClient

pytestmark = pytest.mark.django_db(transaction=True)


def code_from_mail():
    return re.search(r"code is (\d{6})", mail.outbox[-1].body).group(1)


def test_register_verify_reset(client, shop):
    res = client.post("/api/auth/register", {"identifier": "New@Example.com", "password": "Loom-thread-42"},
                      format="json")
    assert res.status_code == 201, res.data
    assert client.post("/api/auth/verify", {"code": code_from_mail()}, format="json").data["email_verified"]
    client.post("/api/auth/logout")
    client.post("/api/auth/password/forgot", {"identifier": "new@example.com"}, format="json")
    res = client.post("/api/auth/password/reset", {
        "identifier": "new@example.com", "code": code_from_mail(), "password": "Weave-silk-77"}, format="json")
    assert res.status_code == 200, res.data
    assert client.post("/api/auth/login", {"identifier": "new@example.com", "password": "Weave-silk-77"},
                       format="json").status_code == 200


def test_phone_registration(client, shop):
    res = client.post("/api/auth/register", {"identifier": "9812345678", "password": "Loom-thread-42"},
                      format="json")
    assert res.status_code == 201 and res.data["phone"] == "+919812345678"


def test_guest_cart_merges_on_sign_in(client, shop):
    client.post("/api/cart/items", {"variant_id": shop.pk}, format="json")
    client.post("/api/auth/register", {"identifier": "m@example.com", "password": "Loom-thread-42"}, format="json")
    assert client.get("/api/cart").data["count"] == 1


def test_csrf_required_for_guests(shop):
    strict = APIClient(enforce_csrf_checks=True)
    res = strict.post("/api/cart/items", {"variant_id": shop.pk}, format="json")
    assert res.status_code == 403


def test_search_filters_and_sort(client, shop):
    assert client.get("/api/products?q=stole").data["count"] == 1
    assert client.get("/api/products?colour=Ivory&max_price=1500&available=1&sort=price_asc").data["count"] == 1
    assert client.get("/api/products?min_price=5000").data["count"] == 0
    assert client.get("/api/products?min_price=abc").status_code == 400
    assert client.get("/api/products/autocomplete?q=test").data[0]["slug"] == "test-stole"
    assert client.get("/api/products/test-stole").data["variants"][0]["available"] == 5


def test_csv_import_is_all_or_nothing(admin_client, shop):
    from django.core.files.uploadedfile import SimpleUploadedFile

    from apps.catalog.models import Product

    head = "name,category,status,sku,colour,price,stock\n"
    bad = SimpleUploadedFile("p.csv", (head + "A,stoles,draft,A-1,Red,100,2\nB,nope,draft,B-1,Red,100,2\n").encode())
    assert admin_client.post("/api/admin/products/import", {"file": bad}).status_code == 400
    assert not Product.objects.filter(name="A").exists()
    good = SimpleUploadedFile("p.csv", (head + "A,stoles,published,A-1,Red,100,2\n").encode())
    assert admin_client.post("/api/admin/products/import", {"file": good}).data == {"imported": 1}
