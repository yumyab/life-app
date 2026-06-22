from django.contrib.auth.decorators import login_required
from django.http import HttpResponseForbidden
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from django.views.decorators.http import require_POST
from spaces.models import get_space, visible, OURS
from .models import Task, ListBoard, ListItem


def _open_tasks(request):
    space = get_space(request.user)
    return visible(Task.objects.filter(space=space, done=False), request.user)


@login_required
@require_POST
def task_add(request):
    space = get_space(request.user)
    title = request.POST.get("title", "").strip()
    if title:
        Task.objects.create(space=space, created_by=request.user, title=title,
                            visibility=request.POST.get("visibility", OURS))
    return render(request, "planner/_tasks.html", {"tasks": _open_tasks(request)})


@login_required
@require_POST
def task_toggle(request, pk):
    space = get_space(request.user)
    t = get_object_or_404(visible(Task.objects.filter(space=space), request.user), pk=pk)
    t.done = not t.done
    t.done_at = timezone.now() if t.done else None
    t.save()
    return render(request, "planner/_tasks.html", {"tasks": _open_tasks(request)})


@login_required
def lists(request):
    space = get_space(request.user)
    boards = visible(ListBoard.objects.filter(space=space), request.user)
    return render(request, "planner/lists.html", {"boards": boards})


@login_required
@require_POST
def list_create(request):
    space = get_space(request.user)
    name = request.POST.get("name", "").strip()
    if name:
        ListBoard.objects.create(space=space, created_by=request.user, name=name,
                                 visibility=request.POST.get("visibility", OURS))
    return redirect("planner:lists")


@login_required
def list_detail(request, pk):
    space = get_space(request.user)
    board = get_object_or_404(visible(ListBoard.objects.filter(space=space), request.user), pk=pk)
    return render(request, "planner/list_detail.html", {"board": board})


@login_required
@require_POST
def item_add(request, pk):
    space = get_space(request.user)
    board = get_object_or_404(visible(ListBoard.objects.filter(space=space), request.user), pk=pk)
    text = request.POST.get("text", "").strip()
    if text:
        ListItem.objects.create(board=board, text=text)
    return render(request, "planner/_items.html", {"board": board})


@login_required
@require_POST
def item_toggle(request, pk):
    space = get_space(request.user)
    item = get_object_or_404(ListItem, pk=pk)
    if item.board.space_id != (space.id if space else None):
        return HttpResponseForbidden()
    item.done = not item.done
    item.done_by = request.user if item.done else None
    item.save()
    return render(request, "planner/_items.html", {"board": item.board})


@login_required
def done_tasks(request):
    space = get_space(request.user)
    tasks = visible(Task.objects.filter(space=space, done=True), request.user).order_by("-done_at", "-updated_at")[:100]
    return render(request, "planner/done.html", {"tasks": tasks})


@login_required
@require_POST
def task_restore(request, pk):
    space = get_space(request.user)
    t = get_object_or_404(visible(Task.objects.filter(space=space), request.user), pk=pk)
    t.done = False; t.done_at = None; t.save()
    tasks = visible(Task.objects.filter(space=space, done=True), request.user).order_by("-done_at", "-updated_at")[:100]
    return render(request, "planner/_done.html", {"tasks": tasks})
