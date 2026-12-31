import os
import secrets

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils.text import slugify

from apps.accounts.models import User
from apps.cart.models import Coupon
from apps.catalog.models import Category, Collection, Product, ProductImage, ProductVariant
from apps.core import art
from apps.core.models import StoreSettings
from apps.inventory.models import Inventory
from apps.inventory.services import adjust
from apps.marketing.models import Banner, Testimonial
from apps.shipping.models import Zone

COLOURS = {"Ivory": "#e8dfc8", "Charcoal": "#34322f", "Umber": "#6b4a32", "Maroon": "#6e1f2a",
           "Indigo": "#27335c", "Olive": "#5c5f3a", "Sand": "#b9a27c", "Red": "#9b1c24",
           "Rose": "#b9767a", "Teal": "#1f5c5a", "White": "#f1efe9", "Black": "#1c1b1a"}

CARE = {"wool": "Dry clean only. Store folded in a cotton bag with cedar. Do not wring or hang.",
        "silk": "Dry clean recommended. Iron on low heat on the reverse.",
        "cotton": "Gentle hand wash in cold water with mild soap. Dry in shade. Warm iron.",
        "modal": "Hand wash cold. Dry flat in shade. Low iron."}

# name, category, material, pattern, price, mrp, colours, origin, collections
PRODUCTS = [
    ("Noor Modal Stole", "stoles", "Modal", "Solid", 899, 1199, ["Ivory", "Rose", "Olive"], "Surat", ["everyday"]),
    ("Saanjh Ombre Stole", "stoles", "Viscose", "Ombre", 749, 999, ["Umber", "Indigo"], "Surat", ["summer", "everyday"]),
    ("Kairi Paisley Silk Stole", "stoles", "Silk", "Paisley", 1899, 2399, ["Maroon", "Teal"], "Varanasi", ["festive"]),
    ("Dhaari Cotton Stole", "stoles", "Cotton", "Stripe", 649, None, ["Sand", "Indigo"], "Bhagalpur", ["summer"]),
    ("Zari Edge Festive Stole", "stoles", "Silk Blend", "Embroidered", 1599, 1999, ["Ivory", "Black"], "Varanasi", ["festive"]),
    ("Kashmir Sozni Shawl", "shawls", "Pashmina", "Embroidered", 11999, 13999, ["Ivory", "Charcoal"], "Srinagar", ["festive", "winter"]),
    ("Jamawar Paisley Shawl", "shawls", "Wool", "Paisley", 3999, 4999, ["Maroon", "Indigo"], "Amritsar", ["winter", "festive"]),
    ("Himal Fine Wool Shawl", "shawls", "Wool", "Solid", 2499, 2999, ["Umber", "Charcoal", "Sand"], "Kullu", ["winter"]),
    ("Kullu Border Shawl", "shawls", "Wool", "Stripe", 2199, None, ["Olive", "Black"], "Kullu", ["winter"]),
    ("Herringbone Men's Shawl", "shawls", "Merino Wool", "Houndstooth", 2999, 3499, ["Charcoal", "Sand"], "Ludhiana", ["winter"]),
    ("Classic Red Check Ghutra", "ghutras", "Cotton", "Check jacquard", 599, 799, ["Red"], "Ludhiana", ["everyday"]),
    ("Pure White Ghutra", "ghutras", "Cotton", "Solid", 499, None, ["White"], "Surat", ["everyday", "summer"]),
    ("Monochrome Check Ghutra", "ghutras", "Cotton", "Check jacquard", 699, 899, ["Black", "Charcoal"], "Ludhiana", ["everyday"]),
    ("Desert Jacquard Shemagh", "ghutras", "Cotton Blend", "Check jacquard", 849, 999, ["Sand", "Olive"], "Surat", ["summer"]),
    ("Heritage Embroidered Ghutra", "ghutras", "Cotton", "Embroidered", 1299, 1599, ["White", "Ivory"], "Surat", ["festive"]),
]

COLLECTIONS = [
    ("festive", "The Festive Edit", "Silk, zari and hand-finished pieces for weddings and Eid.", "#6e1f2a", True, True),
    ("winter", "Winter Warmth", "Wool and pashmina shawls for the cold months.", "#34322f", True, True),
    ("summer", "Summer Light", "Airy cottons and viscose.", "#b9a27c", False, True),
    ("everyday", "Everyday Essentials", "Pieces to reach for daily.", "#6b4a32", True, False),
]


class Command(BaseCommand):
    help = "Load sample categories, products, delivery zones, offers and an admin account."

    def add_arguments(self, parser):
        parser.add_argument("--with-admin", action="store_true")

    @transaction.atomic
    def handle(self, *args, **opts):
        StoreSettings.load()
        if not Zone.objects.exists():
            Zone.objects.create(name="Rest of India", pincode_prefix="", charge=99, charge_per_extra_500g=40,
                                min_days=4, max_days=8)
            Zone.objects.create(name="Delhi NCR", pincode_prefix="11", charge=59, min_days=2, max_days=4)
            Zone.objects.create(name="Mumbai", pincode_prefix="40", charge=69, min_days=3, max_days=5)
            Zone.objects.create(name="Kashmir and Ladakh", pincode_prefix="19", charge=149, cod_available=False,
                                min_days=6, max_days=12)
            Zone.objects.create(name="Andaman and Nicobar", pincode_prefix="744", charge=249, serviceable=False,
                                free_shipping_eligible=False)
        if opts["with_admin"]:
            self.make_admin()
        if Product.objects.exists():
            self.stdout.write("Catalogue already present; skipping sample data.")
            return
        cats = {}
        for i, (slug, name, desc, hexc, pat) in enumerate([
            ("stoles", "Stoles", "Light, versatile drapes in silk, modal and cotton.", "#b9767a", "Paisley"),
            ("shawls", "Shawls", "Wool and pashmina, woven and embroidered.", "#6b4a32", "Stripe"),
            ("ghutras", "Ghutras", "Classic headwear in crisp cotton, plain and jacquard.", "#9b1c24", "Check")]):
            cats[slug] = c = Category.objects.create(name=name, slug=slug, description=desc, position=i)
            c.image.save(f"{slug}.webp", art.as_file(art.textile(hexc, pat, 1), f"{slug}.webp"))
        cols = {}
        for slug, name, desc, hexc, featured, seasonal in COLLECTIONS:
            cols[slug] = c = Collection.objects.create(
                name=name, slug=slug, description=desc, is_featured=featured, is_seasonal=seasonal)
            c.image.save(f"{slug}.webp", art.as_file(art.textile(hexc, "Embroidered", 2), f"{slug}.webp"))
        for n, (name, cat, material, pattern, price, mrp, colours, origin, groups) in enumerate(PRODUCTS):
            family = "silk" if "Silk" in material else "cotton" if "Cotton" in material else \
                "modal" if material in ("Modal", "Viscose") else "wool"
            noun = {"stoles": "stole", "shawls": "shawl", "ghutras": "ghutra"}[cat]
            product = Product.objects.create(
                name=name, slug=slugify(name), category=cats[cat], status="published",
                description=f"The {name} is a {pattern.lower()} {noun} in {material.lower()}, "
                            "finished with a woven border and hand-knotted fringe. (Sample description.)",
                material=material, pattern=pattern, origin=f"{origin}, India",
                dimensions={"stoles": "200 x 70 cm", "shawls": "205 x 100 cm", "ghutras": "140 x 140 cm"}[cat],
                weight_grams={"stoles": 180, "shawls": 420, "ghutras": 160}[cat],
                craftsmanship="Sample text. Describe the weaver, loom and finishing process for this piece.",
                care=CARE[family], is_featured=n % 3 == 0)
            product.collections.set([cols[g] for g in groups])
            for ci, colour in enumerate(colours):
                v = ProductVariant.objects.create(
                    product=product, sku=f"{cat[:2].upper()}{n + 1:03d}-{colour[:3].upper()}", colour=colour,
                    colour_hex=COLOURS[colour], price=price, compare_at_price=mrp)
                Inventory.objects.create(variant=v)
                adjust(v, [25, 12, 4][ci % 3], note="Opening stock (sample)")
                for view in ([0, 1, 2] if ci == 0 else [0]):
                    fname = f"{product.slug}-{colour.lower()}-{view}.webp"
                    img = ProductImage(product=product, colour=colour, position=ci * 3 + view,
                                       alt=f"{name} in {colour}" + [" drape", " weave detail", " folded"][view])
                    img.image.save(fname, art.as_file(art.textile(COLOURS[colour], pattern, view, seed=n), fname))
            self.stdout.write(f"  {name}")
        for pos, (placement, title, sub, cta, link, hexc) in enumerate([
            ("hero", "Woven with heritage", "Stoles, shawls and ghutras finished by hand.", "Explore the collection", "/shop", "#4a2f24"),
            ("promo", "The Festive Edit", "Use WELCOME10 for 10% off your first order.", "Shop festive", "/collections/festive", "#6e1f2a")]):
            b = Banner.objects.create(placement=placement, title=title, subtitle=sub, cta_text=cta, link=link, position=pos)
            b.image.save(f"banner{pos}.webp", art.as_file(
                art.textile(hexc, "Paisley", 0, size=(1920, 900)), f"banner{pos}.webp"))
        Coupon.objects.create(code="WELCOME10", description="10% off your first order", kind="percent",
                              value=10, max_discount=500)
        Coupon.objects.create(code="FLAT200", description="₹200 off above ₹1,999", kind="fixed", value=200,
                              min_subtotal=1999)
        for quote_text in ["Replace this with a real customer's words, shared with permission.",
                           "A second sample testimonial. Edit or delete it from the dashboard."]:
            Testimonial.objects.create(name="Sample testimonial", location="", quote=quote_text)

    def make_admin(self):
        email = os.environ.get("SEED_ADMIN_EMAIL", "admin@example.com")
        if User.objects.filter(email=email).exists():
            return
        password = os.environ.get("SEED_ADMIN_PASSWORD") or secrets.token_urlsafe(12)
        User.objects.create_superuser(email=email, password=password, first_name="Store", last_name="Admin")
        self.stdout.write(f"Admin account: {email}  password: {password}")
