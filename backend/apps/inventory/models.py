from django.db import models
from django.db.models import F, Q


class Inventory(models.Model):
    variant = models.OneToOneField("catalog.ProductVariant", on_delete=models.CASCADE, related_name="inventory")
    on_hand = models.PositiveIntegerField(default=0)
    reserved = models.PositiveIntegerField(default=0)
    low_stock_threshold = models.PositiveIntegerField(default=5)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = "inventory"
        constraints = [models.CheckConstraint(condition=Q(reserved__lte=F("on_hand")), name="reserved_lte_on_hand")]

    @property
    def available(self):
        return self.on_hand - self.reserved


class Reservation(models.Model):
    order = models.ForeignKey("orders.Order", on_delete=models.CASCADE, related_name="reservations")
    variant = models.ForeignKey("catalog.ProductVariant", on_delete=models.PROTECT)
    quantity = models.PositiveIntegerField()
    state = models.CharField(max_length=10, default="held",
                             choices=[(s, s) for s in ("held", "committed", "released")])
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["order", "variant"], name="one_reservation_per_line")]


class InventoryTransaction(models.Model):
    """Append-only history of every stock movement."""

    variant = models.ForeignKey("catalog.ProductVariant", on_delete=models.CASCADE, related_name="stock_history")
    kind = models.CharField(max_length=10, choices=[(k, k) for k in
                            ("reserve", "release", "sale", "restock", "adjust")])
    on_hand_change = models.IntegerField(default=0)
    reserved_change = models.IntegerField(default=0)
    note = models.CharField(max_length=200, blank=True)
    order = models.ForeignKey("orders.Order", null=True, blank=True, on_delete=models.SET_NULL)
    actor = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]
