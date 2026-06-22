from django.urls import path
from . import views

app_name = "cal"
urlpatterns = [
    path("", views.month, name="month"),
    path("event/new/", views.event_edit, name="event_new"),
    path("event/<int:pk>/", views.event_edit, name="event_edit"),
    path("event/<int:pk>/delete/", views.event_delete, name="event_delete"),
    path("feed/<token>.ics", views.ics_feed, name="ics"),
    path("google/card/", views.google_card, name="google_card"),
    path("google/connect/", views.google_connect, name="google_connect"),
    path("google/callback/", views.google_callback, name="google_callback"),
    path("google/disconnect/", views.google_disconnect, name="google_disconnect"),
]
