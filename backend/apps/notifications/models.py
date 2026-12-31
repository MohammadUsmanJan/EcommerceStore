from django.db import models


class Notification(models.Model):
    user = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.CASCADE)
    channel = models.CharField(max_length=10, choices=[(c, c) for c in ("email", "sms", "whatsapp")])
    to = models.CharField(max_length=200)
    template = models.CharField(max_length=40)
    subject = models.CharField(max_length=200)
    body = models.TextField()
    sensitive = models.BooleanField(default=False)
    status = models.CharField(max_length=10, default="queued",
                              choices=[(c, c) for c in ("queued", "sent", "failed")])
    attempts = models.PositiveSmallIntegerField(default=0)
    error = models.CharField(max_length=300, blank=True)
    dedupe_key = models.CharField(max_length=120, null=True, blank=True, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]
        indexes = [models.Index(fields=["status", "created_at"])]
