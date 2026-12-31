from django.contrib.auth.backends import ModelBackend

from .models import User
from .utils import find_user


class EmailOrPhoneBackend(ModelBackend):
    def authenticate(self, request, username=None, password=None, **kwargs):
        identifier = username or kwargs.get("email")
        if not identifier or not password:
            return None
        user = find_user(identifier)
        if user is None:
            User().set_password(password)  # keep timing similar for unknown accounts
            return None
        if user.check_password(password) and self.user_can_authenticate(user):
            return user
        return None
