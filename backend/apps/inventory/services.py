"""All stock movements go through here. Each update is a single conditional SQL UPDATE,
so two shoppers can never both take the last piece."""
from django.db import transaction
from django.db.models import F

from .models import Inventory, InventoryTransaction, Reservation


class OutOfStock(Exception):
    def __init__(self, variant):
        self.variant = variant
        super().__init__(f"Not enough stock for {variant}")


def available_for(variant):
    inv = getattr(variant, "inventory", None)
    return max(inv.available, 0) if inv else 0


def _log(variant_id, kind, on_hand=0, reserved=0, order=None, actor=None, note=""):
    InventoryTransaction.objects.create(
        variant_id=variant_id, kind=kind, on_hand_change=on_hand, reserved_change=reserved,
        order=order, actor=actor, note=note)


@transaction.atomic
def reserve(order):
    # Lock rows in a stable order to avoid deadlocks between concurrent checkouts.
    for item in order.items.select_related("variant__product").order_by("variant_id"):
        rows = Inventory.objects.filter(
            variant=item.variant, on_hand__gte=F("reserved") + item.quantity
        ).update(reserved=F("reserved") + item.quantity)
        if not rows:
            raise OutOfStock(item.variant)
        Reservation.objects.update_or_create(
            order=order, variant=item.variant, defaults={"quantity": item.quantity, "state": "held"})
        _log(item.variant_id, "reserve", reserved=item.quantity, order=order)


@transaction.atomic
def release(order, note="released"):
    for r in order.reservations.select_for_update().filter(state="held").order_by("variant_id"):
        Inventory.objects.filter(variant_id=r.variant_id).update(reserved=F("reserved") - r.quantity)
        r.state = "released"
        r.save(update_fields=["state"])
        _log(r.variant_id, "release", reserved=-r.quantity, order=order, note=note)


@transaction.atomic
def commit(order):
    """Turn a hold into a sale. If the hold lapsed, take from free stock or raise OutOfStock."""
    if order.reservations.filter(state="released").exists():
        reserve(order)
    for r in order.reservations.select_for_update().filter(state="held").order_by("variant_id"):
        Inventory.objects.filter(variant_id=r.variant_id).update(
            on_hand=F("on_hand") - r.quantity, reserved=F("reserved") - r.quantity)
        r.state = "committed"
        r.save(update_fields=["state"])
        _log(r.variant_id, "sale", on_hand=-r.quantity, reserved=-r.quantity, order=order)


@transaction.atomic
def restock(order, note, actor=None):
    """Put sold units back (cancellation or accepted return). Safe to call twice."""
    for r in order.reservations.select_for_update().filter(state="committed").order_by("variant_id"):
        Inventory.objects.filter(variant_id=r.variant_id).update(on_hand=F("on_hand") + r.quantity)
        r.state = "released"
        r.save(update_fields=["state"])
        _log(r.variant_id, "restock", on_hand=r.quantity, order=order, actor=actor, note=note)
        _stock_alerts(r.variant_id)


@transaction.atomic
def adjust(variant, delta, actor=None, note=""):
    Inventory.objects.get_or_create(variant=variant)
    inv = Inventory.objects.select_for_update().get(variant=variant)
    new = inv.on_hand + delta
    if new < inv.reserved:
        raise ValueError(f"Stock cannot go below the {inv.reserved} units held by open checkouts.")
    was_out = inv.available <= 0
    inv.on_hand = new
    inv.save(update_fields=["on_hand", "updated_at"])
    _log(variant.pk, "adjust", on_hand=delta, actor=actor, note=note)
    if was_out and inv.available > 0:
        _stock_alerts(variant.pk)
    return inv


def _stock_alerts(variant_id):
    from apps.notifications.tasks import back_in_stock

    transaction.on_commit(lambda: back_in_stock.delay(variant_id))
