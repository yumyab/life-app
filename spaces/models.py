import uuid
from django.conf import settings
from django.db import models
from django.db.models import Q

OURS, MINE = "ours", "mine"
VISIBILITY = [(OURS, "Ours"), (MINE, "Mine")]


class Space(models.Model):
    name = models.CharField(max_length=120)
    created_at = models.DateTimeField(auto_now_add=True)
    members = models.ManyToManyField(settings.AUTH_USER_MODEL, through="Membership", related_name="spaces")

    def __str__(self):
        return self.name


class Membership(models.Model):
    OWNER, MEMBER = "owner", "member"
    ROLES = [(OWNER, "Owner"), (MEMBER, "Member")]
    space = models.ForeignKey(Space, on_delete=models.CASCADE, related_name="memberships")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="memberships")
    role = models.CharField(max_length=10, choices=ROLES, default=MEMBER)
    color = models.CharField(max_length=20, default="#d98ac0")
    emoji = models.CharField(max_length=8, default="\U0001F535")
    feed_token = models.CharField(max_length=40, blank=True, default="")  # ICS calendar feed

    class Meta:
        unique_together = [("space", "user")]

    def save(self, *a, **k):
        if not self.feed_token:
            self.feed_token = uuid.uuid4().hex
        super().save(*a, **k)

    def __str__(self):
        return f"{self.user} in {self.space}"


class SharedContent(models.Model):
    space = models.ForeignKey(Space, on_delete=models.CASCADE, related_name="%(class)ss")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="%(class)s_created")
    visibility = models.CharField(max_length=5, choices=VISIBILITY, default=OURS)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


def get_space(user):
    return user.spaces.first()


def visible(qs, user):
    return qs.filter(Q(visibility=OURS) | Q(created_by=user))
