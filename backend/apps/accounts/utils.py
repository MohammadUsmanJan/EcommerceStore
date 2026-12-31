import re
import secrets
from datetime import timedelta

from django.contrib.auth.hashers import check_password, make_password
from django.utils import timezone


def normalize_phone(value):
    digits = re.sub(r"[^\d+]", "", value or "")
    if re.fullmatch(r"[6-9]\d{9}", digits):
        digits = "+91" + digits
    return digits if re.fullmatch(r"\+\d{8,15}", digits) else None


def find_user(identifier):
    from .models import User

    identifier = (identifier or "").strip()
    if "@" in identifier:
        return User.objects.filter(email=identifier.lower()).first()
    phone = normalize_phone(identifier)
    return User.objects.filter(phone=phone).first() if phone else None


def issue_code(user, purpose):
    from apps.notifications.services import notify

    from .models import OneTimeCode

    OneTimeCode.objects.filter(user=user, purpose=purpose, used=False).update(used=True)
    code = f"{secrets.randbelow(10**6):06d}"
    OneTimeCode.objects.create(
        user=user, purpose=purpose, code_hash=make_password(code),
        expires_at=timezone.now() + timedelta(minutes=10))
    notify("verify_account" if purpose == "verify" else "password_reset",
           user=user, context={"code": code}, sensitive=True)


def consume_code(user, purpose, code):
    from django.db import transaction

    from .models import OneTimeCode

    with transaction.atomic():
        row = (OneTimeCode.objects.select_for_update()
               .filter(user=user, purpose=purpose, used=False, expires_at__gt=timezone.now())
               .order_by("-id").first())
        if not row or row.attempts >= 5:
            return False
        row.attempts += 1
        ok = check_password(code or "", row.code_hash)
        row.used = ok
        row.save(update_fields=["attempts", "used"])
    return ok
