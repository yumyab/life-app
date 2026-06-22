import datetime
import logging
import random
from django.contrib.auth.decorators import login_required
from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse, HttpResponse
from django.conf import settings
from spaces.models import get_space, visible, OURS, MINE
from notes.models import Note
from planner.models import Task, ListBoard
from django.views.decorators.http import require_POST
from .salad import word_salad
from . import fodder as fodder_bridge

log = logging.getLogger(__name__)


@login_required
def fodder_card(request):
    """HTMX-loaded hub card: recent entries from the user's fodder RSS feeds."""
    ctx = {"configured": fodder_bridge.configured(), "url": settings.FODDER_URL or "#"}
    if ctx["configured"]:
        try:
            ctx["entries"] = fodder_bridge.recent_entries(request.user.email, 8)
        except Exception:
            log.exception("fodder card query failed")
            ctx["error"] = True
    return render(request, "core/_fodder_card.html", ctx)


def _lens(qs, user, space, lens):
    qs = qs.filter(space=space)
    if lens == "ours":
        return qs.filter(visibility=OURS)
    if lens == "mine":
        return qs.filter(created_by=user, visibility=MINE)
    if lens == "hers":
        m = space.memberships.exclude(user=user).first()
        return qs.filter(created_by=m.user, visibility=OURS) if m else qs.none()
    return visible(qs, user)


@login_required
def hub(request):
    space = get_space(request.user)
    if not space:
        return HttpResponse("No space configured.", status=500)
    lens = request.GET.get("lens", "all")
    tasks = _lens(Task.objects, request.user, space, lens).filter(done=False)
    notes = list(_lens(Note.objects, request.user, space, lens)[:6])
    lists = _lens(ListBoard.objects, request.user, space, lens)
    other = space.memberships.exclude(user=request.user).first()
    return render(request, "core/hub.html", {
        "space": space, "lens": lens, "tasks": tasks, "notes": notes,
        "lists": lists, "other": other, "galaxy": _galaxy(notes), "convos": list(request.user.conversations.all()[:3]), "today": datetime.date.today(), "events": list(visible(Event.objects.filter(space=space, start__date__gte=datetime.date.today()), request.user)[:5]), "fodder_url": settings.FODDER_URL or "#"})


@login_required
@require_POST
def capture(request):
    text = (request.POST.get("message") or request.POST.get("text") or "").strip()
    reply = _agent.capture(request.user, text) if text else ""
    return render(request, "core/_capture_result.html", {"reply": reply})


@login_required
@require_POST
def hub_ask(request):
    msg = request.POST.get("message", "").strip()
    convo = Conversation.objects.create(user=request.user)
    if msg:
        reply = _agent.chat(request.user, [], msg)
        ChatMessage.objects.create(user=request.user, conversation=convo, role="user", content=msg)
        ChatMessage.objects.create(user=request.user, conversation=convo, role="assistant", content=reply)
        convo.title = msg[:48].strip()
        convo.save()
    resp = HttpResponse(status=204)
    resp["HX-Redirect"] = f"/chat/{convo.id}/"
    return resp


def _embed_note(note):
    from core import embed
    if not embed.configured():
        return
    vec = embed.embed_one(((note.title or "") + "\n" + (note.content or ""))[:8000])
    if vec is not None:
        note.embedding = vec
        note.save(update_fields=["embedding"])


def _search_notes(qs, q):
    """Return (results, is_semantic). Semantic when an embedding provider is set; else keyword."""
    from django.db.models import Q
    from core import embed
    if embed.configured():
        qv = embed.embed_one(q, input_type="query")
        if qv is not None:
            from pgvector.django import CosineDistance
            res = list(qs.exclude(embedding__isnull=True).order_by(CosineDistance("embedding", qv))[:20])
            if res:
                return res, True
    return list(qs.filter(Q(title__icontains=q) | Q(content__icontains=q))[:30]), False


@login_required
def note_list(request):
    space = get_space(request.user)
    q = (request.GET.get("q") or "").strip()
    base = visible(Note.objects.filter(space=space), request.user)
    if q:
        notes, semantic = _search_notes(base, q)
    else:
        notes, semantic = base, False
    return render(request, "core/notes_list.html", {"notes": notes, "q": q, "semantic": semantic})


@login_required
def note_edit(request, pk=None):
    space = get_space(request.user)
    note = get_object_or_404(visible(Note.objects.filter(space=space), request.user), pk=pk) if pk else None
    if request.method == "POST":
        title = request.POST.get("title", "").strip() or "Untitled"
        content = request.POST.get("content", "")
        vis = request.POST.get("visibility", OURS)
        img = request.FILES.get("image")
        if note:
            note.title, note.content, note.visibility = title, content, vis
            if img:
                note.image = img
            elif request.POST.get("remove_image"):
                note.image.delete(save=False)
                note.image = None
            note.save()
        else:
            note = Note.objects.create(space=space, created_by=request.user, user=request.user,
                                       title=title, content=content, visibility=vis)
            if img:
                note.image = img
                note.save()
        _embed_note(note)
        return redirect("core:note_list")
    return render(request, "core/note_form.html", {"note": note})


@login_required
@require_POST
def quick_note(request):
    """Save a plain note from the composer and return an inline confirmation (stay on page)."""
    space = get_space(request.user)
    content = (request.POST.get("message") or request.POST.get("content") or "").strip()
    if not content:
        return HttpResponse(status=204)
    first = content.splitlines()[0].strip()
    title = (first[:60] or "Untitled").strip()
    vis = request.POST.get("visibility", OURS)
    note = Note.objects.create(space=space, created_by=request.user, user=request.user,
                               title=title, content=content, visibility=vis)
    _embed_note(note)
    return render(request, "core/_note_saved.html", {"note": note})


@login_required
def note_delete(request, pk):
    space = get_space(request.user)
    note = get_object_or_404(visible(Note.objects.filter(space=space), request.user), pk=pk)
    if request.method == "POST":
        note.delete()
        return redirect("core:note_list")
    return render(request, "core/note_confirm.html", {"note": note})


def healthz(request):
    return HttpResponse("ok")


def manifest(request):
    return JsonResponse({
        "name": "life", "short_name": "life", "start_url": "/", "scope": "/",
        "display": "standalone", "background_color": "#ffffff", "theme_color": "#6c8cff",
        "icons": [
            {"src": "/static/pwa/icon-192.png", "sizes": "192x192", "type": "image/png"},
            {"src": "/static/pwa/icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any maskable"},
        ],
    })


def service_worker(request):
    js = (
        "const CACHE='life-v3';"
        "self.addEventListener('install',e=>self.skipWaiting());"
        "self.addEventListener('activate',e=>{e.waitUntil(caches.keys().then(ks=>Promise.all(ks.filter(k=>k!=='life-v3').map(k=>caches.delete(k)))).then(()=>self.clients.claim()));});"
        "self.addEventListener('fetch',e=>{"
        "if(e.request.method!=='GET')return;"
        "e.respondWith(fetch(e.request).then(r=>{const c=r.clone();caches.open(CACHE).then(ca=>ca.put(e.request,c));return r;})"
        ".catch(()=>caches.match(e.request)));});"
        "self.addEventListener('push',function(e){var d={};try{d=e.data.json();}catch(_){d={title:'life',body:e.data?e.data.text():''};}e.waitUntil(self.registration.showNotification(d.title||'life',{body:d.body||'',icon:'/static/pwa/icon-192.png',badge:'/static/pwa/icon-192.png',data:{url:d.url||'/'}}));});"
        "self.addEventListener('notificationclick',function(e){e.notification.close();var u=(e.notification.data&&e.notification.data.url)||'/';e.waitUntil(clients.matchAll({type:'window',includeUncontrolled:true}).then(function(cl){for(var i=0;i<cl.length;i++){if('focus' in cl[i]){cl[i].navigate(u);return cl[i].focus();}}return clients.openWindow(u);}));});"
    )
    return HttpResponse(js, content_type="application/javascript")


@login_required
@require_POST
def note_salad(request):
    """Generate cut-up salad from the posted text + the space's note corpus.
    Pure generation — does NOT touch the note; the client appends it."""
    space = get_space(request.user)
    text = request.POST.get("content", "")
    corpus = " ".join(
        visible(Note.objects.filter(space=space), request.user)
        .values_list("content", flat=True)[:60]
    )
    raw = request.POST.get("seed", "")
    seed = int(raw) if raw.isdigit() else random.randint(1, 10**9)
    return render(request, "core/_muse.html", {"salad": word_salad(text, corpus=corpus, seed=seed), "seed": seed})


from django.conf import settings
from django.http import FileResponse, Http404
from django.urls import reverse
from django.views.decorators.http import require_POST
from .models import Upload
from cal.models import Event
from .salad import word_salad_ai


@login_required
def uploads(request):
    space = get_space(request.user)
    items = visible(Upload.objects.filter(space=space), request.user)
    return render(request, "core/uploads.html", {"items": items})


@login_required
@require_POST
def upload_file(request):
    space = get_space(request.user)
    f = request.FILES.get("file")
    if f:
        Upload.objects.create(space=space, created_by=request.user, file=f, name=f.name,
                              content_type=getattr(f, "content_type", "") or "", size=f.size,
                              visibility=request.POST.get("visibility", "ours"))
    return redirect("core:uploads")


@login_required
def serve_upload(request, pk):
    space = get_space(request.user)
    u = get_object_or_404(visible(Upload.objects.filter(space=space), request.user), pk=pk)
    try:
        return FileResponse(u.file.open("rb"), content_type=u.content_type or "application/octet-stream")
    except FileNotFoundError:
        raise Http404


@login_required
@require_POST
def delete_upload(request, pk):
    space = get_space(request.user)
    u = get_object_or_404(visible(Upload.objects.filter(space=space), request.user), pk=pk)
    u.file.delete(save=False); u.delete()
    return redirect("core:uploads")


@login_required
@require_POST
def note_salad_ai(request):
    space = get_space(request.user)
    text = request.POST.get("content", "")
    corpus = " ".join(visible(Note.objects.filter(space=space), request.user).values_list("content", flat=True)[:60])
    out, err = word_salad_ai(text, corpus,
                             anthropic_key=settings.ANTHROPIC_API_KEY, anthropic_model=settings.ANTHROPIC_MODEL,
                             account_id=settings.CF_ACCOUNT_ID, token=settings.CF_API_TOKEN, cf_model=settings.CF_AI_MODEL)
    return render(request, "core/_muse.html", {"salad": out, "ai": True, "error": err})


import json as _json
from django.http import JsonResponse
from django.utils import timezone as _tz
from collections import OrderedDict
from notes.models import Note as _Note, Folder as _Folder


@login_required
def canvas_data(request):
    space = get_space(request.user)
    notes = visible(_Note.objects.filter(space=space), request.user)
    folders = _Folder.objects.filter(space=space)
    return JsonResponse({
        "notes": [{"id": n.id, "title": n.title or "(untitled)", "x": n.position_x, "y": n.position_y, "folder": n.folder_id, "image_url": (reverse("core:note_image", args=[n.id]) if n.image else None)} for n in notes],
        "folders": [{"id": f.id, "name": f.name, "x": f.position_x, "y": f.position_y} for f in folders],
    })


@login_required
@require_POST
def canvas_note_update(request, pk):
    space = get_space(request.user)
    n = get_object_or_404(visible(_Note.objects.filter(space=space), request.user), pk=pk)
    d = _json.loads(request.body or "{}")
    if "x" in d and "y" in d:
        n.position_x, n.position_y = int(d["x"]), int(d["y"])
    if "folder" in d:
        n.folder_id = d["folder"] or None
    n.save()
    return JsonResponse({"ok": True})


@login_required
@require_POST
def canvas_folder_update(request, pk):
    space = get_space(request.user)
    f = get_object_or_404(_Folder.objects.filter(space=space), pk=pk)
    d = _json.loads(request.body or "{}")
    f.position_x, f.position_y = int(d.get("x", f.position_x)), int(d.get("y", f.position_y))
    f.save()
    return JsonResponse({"ok": True})


@login_required
def ocean(request):
    return render(request, "core/ocean.html")


@login_required
def planet(request):
    return render(request, "core/planet.html")


@login_required
def tree(request):
    space = get_space(request.user)
    notes = list(visible(_Note.objects.filter(space=space), request.user))
    folders = _Folder.objects.filter(space=space)
    cols = [{"folder": f, "notes": [n for n in notes if n.folder_id == f.id]} for f in folders]
    nofolder = [n for n in notes if not n.folder_id]
    return render(request, "core/tree.html", {"cols": cols, "nofolder": nofolder})


@login_required
def timeline(request):
    space = get_space(request.user)
    notes = visible(_Note.objects.filter(space=space), request.user).order_by("-created_at")
    groups = OrderedDict()
    for n in notes:
        d = _tz.localtime(n.created_at).date() if n.created_at else None
        groups.setdefault(d, []).append(n)
    return render(request, "core/timeline.html", {"groups": list(groups.items())})


@login_required
def note_image(request, pk):
    space = get_space(request.user)
    n = get_object_or_404(visible(Note.objects.filter(space=space), request.user), pk=pk)
    if not n.image:
        raise Http404
    try:
        return FileResponse(n.image.open("rb"))
    except FileNotFoundError:
        raise Http404


from .models import ChatMessage, Conversation
from . import agent as _agent


@login_required
def chat(request):
    return render(request, "core/chat_list.html", {"convos": list(request.user.conversations.all())})


@login_required
def chat_new(request):
    c = Conversation.objects.create(user=request.user)
    return redirect("core:chat_thread", pk=c.id)


@login_required
def chat_thread(request, pk):
    convo = get_object_or_404(request.user.conversations, pk=pk)
    return render(request, "core/chat.html", {"convo": convo, "history": list(convo.messages.all())})


@login_required
@require_POST
def chat_send(request, pk):
    convo = get_object_or_404(request.user.conversations, pk=pk)
    msg = request.POST.get("message", "").strip()
    if not msg:
        return HttpResponse("")
    recent = list(convo.messages.all())[-10:]
    history = [{"role": h.role, "content": h.content} for h in recent]
    reply = _agent.chat(request.user, history, msg)
    ChatMessage.objects.create(user=request.user, conversation=convo, role="user", content=msg)
    ChatMessage.objects.create(user=request.user, conversation=convo, role="assistant", content=reply)
    if not convo.title:
        convo.title = msg[:48].strip()
    convo.save()  # bumps updated_at
    return render(request, "core/_chat_bot.html", {"amsg": reply})


@login_required
@require_POST
def chat_delete(request, pk):
    get_object_or_404(request.user.conversations, pk=pk).delete()
    return redirect("core:chat")


@login_required
def guide(request):
    return render(request, "core/guide.html", {})


from . import home as _ha


@login_required
def home_dash(request):
    return render(request, "core/home.html", {
        "configured": _ha.configured(),
        "d": _ha.dashboard() if _ha.configured() else None,
        "ha_url": settings.HA_URL,
    })


@login_required
@require_POST
def home_action(request):
    entity = request.POST.get("entity", "")
    action = request.POST.get("action", "")
    if entity and action and action != "refresh":
        _ha.act(entity, action)
    return render(request, "core/_home_panel.html", {"d": _ha.dashboard()})


@login_required
def home_glance(request):
    cfg = _ha.configured()
    d = _ha.dashboard() if cfg else None
    lights_on = sum(1 for l in d["lights"] if l["on"]) if d else 0
    total_lights = len(d["lights"]) if d else 0
    return render(request, "core/_home_glance.html",
                  {"configured": cfg, "d": d, "lights_on": lights_on, "total_lights": total_lights})


from . import push as _push  # web push (PWA notifications)


def push_key(request):
    return JsonResponse({"key": _push.public_key()})


@login_required
@require_POST
def push_subscribe(request):
    import json
    try:
        data = json.loads(request.body or b"{}")
    except Exception:
        return JsonResponse({"ok": False}, status=400)
    endpoint = data.get("endpoint")
    keys = data.get("keys") or {}
    if not endpoint or not keys.get("p256dh") or not keys.get("auth"):
        return JsonResponse({"ok": False}, status=400)
    from core.models import PushSubscription
    PushSubscription.objects.update_or_create(
        endpoint=endpoint,
        defaults={"user": request.user, "p256dh": keys["p256dh"], "auth": keys["auth"]},
    )
    return JsonResponse({"ok": True})


@login_required
@require_POST
def push_test(request):
    n = _push.notify(request.user, "✦ life",
                     "Reminders are on — I'll nudge you when the bins go out.", "/")
    return JsonResponse({"sent": n})


def _galaxy(notes):
    """Orbit slots for the dashboard mini-galaxy (a few recent notes drifting on rings)."""
    RAD = [30, 42, 22, 36, 46, 26, 40]
    DUR = [17, 23, 13, 19, 27, 11, 29]
    out = []
    for i, n in enumerate(list(notes)[:7]):
        r = RAD[i % len(RAD)]
        rev = (i % 2 == 1)
        out.append({
            "title": n.title or "untitled", "pk": n.pk, "cy": 60 - r, "ring": r,
            "dur": DUR[i % len(DUR)],
            "frm": "360 60 60" if rev else "0 60 60",
            "to": "0 60 60" if rev else "360 60 60",
        })
    return out
