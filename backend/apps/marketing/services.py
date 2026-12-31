from django.db import transaction
from django.utils import timezone

from apps.catalog.models import ProductVariant
from apps.core.money import money

from .models import SeasonalSale


def _targets(sale):
    qs = ProductVariant.objects.all()
    if sale.category_id:
        qs = qs.filter(product__category=sale.category_id)
    if sale.collection_id:
        qs = qs.filter(product__collections=sale.collection_id)
    return qs


@transaction.atomic
def sync_sales():
    """Start and end sales on schedule by rewriting variant prices, keeping the originals."""
    now = timezone.now()
    for sale in SeasonalSale.objects.select_for_update().order_by("id"):
        live = sale.is_active and sale.starts_at <= now < sale.ends_at
        if live and not sale.applied:
            taken = {k for s in SeasonalSale.objects.filter(applied=True) for k in s.originals}
            originals = {}
            for v in _targets(sale):
                if str(v.pk) in taken:  # sales do not stack
                    continue
                originals[str(v.pk)] = [str(v.price), str(v.compare_at_price) if v.compare_at_price else None]
                v.compare_at_price = v.compare_at_price or v.price
                v.price = money(v.price * (100 - sale.percent) / 100)
                v.save(update_fields=["price", "compare_at_price"])
            sale.originals, sale.applied = originals, True
            sale.save()
        elif not live and sale.applied:
            restore(sale)


def restore(sale):
    for pk, (price, compare) in sale.originals.items():
        ProductVariant.objects.filter(pk=pk).update(price=price, compare_at_price=compare)
    sale.originals, sale.applied = {}, False
    sale.save()
