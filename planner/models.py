from django.conf import settings
from django.db import models
from spaces.models import SharedContent


class Task(SharedContent):
    title = models.CharField(max_length=255)
    notes = models.TextField(blank=True, default="")
    due_date = models.DateField(null=True, blank=True)
    assignee = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True,
                                 on_delete=models.SET_NULL, related_name="assigned_tasks")
    done = models.BooleanField(default=False)
    done_at = models.DateTimeField(null=True, blank=True)
    priority = models.PositiveSmallIntegerField(default=0)  # 0 normal, 1 high

    class Meta:
        ordering = ["done", "due_date", "-created_at"]

    def __str__(self):
        return self.title


class ListBoard(SharedContent):
    name = models.CharField(max_length=120)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class ListItem(models.Model):
    board = models.ForeignKey(ListBoard, on_delete=models.CASCADE, related_name="items")
    text = models.CharField(max_length=255)
    done = models.BooleanField(default=False)
    done_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["done", "created_at"]

    def __str__(self):
        return self.text
