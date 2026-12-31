from django.conf import settings
from django.db import models


class StoreSettings(models.Model):
    """Single row of business configuration, editable from the dashboard."""

    store_name = models.CharField(max_length=80, default="Saanjh")
    support_email = models.EmailField(default="support@example.com")
    support_phone = models.CharField(max_length=20, default="+91 00000 00000")
    business_address = models.TextField(default="Add your registered business address")
    gstin = models.CharField(max_length=20, blank=True)
    instagram_url = models.URLField(blank=True, default="https://instagram.com/")
    facebook_url = models.URLField(blank=True)
    # Indian GST on made-up textiles: one rate up to the threshold per piece, a higher one above.
    gst_threshold = models.DecimalField(max_digits=10, decimal_places=2, default=2500)
    gst_rate_low = models.DecimalField(max_digits=4, decimal_places=2, default=5)
    gst_rate_high = models.DecimalField(max_digits=4, decimal_places=2, default=18)
    free_shipping_threshold = models.DecimalField(max_digits=10, decimal_places=2, default=1999)
    cod_enabled = models.BooleanField(default=True)
    cod_fee = models.DecimalField(max_digits=8, decimal_places=2, default=49)
    cod_max_order = models.DecimalField(max_digits=10, decimal_places=2, default=10000)
    international_enabled = models.BooleanField(default=False)
    reservation_minutes = models.PositiveIntegerField(default=30)
    return_window_days = models.PositiveIntegerField(default=7)

    class Meta:
        verbose_name_plural = "store settings"

    @classmethod
    def load(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj


class AuditLog(models.Model):
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    action = models.CharField(max_length=60)
    object_type = models.CharField(max_length=60)
    object_id = models.CharField(max_length=40, blank=True)
    data = models.JSONField(default=dict, blank=True)
    ip = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["object_type", "object_id"])]


def audit(request, action, obj, **data):
    AuditLog.objects.create(
        actor=request.user if request.user.is_authenticated else None,
        action=action,
        object_type=obj.__class__.__name__,
        object_id=str(obj.pk or ""),
        data=data,
        ip=request.META.get("REMOTE_ADDR"),
    )
