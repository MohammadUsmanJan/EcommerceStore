from django.conf import settings
from django.contrib import admin
from django.db import connection
from django.http import JsonResponse
from django.urls import include, path, re_path
from django.views.static import serve
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework.routers import SimpleRouter

from apps.accounts import views as acc
from apps.adminapi import views as adm
from apps.cart import views as cart
from apps.catalog import views as cat
from apps.core.permissions import IsStaffRole
from apps.marketing import views as mkt
from apps.orders import views as orders


def health(request):
    with connection.cursor() as c:
        c.execute("SELECT 1")
    return JsonResponse({"status": "ok"})


public = SimpleRouter(trailing_slash=False)
public.register("addresses", acc.AddressViewSet, basename="address")

admin_router = SimpleRouter(trailing_slash=False)
for prefix, view in [
    ("products", adm.ProductAdmin), ("variants", adm.VariantAdmin), ("images", adm.ImageAdmin),
    ("categories", adm.CategoryAdmin), ("collections", adm.CollectionAdmin), ("coupons", adm.CouponAdmin),
    ("banners", adm.BannerAdmin), ("testimonials", adm.TestimonialAdmin), ("sales", adm.SaleAdmin),
    ("reviews", adm.ReviewAdmin), ("subscribers", adm.SubscriberAdmin), ("tickets", adm.TicketAdmin),
    ("zones", adm.ZoneAdmin), ("audit", adm.AuditAdmin), ("customers", adm.CustomerAdmin),
    ("inventory", adm.InventoryAdmin), ("orders", adm.OrderAdmin), ("returns", adm.ReturnAdmin),
]:
    admin_router.register(prefix, view, basename=f"admin-{prefix}")

api = [
    path("health", health),
    path("auth/me", acc.me),
    path("auth/register", acc.register),
    path("auth/login", acc.login_view),
    path("auth/logout", acc.logout_view),
    path("auth/verify", acc.verify),
    path("auth/resend", acc.resend_code),
    path("auth/password/forgot", acc.password_forgot),
    path("auth/password/reset", acc.password_reset),
    path("auth/password/change", acc.password_change),
    path("auth/google", acc.google_login),
    path("account/profile", acc.profile),
    path("account/orders", orders.MyOrders.as_view()),
    path("config", mkt.store_config),
    path("home", mkt.home),
    path("products", cat.ProductList.as_view()),
    path("products/autocomplete", cat.autocomplete),
    path("products/facets", cat.facets),
    path("products/<slug:slug>", cat.ProductDetail.as_view()),
    path("products/<slug:slug>/reviews", cat.add_review),
    path("categories", cat.CategoryList.as_view()),
    path("collections", cat.CollectionList.as_view()),
    path("delivery", mkt.delivery_check),
    path("cart", cart.cart_view),
    path("cart/items", cart.add_item),
    path("cart/items/<int:pk>", cart.change_item),
    path("cart/coupon", cart.coupon_view),
    path("cart/reminders-off", mkt.reminders_off),
    path("wishlist", cart.wishlist),
    path("checkout", orders.checkout),
    path("orders/track", orders.track),
    path("orders/<str:number>", orders.order_detail),
    path("orders/<str:number>/pay", orders.pay),
    path("orders/<str:number>/verify", orders.verify),
    path("orders/<str:number>/mock-pay", orders.mock_pay),
    path("orders/<str:number>/cancel", orders.cancel_order),
    path("orders/<str:number>/return", orders.return_order),
    path("orders/<str:number>/invoice", orders.invoice),
    path("webhooks/razorpay", orders.razorpay_webhook),
    path("webhooks/courier", orders.shiprocket_webhook),
    path("newsletter", mkt.subscribe),
    path("newsletter/unsubscribe", mkt.unsubscribe),
    path("contact", mkt.contact),
    path("stock-alerts", mkt.stock_alert),
    path("", include(public.urls)),
    path("admin/analytics", adm.analytics),
    path("admin/settings", adm.store_settings),
    path("admin/", include(admin_router.urls)),
    path("schema", SpectacularAPIView.as_view(permission_classes=[] if settings.DEBUG else [IsStaffRole])),
    path("docs", SpectacularSwaggerView.as_view(url="/api/schema",
                                                permission_classes=[] if settings.DEBUG else [IsStaffRole])),
]

urlpatterns = [path("api/", include(api)), path("django-admin/", admin.site.urls)]
# Local media. In production set AWS_STORAGE_BUCKET_NAME, or let Nginx serve the media volume.
if not getattr(settings, "AWS_STORAGE_BUCKET_NAME", ""):
    urlpatterns.append(re_path(r"^media/(?P<path>.*)$", serve, {"document_root": settings.MEDIA_ROOT}))
