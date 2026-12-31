from rest_framework import serializers

from apps.inventory.services import available_for

from .models import Category, Collection, Product, ProductImage, ProductVariant, Review


def file_url(f):
    return f.url if f else None


class CategorySerializer(serializers.ModelSerializer):
    image = serializers.SerializerMethodField()

    class Meta:
        model = Category
        fields = ["id", "name", "slug", "description", "image"]

    def get_image(self, o):
        return file_url(o.image)


class CollectionSerializer(serializers.ModelSerializer):
    image = serializers.SerializerMethodField()

    class Meta:
        model = Collection
        fields = ["id", "name", "slug", "description", "image", "is_featured", "is_seasonal"]

    def get_image(self, o):
        return file_url(o.image)


class ImageSerializer(serializers.ModelSerializer):
    url = serializers.SerializerMethodField()

    class Meta:
        model = ProductImage
        fields = ["id", "url", "alt", "colour"]

    def get_url(self, o):
        return file_url(o.image)


class VariantSerializer(serializers.ModelSerializer):
    available = serializers.SerializerMethodField()

    class Meta:
        model = ProductVariant
        fields = ["id", "sku", "colour", "colour_hex", "design", "price", "compare_at_price", "available"]

    def get_available(self, o):
        return min(available_for(o), 10)  # do not publish exact stock levels


def active_variants(p):
    return [v for v in p.variants.all() if v.is_active]


class ProductCardSerializer(serializers.ModelSerializer):
    category = serializers.CharField(source="category.slug")
    price = serializers.SerializerMethodField()
    compare_at_price = serializers.SerializerMethodField()
    images = serializers.SerializerMethodField()
    in_stock = serializers.SerializerMethodField()
    variants = serializers.SerializerMethodField()

    class Meta:
        model = Product
        fields = ["id", "name", "slug", "category", "material", "pattern", "price", "compare_at_price",
                  "images", "in_stock", "variants", "rating_avg", "rating_count"]

    def _cheapest(self, p):
        vs = active_variants(p)
        return min(vs, key=lambda v: v.price) if vs else None

    def get_price(self, p):
        v = self._cheapest(p)
        return str(v.price) if v else None

    def get_compare_at_price(self, p):
        v = self._cheapest(p)
        return str(v.compare_at_price) if v and v.compare_at_price else None

    def get_images(self, p):
        return ImageSerializer(list(p.images.all())[:2], many=True).data

    def get_in_stock(self, p):
        return any(available_for(v) > 0 for v in active_variants(p))

    def get_variants(self, p):
        return VariantSerializer(active_variants(p), many=True).data


class ReviewSerializer(serializers.ModelSerializer):
    author = serializers.SerializerMethodField()

    class Meta:
        model = Review
        fields = ["id", "author", "rating", "title", "body", "verified_purchase", "created_at"]
        read_only_fields = ["verified_purchase", "created_at"]

    def get_author(self, o):
        return o.user.first_name or "Customer"


class ProductDetailSerializer(ProductCardSerializer):
    category_name = serializers.CharField(source="category.name")
    images = ImageSerializer(many=True)
    reviews = serializers.SerializerMethodField()
    related = serializers.SerializerMethodField()

    class Meta(ProductCardSerializer.Meta):
        fields = ProductCardSerializer.Meta.fields + [
            "category_name", "description", "dimensions", "weight_grams", "craftsmanship", "origin", "care",
            "seo_title", "seo_description", "reviews", "related"]

    def get_reviews(self, p):
        qs = p.reviews.filter(status="approved").select_related("user")[:20]
        return ReviewSerializer(qs, many=True).data

    def get_related(self, p):
        from .views import published

        qs = published().filter(category=p.category).exclude(pk=p.pk).order_by("-sales_count")[:4]
        return ProductCardSerializer(qs, many=True).data
