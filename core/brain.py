"""Household actions shared by the in-app assistant and (conceptually) the MCP.
Every function takes the acting `user`; reads respect Ours/Mine via visible()."""
import datetime
from django.contrib.auth import get_user_model
from django.db.models import Q
from django.utils import timezone
from django.utils.dateparse import parse_date, parse_datetime
from spaces.models import OURS, get_space, visible
from planner.models import Task, ListBoard, ListItem
from notes.models import Note
from cal.models import Event
from core import home

U = get_user_model()


def today(user):
    sp, t = get_space(user), timezone.localdate()
    tasks = visible(Task.objects.filter(space=sp, done=False).filter(Q(due_date__lte=t) | Q(due_date__isnull=True)), user).order_by("due_date")
    evs = visible(Event.objects.filter(space=sp, start__date=t), user).order_by("start")
    out = ["TASKS:"] + [f"  • {x.title}" + (f" (due {x.due_date})" if x.due_date else "") + (f" → {x.assignee.username}" if x.assignee else "") for x in tasks]
    out += ["EVENTS:"] + [f"  • {timezone.localtime(e.start):%H:%M} {e.title}" + (f" @ {e.location}" if e.location else "") for e in evs]
    return "\n".join(out)


def list_tasks(user, include_done=False):
    qs = visible(Task.objects.filter(space=get_space(user)), user)
    if not include_done:
        qs = qs.filter(done=False)
    qs = qs.order_by("done", "due_date")
    return "\n".join(f"[{'x' if x.done else ' '}] {x.title}" + (f" (due {x.due_date})" if x.due_date else "") + f"  ·{x.created_by.username}" for x in qs) or "no tasks"


def add_task(user, title, due_date="", assignee=""):
    dd = None
    if due_date:
        try:
            dd = datetime.date.fromisoformat(due_date)
        except ValueError:
            pass
    asg = U.objects.filter(username__iexact=assignee).first() if assignee else None
    t = Task.objects.create(space=get_space(user), created_by=user, title=title, visibility=OURS, due_date=dd, assignee=asg)
    return f"added task: {t.title}" + (f" (due {dd})" if dd else "")


def complete_task(user, query):
    t = visible(Task.objects.filter(space=get_space(user), done=False, title__icontains=query), user).first()
    if not t:
        return f"no open task matching '{query}'"
    t.done = True; t.done_at = timezone.now(); t.save()
    return f"completed: {t.title}"


def lists(user):
    out = []
    for b in visible(ListBoard.objects.filter(space=get_space(user)), user):
        out.append(f"# {b.name}")
        out += [f"  [{'x' if it.done else ' '}] {it.text}" for it in b.items.all()]
    return "\n".join(out) or "no lists"


def add_list_item(user, list_name, item):
    sp = get_space(user)
    b = ListBoard.objects.filter(space=sp, name__iexact=list_name).first()
    if not b:
        b = ListBoard.objects.create(space=sp, created_by=user, name=list_name, visibility=OURS)
    ListItem.objects.create(board=b, text=item)
    return f"added '{item}' to {b.name}"


def search_notes(user, query):
    base = visible(Note.objects.filter(space=get_space(user)), user)
    try:
        from core import embed
        if embed.configured():
            qv = embed.embed_one(query, input_type="query")
            if qv is not None:
                from pgvector.django import CosineDistance
                qs = list(base.exclude(embedding__isnull=True).order_by(CosineDistance("embedding", qv))[:15])
                if qs:
                    return "\n".join(f"• {n.title or '(untitled)'} — {n.content[:90]}" for n in qs)
    except Exception:
        pass
    qs = base.filter(Q(title__icontains=query) | Q(content__icontains=query))[:15]
    return "\n".join(f"• {n.title or '(untitled)'} — {n.content[:90]}" for n in qs) or f"no notes matching '{query}'"


def add_note(user, title, content=""):
    n = Note.objects.create(space=get_space(user), created_by=user, user=user, title=title, content=content, visibility=OURS)
    return f"noted: {n.title}"


def upcoming_events(user, days=14):
    now = timezone.now()
    evs = visible(Event.objects.filter(space=get_space(user), start__gte=now, start__lte=now + datetime.timedelta(days=days)), user).order_by("start")
    return "\n".join(f"• {timezone.localtime(e.start):%a %d %b %H:%M} — {e.title}" for e in evs) or "nothing scheduled"


def add_event(user, title, start, location=""):
    st = parse_datetime(start)
    if not st and parse_date(start):
        st = datetime.datetime.combine(parse_date(start), datetime.time(9, 0))
    if not st:
        return "could not parse start time (use YYYY-MM-DD or YYYY-MM-DDTHH:MM)"
    if timezone.is_naive(st):
        st = timezone.make_aware(st)
    e = Event.objects.create(space=get_space(user), created_by=user, title=title, start=st, location=location, visibility=OURS)
    return f"scheduled: {e.title} {timezone.localtime(e.start):%a %d %b %H:%M}"


def add_recurring_event(user, title, start, every_days=14, count=8, location=""):
    """Create a repeating series of events (e.g. fortnightly bin days)."""
    every_days = max(1, min(int(every_days), 90))
    count = max(1, min(int(count), 26))
    st = parse_datetime(start)
    if not st and parse_date(start):
        st = datetime.datetime.combine(parse_date(start), datetime.time(7, 0))
    if not st:
        return "could not parse start (use YYYY-MM-DD or YYYY-MM-DDTHH:MM)"
    if timezone.is_naive(st):
        st = timezone.make_aware(st)
    sp = get_space(user)
    for i in range(count):
        Event.objects.create(space=sp, created_by=user, title=title,
                             start=st + datetime.timedelta(days=every_days * i),
                             location=location, visibility=OURS)
    return f"scheduled {count} \u00d7 '{title}' every {every_days} days from {timezone.localtime(st):%a %d %b %H:%M}"


def recent_activity(user, days=3):
    sp, since = get_space(user), timezone.now() - datetime.timedelta(days=days)
    out = []
    for n in visible(Note.objects.filter(space=sp, created_at__gte=since), user):
        out.append(f"{n.created_by.username} noted '{n.title}'")
    for t in visible(Task.objects.filter(space=sp, created_at__gte=since), user):
        out.append(f"{t.created_by.username} added task '{t.title}'")
    for e in visible(Event.objects.filter(space=sp, created_at__gte=since), user):
        out.append(f"{e.created_by.username} scheduled '{e.title}'")
    for it in ListItem.objects.filter(board__space=sp, created_at__gte=since):
        out.append(f"added '{it.text}' to {it.board.name}")
    return "\n".join(out) or "quiet lately"


def house(user):
    if not home.configured():
        return "home assistant is not connected yet."
    d = home.dashboard()
    lights = ", ".join(f"{l['name']} ({'on' if l['on'] else 'off'})" for l in d["lights"]) or "no lights"
    media = ", ".join((f"{m['name']}: {m['state']}" + (f" — {m['title']}" if m['title'] else "")) for m in d["media"]) or "no speakers"
    return f"Lights: {lights}\nSpeakers: {media}"


def set_light(user, name, on=True):
    if not home.configured():
        return "home assistant is not connected yet."
    eid, label = home.find_entity(name, "light")
    if not eid:
        return f"no light matching '{name}'"
    ok = home.call("light", "turn_on" if on else "turn_off", {"entity_id": eid})
    return f"{label} turned {'on' if on else 'off'}" if ok else f"could not switch {label}"


def control_media(user, name, action):
    if not home.configured():
        return "home assistant is not connected yet."
    eid, label = home.find_entity(name, "media_player")
    if not eid:
        return f"no speaker matching '{name}'"
    svc = {"play": "media_play", "pause": "media_pause", "playpause": "media_play_pause",
           "stop": "media_stop", "next": "media_next_track", "prev": "media_previous_track",
           "vol_up": "volume_up", "vol_down": "volume_down"}.get(action)
    if not svc:
        return f"unknown media action '{action}'"
    ok = home.call("media_player", svc, {"entity_id": eid})
    return f"{label}: {action}" if ok else f"could not {action} {label}"


def set_volume(user, name, level):
    if not home.configured():
        return "home assistant is not connected yet."
    eid, label = home.find_entity(name, "media_player")
    if not eid:
        return f"no speaker matching '{name}'"
    try:
        lv = float(level)
    except Exception:
        return "level must be a number 0-100"
    if lv > 1:
        lv = lv / 100.0
    lv = max(0.0, min(1.0, lv))
    ok = home.call("media_player", "volume_set", {"entity_id": eid, "volume_level": lv})
    return f"{label} volume {int(lv*100)}%" if ok else f"could not set volume on {label}"


def play_preset(user, number, name="wiim"):
    if not home.configured():
        return "home assistant is not connected yet."
    eid, label = home.find_speaker(name, need_sources=True)
    if not eid:
        return f"no speaker matching '{name}'"
    try:
        n = int(number)
    except Exception:
        return "preset number must be 1-6"
    ok = home.call("linkplay", "play_preset", {"entity_id": eid, "preset_number": n})
    return f"playing preset {n} on {label}" if ok else f"could not play preset {n} (is it set in the WiiM app?)"


def set_source(user, source, name="wiim"):
    if not home.configured():
        return "home assistant is not connected yet."
    eid, label = home.find_speaker(name, need_sources=True)
    if not eid:
        return f"no speaker matching '{name}'"
    ok = home.call("media_player", "select_source", {"entity_id": eid, "source": source})
    return f"{label} source set to {source}" if ok else f"could not set source on {label}"


def snapshot(user):
    return "TODAY:\n" + today(user) + "\n\nLISTS:\n" + lists(user) + "\n\nUPCOMING:\n" + upcoming_events(user)


_FUNCS = {f.__name__: f for f in [today, list_tasks, add_task, complete_task, lists,
                                  add_list_item, search_notes, add_note, upcoming_events,
                                  add_event, add_recurring_event, recent_activity,
                                  house, set_light, control_media, set_volume,
                                  play_preset, set_source]}


def dispatch(name, args, user):
    fn = _FUNCS.get(name)
    if not fn:
        return f"unknown tool: {name}"
    try:
        return str(fn(user, **(args or {})))
    except Exception as e:
        return f"error in {name}: {str(e)[:150]}"


# Stable, deterministic tool list (good for prompt caching).
ANTHROPIC_TOOLS = [
    {"name": "today", "description": "Today's open/overdue tasks and today's events.", "input_schema": {"type": "object", "properties": {}}},
    {"name": "list_tasks", "description": "List household tasks (open by default).", "input_schema": {"type": "object", "properties": {"include_done": {"type": "boolean"}}}},
    {"name": "add_task", "description": "Add a shared task.", "input_schema": {"type": "object", "properties": {"title": {"type": "string"}, "due_date": {"type": "string", "description": "YYYY-MM-DD (optional)"}, "assignee": {"type": "string", "description": "username (optional)"}}, "required": ["title"]}},
    {"name": "complete_task", "description": "Mark the first open task matching a title query as done.", "input_schema": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}},
    {"name": "lists", "description": "All shared lists with their items.", "input_schema": {"type": "object", "properties": {}}},
    {"name": "add_list_item", "description": "Add an item to a shared list (creates the list if needed).", "input_schema": {"type": "object", "properties": {"list_name": {"type": "string"}, "item": {"type": "string"}}, "required": ["list_name", "item"]}},
    {"name": "search_notes", "description": "Search notes by title/content.", "input_schema": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}},
    {"name": "add_note", "description": "Create a shared note.", "input_schema": {"type": "object", "properties": {"title": {"type": "string"}, "content": {"type": "string"}}, "required": ["title"]}},
    {"name": "upcoming_events", "description": "Events in the next N days (default 14).", "input_schema": {"type": "object", "properties": {"days": {"type": "integer"}}}},
    {"name": "add_event", "description": "Add a shared event. start as YYYY-MM-DD or YYYY-MM-DDTHH:MM.", "input_schema": {"type": "object", "properties": {"title": {"type": "string"}, "start": {"type": "string"}, "location": {"type": "string"}}, "required": ["title", "start"]}},
    {"name": "house", "description": "Current state of the home: which lights are on/off and what is playing on the speakers. Call this first to learn device names before controlling.", "input_schema": {"type": "object", "properties": {}}},
    {"name": "set_light", "description": "Turn a light on or off by name (e.g. study lamp, backyard, living room couch).", "input_schema": {"type": "object", "properties": {"name": {"type": "string"}, "on": {"type": "boolean"}}, "required": ["name", "on"]}},
    {"name": "control_media", "description": "Control a speaker/player by name (e.g. WiiM). action one of: play, pause, playpause, stop, next, prev, vol_up, vol_down.", "input_schema": {"type": "object", "properties": {"name": {"type": "string"}, "action": {"type": "string"}}, "required": ["name", "action"]}},
    {"name": "set_volume", "description": "Set a speaker volume level 0-100 by name.", "input_schema": {"type": "object", "properties": {"name": {"type": "string"}, "level": {"type": "number"}}, "required": ["name", "level"]}},
    {"name": "play_preset", "description": "Play a saved WiiM preset (1-6). Presets are configured in the WiiM Home app and are usually Tidal/Spotify playlists or radio stations. Use this when asked to play music / Tidal / a playlist. You cannot browse Tidal directly.", "input_schema": {"type": "object", "properties": {"number": {"type": "integer"}, "name": {"type": "string", "description": "speaker name, default WiiM"}}, "required": ["number"]}},
    {"name": "set_source", "description": "Switch a speaker input source (e.g. Wifi, Bluetooth, Line In).", "input_schema": {"type": "object", "properties": {"source": {"type": "string"}, "name": {"type": "string"}}, "required": ["source"]}},
    {"name": "recent_activity", "description": "What's been added lately and by whom.", "input_schema": {"type": "object", "properties": {"days": {"type": "integer"}}}},
    {"name": "add_recurring_event", "description": "Create a repeating event series (e.g. fortnightly bin days). every_days default 14, count default 8.", "input_schema": {"type": "object", "properties": {"title": {"type": "string"}, "start": {"type": "string", "description": "YYYY-MM-DD or YYYY-MM-DDTHH:MM (first occurrence)"}, "every_days": {"type": "integer"}, "count": {"type": "integer"}, "location": {"type": "string"}}, "required": ["title", "start"]}},
]
