"""Read-only Google Calendar integration.

Reuses the existing Google OAuth client (shared with the 'fodder' app). We only
request calendar.readonly + email, store the refresh token per-user, and pull
upcoming events for a dashboard card. No write access.
"""
import datetime

from django.conf import settings
from django.utils import timezone
from django.utils.dateparse import parse_date, parse_datetime

from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build

SCOPES = [
    "openid",
    "https://www.googleapis.com/auth/userinfo.email",
    "https://www.googleapis.com/auth/calendar.readonly",
]


def configured():
    return bool(settings.GOOGLE_CLIENT_ID and settings.GOOGLE_CLIENT_SECRET)


def _client_config():
    return {
        "web": {
            "client_id": settings.GOOGLE_CLIENT_ID,
            "client_secret": settings.GOOGLE_CLIENT_SECRET,
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
            "redirect_uris": [settings.GOOGLE_REDIRECT_URI],
        }
    }


def make_flow(state=None):
    return Flow.from_client_config(
        _client_config(), scopes=SCOPES,
        redirect_uri=settings.GOOGLE_REDIRECT_URI, state=state,
    )


def credentials_from(gc):
    return Credentials(
        token=gc.token or None,
        refresh_token=gc.refresh_token or None,
        token_uri=gc.token_uri or "https://oauth2.googleapis.com/token",
        client_id=settings.GOOGLE_CLIENT_ID,
        client_secret=settings.GOOGLE_CLIENT_SECRET,
        scopes=(gc.scopes or "").split() or SCOPES,
    )


def save_credentials(gc, creds, email=None):
    gc.token = creds.token or ""
    if creds.refresh_token:               # only present on first consent
        gc.refresh_token = creds.refresh_token
    gc.token_uri = creds.token_uri or gc.token_uri
    gc.scopes = " ".join(creds.scopes or [])
    if creds.expiry:
        exp = creds.expiry
        gc.expiry = exp if timezone.is_aware(exp) else exp.replace(tzinfo=datetime.timezone.utc)
    if email:
        gc.email = email
    gc.save()


def _map_event(ev):
    start = ev.get("start", {})
    all_day = "date" in start and "dateTime" not in start
    raw = start.get("dateTime") or start.get("date")
    when = parse_date(raw) if all_day else parse_datetime(raw)
    return {
        "title": ev.get("summary", "(busy)"),
        "when": when,
        "all_day": all_day,
        "url": ev.get("htmlLink", ""),
        "location": ev.get("location", ""),
    }


def events_between(gc, start, end, max_results=250):
    """Return primary-calendar events whose start falls in [start, end)."""
    creds = credentials_from(gc)
    service = build("calendar", "v3", credentials=creds, cache_discovery=False)
    resp = service.events().list(
        calendarId="primary", timeMin=start.isoformat(), timeMax=end.isoformat(),
        singleEvents=True, orderBy="startTime", maxResults=max_results,
    ).execute()
    if creds.token and creds.token != gc.token:   # google-auth may have refreshed
        save_credentials(gc, creds)
    return [_map_event(ev) for ev in resp.get("items", [])]


def upcoming_events(gc, max_results=6):
    """Return upcoming primary-calendar events as display-ready dicts."""
    creds = credentials_from(gc)
    service = build("calendar", "v3", credentials=creds, cache_discovery=False)
    now = timezone.now().isoformat()
    resp = service.events().list(
        calendarId="primary", timeMin=now, maxResults=max_results,
        singleEvents=True, orderBy="startTime",
    ).execute()

    # google-auth may have silently refreshed the access token — persist it
    if creds.token and creds.token != gc.token:
        save_credentials(gc, creds)

    events = []
    for ev in resp.get("items", []):
        start = ev.get("start", {})
        all_day = "date" in start and "dateTime" not in start
        raw = start.get("dateTime") or start.get("date")
        when = parse_date(raw) if all_day else parse_datetime(raw)
        events.append({
            "title": ev.get("summary", "(busy)"),
            "when": when,
            "all_day": all_day,
            "url": ev.get("htmlLink", ""),
            "location": ev.get("location", ""),
        })
    return events
