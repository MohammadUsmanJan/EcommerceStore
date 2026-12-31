from rest_framework.throttling import AnonRateThrottle


class PublicAnonThrottle(AnonRateThrottle):
    """Server-side rendering calls the API directly, from one address and without X-Forwarded-For.
    Public traffic always arrives through a proxy that sets it. Never expose the API port directly."""

    def allow_request(self, request, view):
        if request.method == "GET" and "HTTP_X_FORWARDED_FOR" not in request.META:
            return True
        return super().allow_request(request, view)
