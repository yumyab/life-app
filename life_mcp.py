#!/usr/bin/env python
"""life household brain — a FastMCP server exposing the shared Household space.
Reads respect Ours/Mine (acts as the LIFE_MCP_USER user, else the first user);
writes are shared (Ours)."""
import os
import datetime
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "life.settings")
import django
django.setup()

from django.contrib.auth import get_user_model
from django.db.models import Q
from django.utils import timezone
from django.utils.dateparse import parse_datetime, parse_date
from spaces.models import Space, visible, OURS
from planner.models import Task, ListBoard, ListItem
from notes.models import Note
from cal.models import Event
from mcp.server.fastmcp import FastMCP

U = get_user_model()
mcp = FastMCP("life")


def _space():
    return Space.objects.first()


def _actor():
    name = os.environ.get("LIFE_MCP_USER")
    if name:
        u = U.objects.filter(username=name).first()
        if u:
            return u
    return U.objects.first()


@mcp.tool()
def today() -> str:
    """Today's open tasks (due today/overdue or unscheduled) and today's events."""
    sp, t = _space(), timezone.localdate()
    tasks = visible(Task.objects.filter(space=sp, done=False).filter(Q(due_date__lte=t) | Q(due_date__isnull=True)), _actor()).order_by("due_date")
    evs = visible(Event.objects.filter(space=sp, start__date=t), _actor()).order_by("start")
    out = ["TASKS:"] + [f"  • {x.title}" + (f" (due {x.due_date})" if x.due_date else "") + (f" → {x.assignee.username}" if x.assignee else "") for x in tasks]
    out += ["EVENTS:"] + [f"  • {timezone.localtime(e.start):%H:%M} {e.title}" + (f" @ {e.location}" if e.location else "") for e in evs]
    return "\n".join(out)


@mcp.tool()
def list_tasks(include_done: bool = False) -> str:
    """List household tasks (open by default)."""
    sp = _space()
    qs = visible(Task.objects.filter(space=sp), _actor())
    if not include_done:
        qs = qs.filter(done=False)
    qs = qs.order_by("done", "due_date")
    return "\n".join(f"[{'x' if x.done else ' '}] {x.title}" + (f" (due {x.due_date})" if x.due_date else "") + f"  ·{x.created_by.username}" for x in qs) or "no tasks"


@mcp.tool()
def add_task(title: str, due_date: str = "", assignee: str = "") -> str:
    """Add a shared task. due_date=YYYY-MM-DD (optional), assignee=username (optional)."""
    dd = None
    if due_date:
        try:
            dd = datetime.date.fromisoformat(due_date)
        except ValueError:
            pass
    asg = U.objects.filter(username__iexact=assignee).first() if assignee else None
    t = Task.objects.create(space=_space(), created_by=_actor(), title=title, visibility=OURS, due_date=dd, assignee=asg)
    return f"added task: {t.title}" + (f" (due {dd})" if dd else "") + (f" for {asg.username}" if asg else "")


@mcp.tool()
def complete_task(query: str) -> str:
    """Mark the first open task whose title contains `query` as done."""
    t = visible(Task.objects.filter(space=_space(), done=False, title__icontains=query), _actor()).first()
    if not t:
        return f"no open task matching '{query}'"
    t.done = True; t.done_at = timezone.now(); t.save()
    return f"completed: {t.title}"


@mcp.tool()
def lists() -> str:
    """All shared lists with their items."""
    out = []
    for b in visible(ListBoard.objects.filter(space=_space()), _actor()):
        out.append(f"# {b.name}")
        out += [f"  [{'x' if it.done else ' '}] {it.text}" for it in b.items.all()]
    return "\n".join(out) or "no lists"


@mcp.tool()
def add_list_item(list_name: str, item: str) -> str:
    """Add an item to a shared list (creating the list if it doesn't exist)."""
    sp = _space()
    b = ListBoard.objects.filter(space=sp, name__iexact=list_name).first()
    if not b:
        b = ListBoard.objects.create(space=sp, created_by=_actor(), name=list_name, visibility=OURS)
    ListItem.objects.create(board=b, text=item)
    return f"added '{item}' to {b.name}"


@mcp.tool()
def search_notes(query: str) -> str:
    """Search note titles and content."""
    qs = visible(Note.objects.filter(space=_space()).filter(Q(title__icontains=query) | Q(content__icontains=query)), _actor())[:15]
    return "\n".join(f"• {n.title or '(untitled)'} — {n.content[:90]}" for n in qs) or f"no notes matching '{query}'"


@mcp.tool()
def add_note(title: str, content: str = "") -> str:
    """Create a shared note."""
    a = _actor()
    n = Note.objects.create(space=_space(), created_by=a, user=a, title=title, content=content, visibility=OURS)
    return f"noted: {n.title}"


@mcp.tool()
def upcoming_events(days: int = 14) -> str:
    """Events in the next N days."""
    now = timezone.now()
    evs = visible(Event.objects.filter(space=_space(), start__gte=now, start__lte=now + datetime.timedelta(days=days)), _actor()).order_by("start")
    return "\n".join(f"• {timezone.localtime(e.start):%a %d %b %H:%M} — {e.title}" for e in evs) or "nothing scheduled"


@mcp.tool()
def add_event(title: str, start: str, location: str = "") -> str:
    """Add a shared event. start=YYYY-MM-DD or YYYY-MM-DDTHH:MM."""
    st = parse_datetime(start)
    if not st and parse_date(start):
        st = datetime.datetime.combine(parse_date(start), datetime.time(9, 0))
    if not st:
        return "could not parse start time"
    if timezone.is_naive(st):
        st = timezone.make_aware(st)
    e = Event.objects.create(space=_space(), created_by=_actor(), title=title, start=st, location=location, visibility=OURS)
    return f"scheduled: {e.title} {timezone.localtime(e.start):%a %d %b %H:%M}"


@mcp.tool()
def recent_activity(days: int = 3) -> str:
    """What's been added lately, and by whom."""
    sp = _space(); since = timezone.now() - datetime.timedelta(days=days); a = _actor(); out = []
    for n in visible(Note.objects.filter(space=sp, created_at__gte=since), a):
        out.append(f"{n.created_by.username} noted '{n.title}'")
    for t in visible(Task.objects.filter(space=sp, created_at__gte=since), a):
        out.append(f"{t.created_by.username} added task '{t.title}'")
    for e in visible(Event.objects.filter(space=sp, created_at__gte=since), a):
        out.append(f"{e.created_by.username} scheduled '{e.title}'")
    for it in ListItem.objects.filter(board__space=sp, created_at__gte=since):
        out.append(f"added '{it.text}' to {it.board.name}")
    return "\n".join(out) or "quiet lately"


if __name__ == "__main__":
    mcp.run()
