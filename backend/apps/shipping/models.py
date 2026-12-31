from django.db import models


class Zone(models.Model):
    """Delivery rules matched by the longest postal-code prefix. Empty prefix = country default."""

    name = models.CharField(max_length=80)
    country = models.CharField(max_length=2, default="IN")
    pincode_prefix = models.CharField(max_length=10, blank=True)
    charge = models.DecimalField(max_digits=8, decimal_places=2)
    charge_per_extra_500g = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    free_shipping_eligible = models.BooleanField(default=True)
    serviceable = models.BooleanField(default=True)
    cod_available = models.BooleanField(default=True)
    min_days = models.PositiveSmallIntegerField(default=3)
    max_days = models.PositiveSmallIntegerField(default=7)

    class Meta:
        ordering = ["country", "pincode_prefix"]
        constraints = [models.UniqueConstraint(fields=["country", "pincode_prefix"], name="zone_unique")]
