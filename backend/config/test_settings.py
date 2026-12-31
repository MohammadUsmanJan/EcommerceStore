import os

os.environ.setdefault("DJANGO_DEBUG", "1")

from .settings import *  # noqa: E402,F403
from .settings import REST_FRAMEWORK

CELERY_TASK_ALWAYS_EAGER = True
PAYMENT_PROVIDER = "mock"
ALLOW_MOCK_PAYMENTS = True
SHIPPING_PROVIDER = "manual"
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
MEDIA_ROOT = "/tmp/store-test-media"
REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"] = {k: "100000/min" for k in REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"]}
CACHES = {"default": {"BACKEND": "django_redis.cache.RedisCache",
                      "LOCATION": os.environ.get("REDIS_URL", "redis://localhost:6379/0").rsplit("/", 1)[0] + "/9"}}
