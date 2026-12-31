import re

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from .models import Address, User
from .utils import find_user, normalize_phone


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "email", "phone", "first_name", "last_name", "role",
                  "email_verified", "phone_verified", "marketing_consent"]
        read_only_fields = ["id", "email", "phone", "role", "email_verified", "phone_verified"]


class RegisterSerializer(serializers.Serializer):
    identifier = serializers.CharField(max_length=200)
    password = serializers.CharField(max_length=128)
    first_name = serializers.CharField(max_length=60, required=False, allow_blank=True)
    last_name = serializers.CharField(max_length=60, required=False, allow_blank=True)
    marketing_consent = serializers.BooleanField(required=False)

    def validate(self, data):
        ident = data.pop("identifier").strip()
        if "@" in ident:
            data["email"] = serializers.EmailField().run_validation(ident).lower()
        else:
            data["phone"] = normalize_phone(ident)
            if not data["phone"]:
                raise serializers.ValidationError({"identifier": "Enter a valid email or mobile number."})
        if find_user(ident):
            raise serializers.ValidationError({"identifier": "An account already exists. Sign in instead."})
        try:
            validate_password(data["password"])
        except DjangoValidationError as e:
            raise serializers.ValidationError({"password": e.messages})
        return data


class AddressSerializer(serializers.ModelSerializer):
    class Meta:
        model = Address
        exclude = ["user"]

    def validate(self, data):
        country = (data.get("country") or getattr(self.instance, "country", "IN")).upper()
        data["country"] = country
        pin = data.get("pincode")
        if pin is not None:
            pattern = r"[1-9]\d{5}" if country == "IN" else r"[A-Za-z0-9 \-]{3,12}"
            if not re.fullmatch(pattern, pin):
                raise serializers.ValidationError({"pincode": "Enter a valid postal code."})
        if "phone" in data:
            phone = normalize_phone(data["phone"])
            if not phone:
                raise serializers.ValidationError({"phone": "Enter a valid mobile number."})
            data["phone"] = phone
        return data
