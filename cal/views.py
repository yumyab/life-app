import calendar as _cal
import datetime
import logging
from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from django.utils.dateparse import parse_datetime, parse_date
from django.views.decorators.http import require_POST
from spaces.models import get_space, visible, OURS, Membership
from planner.models import Task
from .models import Event, GoogleCredential
from . import google as gcal

log = logging.getLogger(__name__)


@login_required
def month(request):
    space = get_space(request.user)
    today = timezone.localdate()
    y = int(request.GET.get("y", today.year)); m = int(request.GET.get("m", today.month))
    weeks = _cal.Calendar(firstweekday=6).monthdatescalendar(y, m)
    evs = visible(Event.objects.filter(space=space, start__year=y, start__month=m), request.user)
    tasks = visible(Task.objects.filter(space=space, done=False, due_date__year=y, due_date__month=m), request.user)
    bydate = {}
    for e in evs:
        bydate.setdefault(timezone.localtime(e.start).date(), []).append(("event", e))
    for t in tasks:
        bydate.setdefault(t.due_date, []).append(("task", t))

    # merge in the connected user's Google Calendar events across the visible grid
    gcal_email, gcal_connected = "", False
    gc = GoogleCredential.objects.filter(user=request.user).first()
    if gc and gc.refresh_token and gcal.configured():
        gcal_connected, gcal_email = True, gc.email
        try:
            span_start = timezone.make_aware(datetime.datetime.combine(weeks[0][0], datetime.time.min))
            span_end = timezone.make_aware(datetime.datetime.combine(weeks[-1][-1], datetime.time.max))
            for ge in gcal.events_between(gc, span_start, span_end):
                w = ge["when"]
                if w is None:
                    continue
                d = w if ge["all_day"] else timezone.localtime(w).date()
                bydate.setdefault(d, []).append(("google", ge))
        except Exception:
            log.exception("google month fetch failed")

    first = datetime.date(y, m, 1)
    prev = (first - datetime.timedelta(days=1))
    nxt = (first + datetime.timedelta(days=32)).replace(day=1)
    cells = [[{"d": d, "items": bydate.get(d, []), "out": d.month != m, "today": d == today} for d in wk] for wk in weeks]
    me = Membership.objects.filter(space=space, user=request.user).first()
    return render(request, "cal/month.html", {
        "weeks": cells, "y": y, "m": m, "month_name": _cal.month_name[m],
        "today": today, "prev": prev, "next": nxt, "feed": me.feed_token if me else "",
        "gcal_connected": gcal_connected, "gcal_email": gcal_email})


@login_required
def event_edit(request, pk=None):
    space = get_space(request.user)
    ev = get_object_or_404(visible(Event.objects.filter(space=space), request.user), pk=pk) if pk else None
    if request.method == "POST":
        title = request.POST.get("title", "").strip() or "Untitled"
        sd = request.POST.get("start", "")
        start = parse_datetime(sd)
        if not start and parse_date(sd):
            start = datetime.datetime.combine(parse_date(sd), datetime.time(9, 0))
        if start and timezone.is_naive(start):
            start = timezone.make_aware(start)
        data = dict(title=title, location=request.POST.get("location", ""), notes=request.POST.get("notes", ""),
                    visibility=request.POST.get("visibility", OURS), all_day=request.POST.get("all_day") == "on")
        if ev:
            for k, v in data.items():
                setattr(ev, k, v)
            if start:
                ev.start = start
            ev.save()
        else:
            Event.objects.create(space=space, created_by=request.user, start=start or timezone.now(), **data)
        return redirect("cal:month")
    return render(request, "cal/event_form.html", {"ev": ev})


@login_required
@require_POST
def event_delete(request, pk):
    space = get_space(request.user)
    get_object_or_404(visible(Event.objects.filter(space=space), request.user), pk=pk).delete()
    return redirect("cal:month")


def ics_feed(request, token):
    m = get_object_or_404(Membership, feed_token=token)
    space, user = m.space, m.user
    evs = visible(Event.objects.filter(space=space), user)
    tasks = visible(Task.objects.filter(space=space, done=False).exclude(due_date=None), user)
    L = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//life//life//EN", "CALSCALE:GREGORIAN",
         "X-WR-CALNAME:life · " + space.name]
    f = lambda d: timezone.localtime(d).strftime("%Y%m%dT%H%M%S")
    for e in evs:
        L += ["BEGIN:VEVENT", f"UID:event-{e.id}@life", f"SUMMARY:{e.title}", f"DTSTART:{f(e.start)}"]
        if e.end:
            L.append(f"DTEND:{f(e.end)}")
        if e.location:
            L.append(f"LOCATION:{e.location}")
        L.append("END:VEVENT")
    for t in tasks:
        L += ["BEGIN:VEVENT", f"UID:task-{t.id}@life", f"SUMMARY:✓ {t.title}",
              f"DTSTART;VALUE=DATE:{t.due_date.strftime('%Y%m%d')}", "END:VEVENT"]
    L.append("END:VCALENDAR")
    return HttpResponse("\r\n".join(L), content_type="text/calendar; charset=utf-8")


# ── Google Calendar (read-only) ──────────────────────────────────────────────

@login_required
def google_card(request):
    """HTMX-loaded dashboard card: connect prompt or upcoming Google events."""
    gc = GoogleCredential.objects.filter(user=request.user).first()
    ctx = {"configured": gcal.configured(), "connected": bool(gc and gc.refresh_token)}
    if ctx["connected"]:
        ctx["email"] = gc.email
        try:
            ctx["events"] = gcal.upcoming_events(gc, 6)
        except Exception:
            log.exception("google calendar fetch failed")
            ctx["error"] = True
    return render(request, "cal/_google_card.html", ctx)


@login_required
def google_connect(request):
    if not gcal.configured():
        return HttpResponse("Google client not configured.", status=503)
    flow = gcal.make_flow()
    auth_url, state = flow.authorization_url(
        access_type="offline", include_granted_scopes="true", prompt="consent")
    request.session["g_oauth_state"] = state
    # google-auth-oauthlib auto-generates a PKCE verifier and sends its
    # code_challenge here; persist it so the callback (a separate request with a
    # fresh Flow) can present it during the token exchange.
    request.session["g_code_verifier"] = flow.code_verifier
    return redirect(auth_url)


@login_required
def google_callback(request):
    if request.GET.get("error"):
        return redirect("/")
    state = request.session.get("g_oauth_state")
    flow = gcal.make_flow(state=state)
    # Restore the PKCE verifier stored at connect time (required by the token
    # exchange — without it Google rejects the code with "Missing code verifier").
    flow.code_verifier = request.session.get("g_code_verifier")
    try:
        flow.fetch_token(authorization_response=request.build_absolute_uri())
    except Exception:
        log.exception("google calendar token exchange failed")
        return redirect("/?gcal=error")
    creds = flow.credentials

    email = ""
    try:
        from googleapiclient.discovery import build
        info = build("oauth2", "v2", credentials=creds, cache_discovery=False).userinfo().get().execute()
        email = info.get("email", "")
    except Exception:
        log.exception("google userinfo failed")

    gc, _ = GoogleCredential.objects.get_or_create(user=request.user)
    gcal.save_credentials(gc, creds, email=email)
    return redirect("/")


@login_required
@require_POST
def google_disconnect(request):
    GoogleCredential.objects.filter(user=request.user).delete()
    return render(request, "cal/_google_card.html", {"configured": gcal.configured(), "connected": False})
