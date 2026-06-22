"""Home Assistant bridge — life talks to HA's REST API to read state and act
(lights, WiiM media players, scenes, sensors). Env-gated; graceful when unset."""
import httpx
from django.conf import settings


def _cfg():
    return (getattr(settings, "HA_URL", "") or "").rstrip("/"), getattr(settings, "HA_TOKEN", "")


def configured():
    url, token = _cfg()
    return bool(url and token)


def _client():
    url, token = _cfg()
    return httpx.Client(base_url=url, headers={"Authorization": f"Bearer {token}"}, timeout=8)


def ping():
    if not configured():
        return False, "not_configured"
    try:
        with _client() as c:
            r = c.get("/api/"); r.raise_for_status()
            return True, (r.json() or {}).get("message", "ok")
    except Exception as e:
        return False, str(e)[:160]


def states():
    if not configured():
        return []
    try:
        with _client() as c:
            r = c.get("/api/states"); r.raise_for_status()
            return r.json()
    except Exception:
        return []


def call(domain, service, data=None):
    if not configured():
        return False
    try:
        with _client() as c:
            r = c.post(f"/api/services/{domain}/{service}", json=data or {})
            r.raise_for_status()
            return True
    except Exception:
        return False


def _nice(eid, a):
    return a.get("friendly_name") or eid.split(".", 1)[-1].replace("_", " ").title()


def find_entity(query, domain=None):
    """Resolve a fuzzy name (e.g. "study lamp", "wiim") to (entity_id, nice_name)."""
    q = (query or "").strip().lower()
    if not q:
        return None, None
    best = None
    for s in states():
        eid = s.get("entity_id", "")
        if domain and not eid.startswith(domain + "."):
            continue
        a = s.get("attributes", {}); name = _nice(eid, a)
        if q == name.lower() or q == eid.lower():
            return eid, name
        if q in (name + " " + eid).lower() and best is None:
            best = (eid, name)
    return best or (None, None)


def find_speaker(name, need_sources=False):
    """Find a media_player by fuzzy name. When need_sources, prefer the entity
    that exposes a source_list (the LinkPlay/WiiM entity — supports presets/sources)."""
    q = (name or "").strip().lower()
    best = cap = None
    for s in states():
        eid = s.get("entity_id", "")
        if not eid.startswith("media_player."):
            continue
        a = s.get("attributes", {}); nm = _nice(eid, a)
        if q and q not in (nm + " " + eid).lower():
            continue
        if a.get("source_list") and cap is None:
            cap = (eid, nm)
        if best is None:
            best = (eid, nm)
    if need_sources and cap:
        return cap
    return best or (None, None)


def dashboard():
    out = {"media": [], "lights": [], "scenes": [], "temps": [], "count": 0}
    sts = states(); out["count"] = len(sts)
    media = {}; seen_l = set()
    for s in sts:
        eid = s.get("entity_id", ""); dom = eid.split(".")[0]
        a = s.get("attributes", {}); name = _nice(eid, a); st = s.get("state")
        if dom == "media_player" and st != "unavailable":
            srcs = [x for x in (a.get("source_list") or []) if x.lower() != "follower"]
            title = a.get("media_title") or a.get("media_artist") or ""
            item = {"id": eid, "name": name, "state": st, "title": title,
                    "vol": a.get("volume_level"), "sources": srcs,
                    "source": a.get("source"), "modes": a.get("sound_mode_list") or []}
            cur = media.get(name)
            if cur is None:
                media[name] = item
            elif not cur["sources"] and item["sources"]:
                # incoming is the more capable (LinkPlay) entity → prefer it
                item["title"] = item["title"] or cur["title"]
                if item["state"] in ("idle", "off") and cur["state"] not in ("idle", "off"):
                    item["state"] = cur["state"]
                media[name] = item
            else:
                if not cur["title"] and title:
                    cur["title"] = title
                if cur["state"] in ("idle", "off") and st not in ("idle", "off"):
                    cur["state"] = st
        elif dom == "light":
            if name in seen_l:
                continue
            seen_l.add(name)
            out["lights"].append({"id": eid, "name": name, "on": st == "on"})
        elif dom == "scene":
            out["scenes"].append({"id": eid, "name": name})
        elif dom == "sensor" and a.get("device_class") == "temperature":
            out["temps"].append({"id": eid, "name": name, "value": st, "unit": a.get("unit_of_measurement", "")})
    out["media"] = sorted(media.values(), key=lambda x: x["name"])
    for k in ("lights", "scenes", "temps"):
        out[k].sort(key=lambda x: x["name"])
    return out


def act(entity, action):
    """Map a UI action to an HA service call. action may be prefixed:
    preset:<n>, source:<name>, eq:<mode>."""
    dom = (entity or "").split(".")[0]
    if action == "toggle" and dom == "light":
        return call("light", "toggle", {"entity_id": entity})
    if action.startswith("preset:"):
        try:
            n = int(action.split(":", 1)[1])
        except Exception:
            return False
        return call("linkplay", "play_preset", {"entity_id": entity, "preset_number": n})
    if action.startswith("source:"):
        return call("media_player", "select_source", {"entity_id": entity, "source": action.split(":", 1)[1]})
    if action.startswith("eq:"):
        return call("media_player", "select_sound_mode", {"entity_id": entity, "sound_mode": action.split(":", 1)[1]})
    if dom == "media_player":
        svc = {"playpause": "media_play_pause", "play": "media_play", "pause": "media_pause",
               "vol_up": "volume_up", "vol_down": "volume_down",
               "next": "media_next_track", "prev": "media_previous_track"}.get(action)
        if svc:
            return call("media_player", svc, {"entity_id": entity})
    if action == "scene" and dom == "scene":
        return call("scene", "turn_on", {"entity_id": entity})
    return False  # 'refresh' / unknown → just re-render
