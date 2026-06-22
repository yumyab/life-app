from django.conf import settings
from django.db import models
from django.contrib.auth.models import User

from spaces.models import VISIBILITY, OURS
from pgvector.django import VectorField


class Folder(models.Model):
    name = models.CharField(max_length=255)
    parent = models.ForeignKey("self", on_delete=models.CASCADE, null=True, blank=True, related_name="children")
    user = models.ForeignKey(User, on_delete=models.CASCADE)  # legacy; mirrored by created_by
    space = models.ForeignKey("spaces.Space", null=True, on_delete=models.CASCADE, related_name="folders")
    created_by = models.ForeignKey(User, null=True, on_delete=models.CASCADE, related_name="created_folders")
    visibility = models.CharField(max_length=5, choices=VISIBILITY, default=OURS)
    position_x = models.IntegerField(default=0)
    position_y = models.IntegerField(default=0)

    def __str__(self):
        return self.name


class Tag(models.Model):
    name = models.CharField(max_length=50)
    user = models.ForeignKey(User, on_delete=models.CASCADE)

    def __str__(self):
        return self.name


class Note(models.Model):
    title = models.CharField(max_length=200)
    content = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    user = models.ForeignKey(User, on_delete=models.CASCADE)  # legacy; mirrored by created_by
    space = models.ForeignKey("spaces.Space", null=True, on_delete=models.CASCADE, related_name="notes")
    created_by = models.ForeignKey(User, null=True, on_delete=models.CASCADE, related_name="created_notes")
    visibility = models.CharField(max_length=5, choices=VISIBILITY, default=OURS)
    image = models.ImageField(upload_to="notes/images/", blank=True, null=True)
    position_x = models.IntegerField(default=0)
    position_y = models.IntegerField(default=0)
    folder = models.ForeignKey("Folder", on_delete=models.SET_NULL, null=True, blank=True)
    tags = models.ManyToManyField(Tag, blank=True)
    embedding = VectorField(dimensions=512, null=True, blank=True)

    class Meta:
        ordering = ["-updated_at"]

    def __str__(self):
        return self.title


class Image(models.Model):
    note = models.ForeignKey(Note, on_delete=models.CASCADE, related_name="note_images")
    image = models.ImageField(upload_to="images/")
    caption = models.CharField(max_length=200)

    def __str__(self):
        return self.caption
