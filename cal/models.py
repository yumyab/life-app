from django.conf import settings
from django.db import models
from spaces.models import SharedContent


class GoogleCredential(models.Model):
    """Per-user Google OAuth tokens for read-only Calendar access."""
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                related_name="google_credential")
    email = models.CharField(max_length=255, blank=True, default="")
    token = models.TextField(blank=True, default="")
    refresh_token = models.TextField(blank=True, default="")
    token_uri = models.CharField(max_length=255, default="https://oauth2.googleapis.com/token")
    scopes = models.TextField(blank=True, default="")
    expiry = models.DateTimeField(null=True, blank=True)
    updated = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"google:{self.user_id}:{self.email}"


class Event(SharedContent):
    title = models.CharField(max_length=255)
    start = models.DateTimeField()
    end = models.DateTimeField(null=True, blank=True)
    all_day = models.BooleanField(default=False)
    location = models.CharField(max_length=255, blank=True, default="")
    notes = models.TextField(blank=True, default="")
    notified = models.BooleanField(default=False)

    class Meta:
        ordering = ["start"]

    def __str__(self):
        return self.title
