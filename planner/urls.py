from django.urls import path
from . import views

app_name = "planner"
urlpatterns = [
    path("add/", views.task_add, name="task_add"),
    path("done/", views.done_tasks, name="done"),
    path("<int:pk>/restore/", views.task_restore, name="task_restore"),
    path("<int:pk>/toggle/", views.task_toggle, name="task_toggle"),
    path("lists/", views.lists, name="lists"),
    path("lists/new/", views.list_create, name="list_create"),
    path("lists/<int:pk>/", views.list_detail, name="list_detail"),
    path("lists/<int:pk>/items/add/", views.item_add, name="item_add"),
    path("items/<int:pk>/toggle/", views.item_toggle, name="item_toggle"),
]
