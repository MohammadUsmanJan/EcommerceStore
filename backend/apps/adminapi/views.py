import csv
import io
from datetime import timedelta
from decimal import Decimal, InvalidOperation

from django.db import transaction
from django.db.models import Count, DecimalField, F, Q, Sum, Value
from django.db.models.functions import Coalesce, TruncDay, TruncMonth, TruncWeek
from django.db.models.deletion import ProtectedError
from django.http import HttpResponse
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.utils.text import slugify
from rest_framework import mixins, viewsets
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from apps.accounts.models import User
from apps.cart.models import Coupon
from apps.catalog.models import (Category, Collection, Product, ProductImage, ProductVariant, Review,
                                 refresh_rating)
from apps.core.models import AuditLog, StoreSettings, audit
from apps.core.permissions import IsAdminRole, IsStaffRole, StaffReadAdminWrite
from apps.inventory import services as stock
from apps.inventory.models import Inventory, InventoryTransaction
from apps.marketing.models import (Banner, NewsletterSubscriber, SeasonalSale, SupportTicket, Testimonial)
from apps.marketing.services import restore, sync_sales
from apps.notifications.services import notify
from apps.orders import services
from apps.orders.invoice import invoice_pdf
from apps.orders.models import Order, OrderItem, Refund, ReturnRequest
from apps.shipping import providers
from apps.shipping.models import Zone

from . import serializers as s

SOLD = ["confirmed", "processing", "packed", "shipped", "out_for_delivery", "delivered", "return_requested"]


def csv_response(name, header, rows):
    res = HttpResponse(content_type="text/csv; charset=utf-8")
    res["Content-Disposition"] = f'attachment; filename="{name}.csv"'
    w = csv.writer(res)
    w.writerow(header)
    # Neutralise spreadsheet formulas hidden in customer-supplied text.
    safe = lambda c: "'" + c if isinstance(c, str) and c[:1] in "=+-@\t\r" else c
    for row in rows:
        w.writerow([safe(c) for c in row])
    return res


@api_view(["GET"])
@permission_classes([IsStaffRole])
def analytics(request):
    period = request.query_params.get("period", "day")
    trunc, days = {"day": (TruncDay, 30), "week": (TruncWeek, 84), "month": (TruncMonth, 365)}.get(
        period, (TruncDay, 30))
    sold = Order.objects.filter(status__in=SOLD)
    zero = Value(Decimal(0), output_field=DecimalField())
    totals = sold.aggregate(revenue=Coalesce(Sum("total"), zero), orders=Count("id"))
    series = (sold.filter(created_at__gte=timezone.now() - timedelta(days=days))
              .annotate(bucket=trunc("created_at")).values("bucket")
              .annotate(revenue=Sum("total"), orders=Count("id")).order_by("bucket"))
    items = OrderItem.objects.filter(order__status__in=SOLD)
    low = (Inventory.objects.filter(on_hand__lte=F("reserved") + F("low_stock_threshold"),
                                    variant__is_active=True).select_related("variant__product").order_by("on_hand"))
    return Response({
        "revenue": totals["revenue"], "orders": totals["orders"],
        "customers": User.objects.filter(role="customer").count(),
        "average_order_value": round(totals["revenue"] / totals["orders"], 2) if totals["orders"] else 0,
        "series": [{"date": r["bucket"].date().isoformat(), "revenue": r["revenue"], "orders": r["orders"]}
                   for r in series],
        "best_sellers": list(items.values("name").annotate(units=Sum("quantity"), revenue=Sum("total"))
                             .order_by("-units")[:8]),
        "by_category": list(items.values("category").annotate(revenue=Sum("total")).order_by("-revenue")),
        "pending_orders": Order.objects.filter(status__in=["pending_payment", "confirmed", "processing"]).count(),
        "cancelled_orders": Order.objects.filter(status="cancelled").count(),
        "refunded_orders": Order.objects.filter(payment_status__in=["refunded", "partially_refunded"]).count(),
        "low_stock_count": low.count(),
        "low_stock": [{"sku": i.variant.sku, "product": i.variant.product.name, "available": i.available}
                      for i in low[:10]],
    })


class AdminViewSet(viewsets.ModelViewSet):
    """CRUD with an audit trail."""

    permission_classes = [IsStaffRole]
    search = ()
    filters = ()

    def get_queryset(self):
        qs = super().get_queryset()
        p = self.request.query_params
        q = p.get("q", "").strip()
        if q and self.search:
            cond = Q()
            for f in self.search:
                cond |= Q(**{f"{f}__icontains": q})
            qs = qs.filter(cond)
        for f in self.filters:
            if p.get(f):
                qs = qs.filter(**{f: p[f]})
        return qs

    def perform_create(self, serializer):
        obj = serializer.save()
        audit(self.request, "create", obj)

    def perform_update(self, serializer):
        changed = sorted(serializer.validated_data)
        obj = serializer.save()
        audit(self.request, "update", obj, fields=changed)

    def perform_destroy(self, obj):
        audit(self.request, "delete", obj, name=str(obj))
        try:
            obj.delete()
        except ProtectedError:
            raise ValidationError({"detail": "It is used by orders or products. Archive or deactivate it instead."})


def crud(model, serializer, *, search=(), filters=(), perm=IsStaffRole, order="-id", methods=None):
    attrs = {"queryset": model.objects.all().order_by(order), "serializer_class": serializer,
             "search": search, "filters": filters, "permission_classes": [perm]}
    if methods:
        attrs["http_method_names"] = methods
    return type(f"{model.__name__}Admin", (AdminViewSet,), attrs)


CategoryAdmin = crud(Category, s.CategorySerializer, order="position")
CollectionAdmin = crud(Collection, s.CollectionSerializer)
CouponAdmin = crud(Coupon, s.CouponSerializer, search=("code",), perm=StaffReadAdminWrite)
BannerAdmin = crud(Banner, s.BannerSerializer)
TestimonialAdmin = crud(Testimonial, s.TestimonialSerializer)
ZoneAdmin = crud(Zone, s.ZoneSerializer, perm=StaffReadAdminWrite, order="pincode_prefix")
SubscriberAdmin = crud(NewsletterSubscriber, s.SubscriberSerializer, search=("email",),
                       methods=["get", "patch", "delete"])
AuditAdmin = crud(AuditLog, s.AuditSerializer, perm=IsAdminRole, methods=["get"])


class SaleAdmin(crud(SeasonalSale, s.SaleSerializer, perm=StaffReadAdminWrite)):
    def perform_create(self, serializer):
        super().perform_create(serializer)
        sync_sales()

    def perform_update(self, serializer):
        with transaction.atomic():
            if serializer.instance.applied:
                restore(serializer.instance)
            super().perform_update(serializer)
        sync_sales()

    def perform_destroy(self, obj):
        with transaction.atomic():
            if obj.applied:
                restore(obj)
            super().perform_destroy(obj)


class ReviewAdmin(crud(Review, s.ReviewSerializer, filters=("status",), methods=["get", "patch", "delete"])):
    def perform_update(self, serializer):
        super().perform_update(serializer)
        refresh_rating(serializer.instance.product_id)

    def perform_destroy(self, obj):
        pid = obj.product_id
        super().perform_destroy(obj)
        refresh_rating(pid)


class TicketAdmin(crud(SupportTicket, s.TicketSerializer, search=("email", "subject", "order_number"),
                       filters=("status",), methods=["get", "patch"])):
    def perform_update(self, serializer):
        before = serializer.instance.reply
        super().perform_update(serializer)
        t = serializer.instance
        if t.reply and t.reply != before:
            notify("support_reply", email=t.email, context={"subject": t.subject, "reply": t.reply})


class VariantAdmin(AdminViewSet):
    queryset = ProductVariant.objects.select_related("inventory", "product").order_by("id")
    serializer_class = s.VariantSerializer
    search = ("sku", "product__name")
    filters = ("product",)

    @transaction.atomic
    def perform_create(self, serializer):
        initial = serializer.validated_data.pop("initial_stock", 0)
        variant = serializer.save()
        Inventory.objects.create(variant=variant)
        if initial:
            stock.adjust(variant, initial, self.request.user, "Opening stock")
        audit(self.request, "create", variant)

    def perform_update(self, serializer):
        serializer.validated_data.pop("initial_stock", None)
        super().perform_update(serializer)


class ImageAdmin(AdminViewSet):
    queryset = ProductImage.objects.all()
    serializer_class = s.ImageSerializer
    filters = ("product",)


class ProductAdmin(AdminViewSet):
    queryset = (Product.objects.select_related("category")
                .prefetch_related("variants__inventory", "images", "collections").order_by("-id"))
    serializer_class = s.ProductSerializer
    search = ("name", "variants__sku")
    filters = ("status", "category", "is_featured")

    def get_queryset(self):
        return super().get_queryset().distinct()

    def perform_destroy(self, obj):  # products are archived so order history stays intact
        obj.status = "archived"
        obj.save(update_fields=["status"])
        audit(self.request, "archive", obj)

    COLUMNS = ["name", "category", "status", "description", "material", "pattern", "dimensions",
               "weight_grams", "origin", "craftsmanship", "care", "sku", "colour", "colour_hex", "design",
               "price", "compare_at_price", "stock"]

    @action(detail=False, methods=["get"])
    def export(self, request):
        rows = []
        for v in ProductVariant.objects.select_related("product__category", "inventory"):
            p = v.product
            rows.append([p.name, p.category.slug, p.status, p.description, p.material, p.pattern, p.dimensions,
                         p.weight_grams, p.origin, p.craftsmanship, p.care, v.sku, v.colour, v.colour_hex,
                         v.design, v.price, v.compare_at_price or "",
                         v.inventory.on_hand if hasattr(v, "inventory") else 0])
        return csv_response("products", self.COLUMNS, rows)

    @action(detail=False, methods=["post"], url_path="import")
    def import_csv(self, request):
        """One row per variant, matched by SKU. All rows are applied or none."""
        upload = request.FILES.get("file")
        if not upload or upload.size > 2 * 1024 * 1024:
            raise ValidationError({"detail": "Upload a CSV file under 2 MB."})
        try:
            rows = list(csv.DictReader(io.StringIO(upload.read().decode("utf-8-sig"))))
        except (UnicodeDecodeError, csv.Error):
            raise ValidationError({"detail": "The file is not a readable UTF-8 CSV."})
        errors, count = [], 0
        with transaction.atomic():
            for n, row in enumerate(rows, start=2):
                try:
                    with transaction.atomic():
                        self._import_row({k: (val or "").strip() for k, val in row.items() if k})
                    count += 1
                except (ValueError, KeyError, InvalidOperation, ValidationError) as e:
                    errors.append(f"Row {n}: {e}")
                except Exception as e:  # database constraint violations
                    errors.append(f"Row {n}: could not be saved ({type(e).__name__})")
            if errors:
                transaction.set_rollback(True)
        if errors:
            return Response({"errors": errors[:50]}, status=400)
        audit(request, "import", Product(), rows=count)
        return Response({"imported": count})

    def _import_row(self, r):
        if not r["sku"] or not r["name"]:
            raise ValueError("name and sku are required")
        category = Category.objects.filter(slug=r["category"]).first()
        if not category:
            raise ValueError(f"unknown category '{r['category']}'")
        status = r.get("status") or "draft"
        if status not in Product.Status.values:
            raise ValueError("status must be draft, published or archived")
        variant = ProductVariant.objects.filter(sku=r["sku"]).select_related("product").first()
        product = variant.product if variant else Product.objects.filter(name=r["name"]).first()
        if not product:
            product = Product(name=r["name"], slug=slugify(r["name"]), category=category)
        product.name, product.category, product.status = r["name"], category, status
        for f in ("description", "material", "pattern", "dimensions", "origin", "craftsmanship", "care"):
            if f in r:
                setattr(product, f, r[f])
        if r.get("weight_grams"):
            product.weight_grams = int(r["weight_grams"])
        product.save()
        price = Decimal(r["price"])
        compare = Decimal(r["compare_at_price"]) if r.get("compare_at_price") else None
        if not price.is_finite() or price <= 0 or (compare is not None and compare < price):
            raise ValueError("invalid price")
        variant = variant or ProductVariant(sku=r["sku"], product=product)
        variant.colour, variant.design = r["colour"], r.get("design", "")
        variant.colour_hex = r.get("colour_hex") or "#888888"
        variant.price, variant.compare_at_price = price, compare
        variant.save()
        inv, _ = Inventory.objects.get_or_create(variant=variant)
        if r.get("stock"):
            target = int(r["stock"])
            if target != inv.on_hand:
                stock.adjust(variant, target - inv.on_hand, self.request.user, "CSV import")


class InventoryAdmin(mixins.ListModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsStaffRole]
    serializer_class = s.InventorySerializer

    def get_queryset(self):
        qs = Inventory.objects.select_related("variant__product").order_by("variant__sku")
        p = self.request.query_params
        if p.get("q"):
            qs = qs.filter(Q(variant__sku__icontains=p["q"]) | Q(variant__product__name__icontains=p["q"]))
        if p.get("low"):
            qs = qs.filter(on_hand__lte=F("reserved") + F("low_stock_threshold"))
        return qs

    @action(detail=True, methods=["post"])
    def adjust(self, request, pk=None):
        inv = self.get_object()
        try:
            delta = int(request.data.get("delta"))
        except (TypeError, ValueError):
            raise ValidationError({"delta": "Enter a whole number."})
        note = str(request.data.get("note", ""))[:200]
        if not note:
            raise ValidationError({"note": "Say why the stock is changing."})
        try:
            inv = stock.adjust(inv.variant, delta, request.user, note)
        except ValueError as e:
            raise ValidationError({"detail": str(e)})
        audit(request, "stock_adjust", inv, delta=delta, note=note)
        return Response(self.get_serializer(inv).data)

    @action(detail=False, methods=["get"])
    def history(self, request):
        qs = InventoryTransaction.objects.select_related("variant", "order")
        if request.query_params.get("variant"):
            qs = qs.filter(variant_id=request.query_params["variant"])
        return Response(s.StockHistorySerializer(qs[:200], many=True).data)


class OrderAdmin(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsStaffRole]
    lookup_field = "number"

    def get_serializer_class(self):
        return s.OrderRowSerializer if self.action == "list" else s.AdminOrderSerializer

    def get_queryset(self):
        qs = Order.objects.all()
        p = self.request.query_params
        if p.get("q"):
            q = p["q"].strip()
            qs = qs.filter(Q(number__icontains=q) | Q(email__icontains=q) | Q(phone__icontains=q)
                           | Q(shipping_address__full_name__icontains=q))
        for field in ("status", "payment_status"):
            if p.get(field):
                qs = qs.filter(**{field: p[field]})
        if p.get("customer", "").isdigit():
            qs = qs.filter(user_id=p["customer"])
        for key, lookup in (("from", "created_at__date__gte"), ("to", "created_at__date__lte")):
            if p.get(key):
                try:
                    day = parse_date(p[key])
                except ValueError:
                    day = None
                if not day:
                    raise ValidationError({key: "Use YYYY-MM-DD."})
                qs = qs.filter(**{lookup: day})
        return qs

    def _run(self, request, name, fn, **data):
        order = self.get_object()
        try:
            fn(order)
        except services.CheckoutError as e:
            return Response({"detail": str(e)}, status=409)
        audit(request, name, order, **data)
        return Response(s.AdminOrderSerializer(self.get_object()).data)

    @action(detail=True, methods=["post"])
    def status(self, request, number=None):
        new = str(request.data.get("status", ""))
        if new in ("cancelled", "returned") and request.user.role != "admin":
            return Response({"detail": "Only an admin can do that, because it refunds money."}, status=403)
        note = str(request.data.get("note", ""))[:300]
        return self._run(request, "order_status",
                         lambda o: services.advance(o, new, request.user, note), status=new)

    @action(detail=True, methods=["post"])
    def shipment(self, request, number=None):
        d = request.data
        url = str(d.get("tracking_url", ""))[:200]
        if url and not url.startswith(("https://", "http://")):
            raise ValidationError({"tracking_url": "Must be a web address."})
        if not d.get("carrier") or not d.get("tracking_number"):
            raise ValidationError({"detail": "Carrier and tracking number are required."})
        return self._run(request, "shipment", lambda o: services.set_shipment(
            o, carrier=str(d["carrier"])[:60], tracking_number=str(d["tracking_number"])[:60], tracking_url=url))

    @action(detail=True, methods=["post"])
    def book(self, request, number=None):
        if not providers.shiprocket_enabled():
            return Response({"detail": "Shiprocket is not configured. Enter tracking details instead."}, status=409)

        def book(order):
            if hasattr(order, "shipment") and order.shipment.external_id:
                raise services.CheckoutError("A courier is already booked.")
            if order.status not in ("confirmed", "processing", "packed"):
                raise services.CheckoutError("This order is not ready to ship.")
            try:
                data = providers.create_shipment(order)
            except Exception as e:
                raise services.CheckoutError(f"Shiprocket booking failed: {type(e).__name__}")
            services.set_shipment(order, **data)

        return self._run(request, "book_courier", book)

    @action(detail=True, methods=["get"])
    def invoice(self, request, number=None):
        order = self.get_object()
        res = HttpResponse(invoice_pdf(order), content_type="application/pdf")
        res["Content-Disposition"] = f'attachment; filename="invoice-{order.number}.pdf"'
        return res

    @action(detail=False, methods=["get"])
    def export(self, request):
        rows = self.get_queryset().values_list(
            "number", "created_at", "shipping_address__full_name", "email", "phone", "status",
            "payment_status", "payment_method", "subtotal", "discount", "shipping_fee", "tax_included", "total")
        return csv_response("orders", ["number", "placed", "customer", "email", "phone", "status", "payment",
                                       "method", "subtotal", "discount", "shipping", "gst", "total"], rows)


class ReturnAdmin(viewsets.ViewSet):
    permission_classes = [IsStaffRole]

    def list(self, request):
        returns = ReturnRequest.objects.select_related("order").order_by("-id")[:200]
        refunds = Refund.objects.select_related("order").order_by("-id")[:200]
        return Response({
            "returns": [{"id": r.id, "order": r.order.number, "reason": r.reason, "status": r.status,
                         "created_at": r.created_at} for r in returns],
            "refunds": [{"id": r.id, "order": r.order.number, "amount": r.amount, "reason": r.reason,
                         "status": r.status, "created_at": r.created_at} for r in refunds],
        })

    @action(detail=True, methods=["post"], permission_classes=[IsAdminRole])
    def resolve(self, request, pk=None):
        ret = ReturnRequest.objects.filter(pk=pk).first()
        if not ret:
            return Response(status=404)
        act = str(request.data.get("action", ""))
        try:
            services.resolve_return(ret, act, request.user, str(request.data.get("note", "")),
                                    bool(request.data.get("restock", True)))
        except services.CheckoutError as e:
            return Response({"detail": str(e)}, status=409)
        audit(request, f"return_{act}", ret)
        return Response({"ok": True})

    @action(detail=True, methods=["post"], url_path="refund-paid", permission_classes=[IsAdminRole])
    def refund_paid(self, request, pk=None):
        refund = Refund.objects.filter(pk=pk).first()
        if not refund:
            return Response(status=404)
        try:
            services.mark_refund_done(refund, request.user)
        except services.CheckoutError as e:
            return Response({"detail": str(e)}, status=409)
        audit(request, "refund_marked_paid", refund)
        return Response({"ok": True})


class CustomerAdmin(AdminViewSet):
    serializer_class = s.CustomerSerializer
    http_method_names = ["get", "patch"]
    search = ("email", "phone", "first_name", "last_name")

    def get_queryset(self):
        self.queryset = User.objects.filter(role="customer").annotate(
            order_count=Count("orders", filter=Q(orders__status__in=SOLD)),
            spent=Sum("orders__total", filter=Q(orders__status__in=SOLD))).order_by("-date_joined")
        qs = super().get_queryset()
        if self.request.query_params.get("repeat"):
            qs = qs.filter(order_count__gte=2)
        return qs


@api_view(["GET", "PATCH"])
@permission_classes([StaffReadAdminWrite])
def store_settings(request):
    obj = StoreSettings.load()
    if request.method == "PATCH":
        ser = s.SettingsSerializer(obj, data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        ser.save()
        audit(request, "update", obj, fields=sorted(ser.validated_data))
    return Response(s.SettingsSerializer(obj).data)
