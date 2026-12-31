import secrets

from django.db import models


def token():
    return secrets.token_urlsafe(20)


class Banner(models.Model):
    placement = models.CharField(max_length=8, choices=[("hero", "hero"), ("promo", "promo")])
    title = models.CharField(max_length=120)
    subtitle = models.CharField(max_length=200, blank=True)
    cta_text = models.CharField(max_length=40, blank=True)
    link = models.CharField(max_length=200, default="/shop")
    image = models.ImageField(upload_to="banners/", blank=True)
    position = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    starts_at = models.DateTimeField(null=True, blank=True)
    ends_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["placement", "position", "id"]


class Testimonial(models.Model):
    name = models.CharField(max_length=80)
    location = models.CharField(max_length=80, blank=True)
    quote = models.CharField(max_length=400)
    is_active = models.BooleanField(default=True)


class NewsletterSubscriber(models.Model):
    email = models.EmailField(unique=True)
    token = models.CharField(max_length=40, default=token, unique=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)


class SupportTicket(models.Model):
    user = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL)
    name = models.CharField(max_length=120)
    email = models.EmailField()
    order_number = models.CharField(max_length=20, blank=True)
    subject = models.CharField(max_length=160)
    message = models.TextField(max_length=4000)
    reply = models.TextField(blank=True)
    status = models.CharField(max_length=8, default="open", choices=[("open", "open"), ("closed", "closed")])
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]


class StockAlert(models.Model):
    variant = models.ForeignKey("catalog.ProductVariant", on_delete=models.CASCADE)
    email = models.EmailField()
    notified_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)


class SeasonalSale(models.Model):
    name = models.CharField(max_length=80)
    percent = models.PositiveSmallIntegerField()
    category = models.ForeignKey("catalog.Category", null=True, blank=True, on_delete=models.CASCADE)
    collection = models.ForeignKey("catalog.Collection", null=True, blank=True, on_delete=models.CASCADE)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    is_active = models.BooleanField(default=True)
    applied = models.BooleanField(default=False)
    # {variant_id: [price, compare_at_price]} as they were before the sale
    originals = models.JSONField(default=dict, blank=True)

    class Meta:
        constraints = [models.CheckConstraint(condition=models.Q(percent__gte=1, percent__lte=90),
                                              name="sale_percent_range")]
