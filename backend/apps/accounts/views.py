import requests
from django.conf import settings
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction
from django.middleware.csrf import get_token
from rest_framework import viewsets
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle

from apps.cart.services import merge_session_cart

from .models import Address, User
from .serializers import AddressSerializer, RegisterSerializer, UserSerializer
from .utils import consume_code, find_user, issue_code


def scoped(scope):
    return type(f"{scope.title()}Throttle", (ScopedRateThrottle,), {
        "allow_request": lambda self, request, view: (
            setattr(view, "throttle_scope", scope),
            ScopedRateThrottle.allow_request(self, request, view))[1]})


def sign_in(request, user):
    guest_cart = request.session.get("cart_id")
    login(request, user, backend="apps.accounts.backends.EmailOrPhoneBackend")
    merge_session_cart(user, guest_cart)
    request.session.pop("cart_id", None)


@api_view(["GET"])
def me(request):
    token = get_token(request)  # also sets the CSRF cookie
    user = request.user if request.user.is_authenticated else None
    return Response({"user": UserSerializer(user).data if user else None, "csrfToken": token,
                     "google_client_id": settings.GOOGLE_CLIENT_ID})


@api_view(["POST"])
@throttle_classes([scoped("auth")])
def register(request):
    s = RegisterSerializer(data=request.data)
    s.is_valid(raise_exception=True)
    data = dict(s.validated_data)
    password = data.pop("password")
    user = User.objects.create_user(password=password, **data)
    issue_code(user, "verify")
    sign_in(request, user)
    return Response(UserSerializer(user).data, status=201)


@api_view(["POST"])
@throttle_classes([scoped("auth")])
def login_view(request):
    user = authenticate(request, username=str(request.data.get("identifier", "")),
                        password=str(request.data.get("password", "")))
    if not user:
        return Response({"detail": "Incorrect email/mobile or password."}, status=400)
    sign_in(request, user)
    return Response(UserSerializer(user).data)


@api_view(["POST"])
def logout_view(request):
    logout(request)
    return Response(status=204)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@throttle_classes([scoped("auth")])
def verify(request):
    user = request.user
    if not consume_code(user, "verify", str(request.data.get("code", ""))):
        return Response({"detail": "That code is wrong or has expired."}, status=400)
    # The code was sent to email when there is one, otherwise to the phone.
    if user.email:
        user.email_verified = True
    else:
        user.phone_verified = True
    user.save()
    return Response(UserSerializer(user).data)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@throttle_classes([scoped("otp")])
def resend_code(request):
    issue_code(request.user, "verify")
    return Response({"detail": "A new code is on its way."})


@api_view(["POST"])
@throttle_classes([scoped("otp")])
def password_forgot(request):
    user = find_user(str(request.data.get("identifier", "")))
    if user and user.is_active:
        issue_code(user, "reset")
    return Response({"detail": "If that account exists, a reset code has been sent."})


@api_view(["POST"])
@throttle_classes([scoped("auth")])
def password_reset(request):
    user = find_user(str(request.data.get("identifier", "")))
    password = str(request.data.get("password", ""))
    try:
        validate_password(password, user)
    except ValidationError as e:
        return Response({"password": e.messages}, status=400)
    if not user or not consume_code(user, "reset", str(request.data.get("code", ""))):
        return Response({"detail": "That code is wrong or has expired."}, status=400)
    user.set_password(password)
    user.save()
    return Response({"detail": "Password updated. You can sign in now."})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@throttle_classes([scoped("auth")])
def password_change(request):
    user = request.user
    if user.has_usable_password() and not user.check_password(str(request.data.get("current", ""))):
        return Response({"detail": "Current password is incorrect."}, status=400)
    password = str(request.data.get("password", ""))
    try:
        validate_password(password, user)
    except ValidationError as e:
        return Response({"password": e.messages}, status=400)
    user.set_password(password)
    user.save()
    update_session_auth_hash(request, user)
    return Response({"detail": "Password updated."})


@api_view(["POST"])
@throttle_classes([scoped("auth")])
def google_login(request):
    if not settings.GOOGLE_CLIENT_ID:
        return Response({"detail": "Google sign-in is not configured."}, status=404)
    res = requests.get("https://oauth2.googleapis.com/tokeninfo",
                       params={"id_token": str(request.data.get("credential", ""))}, timeout=10)
    info = res.json() if res.ok else {}
    if (info.get("aud") != settings.GOOGLE_CLIENT_ID or info.get("email_verified") != "true"
            or info.get("iss") not in ("accounts.google.com", "https://accounts.google.com")):
        return Response({"detail": "Google sign-in failed."}, status=400)
    with transaction.atomic():
        user = User.objects.filter(email=info["email"].lower()).first()
        if not user:
            user = User.objects.create_user(
                email=info["email"], first_name=info.get("given_name", "")[:60],
                last_name=info.get("family_name", "")[:60], email_verified=True)
        elif not user.email_verified:
            # Someone may have pre-registered this address without owning it.
            user.set_unusable_password()
            user.email_verified = True
            user.save()
    if not user.is_active:
        return Response({"detail": "This account is disabled."}, status=403)
    sign_in(request, user)
    return Response(UserSerializer(user).data)


@api_view(["PATCH"])
@permission_classes([IsAuthenticated])
def profile(request):
    s = UserSerializer(request.user, data=request.data, partial=True)
    s.is_valid(raise_exception=True)
    s.save()
    return Response(s.data)


class AddressViewSet(viewsets.ModelViewSet):
    serializer_class = AddressSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = None

    def get_queryset(self):
        return Address.objects.filter(user=self.request.user)

    def _save(self, serializer, **kw):
        with transaction.atomic():
            obj = serializer.save(**kw)
            if obj.is_default:
                self.get_queryset().exclude(pk=obj.pk).update(is_default=False)

    def perform_create(self, serializer):
        self._save(serializer, user=self.request.user)

    def perform_update(self, serializer):
        self._save(serializer)
