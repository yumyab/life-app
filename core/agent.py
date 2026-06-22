"""In-app assistant. Anthropic (Haiku) with tool use when ANTHROPIC_API_KEY is set;
otherwise a free read-only Cloudflare Workers AI mode; otherwise a setup message."""
from django.conf import settings
from . import brain

MODEL = getattr(settings, "ANTHROPIC_MODEL", "claude-haiku-4-5")
WEB_TOOLS = [{"type": "web_search_20250305", "name": "web_search"}]  # classic web search (Haiku-compatible)
SYSTEM = (
    "You are the household assistant for a shared 'life' app used by two partners. "
    "Help them manage shared tasks, lists, notes, and a calendar. Use the provided tools to read "
    "state and take actions (add tasks, check off list items, jot notes, schedule events). For clear "
    "requests, take the action directly rather than asking. Be concise, warm, and practical. You can "
    "only see shared ('ours') items plus the current user's own private ('mine') items — never the "
    "other partner's private items. Dates are local time. After acting, confirm briefly what you did. You can also control the home via Home Assistant: turn lights on/off (set_light), see what is on (house), control the WiiM speaker (control_media / set_volume). To play music/Tidal, use play_preset with a number 1-6 (the user saves Tidal/Spotify/radio stations to these presets in the WiiM app); you cannot browse a streaming catalogue directly. set_source switches inputs (Wifi/Bluetooth/Line In). Use the house tool to learn exact device names first if unsure. You can also SEARCH THE WEB (web_search) and read pages (web_fetch) for real-world info the app lacks — local council bin/recycling schedules, opening hours, weather, etc. If you discover a repeating schedule like fortnightly bin days, use add_recurring_event to lay it onto the calendar; title bins with an emoji so they read clearly (e.g. '🔴 general waste', '🟡 recycling'). If you can't pin down an exact schedule, say what you found and ask the user to confirm the day/pattern."
)

CAPTURE_SYSTEM = (
    "You are a rapid capture assistant for a shared household 'life' app. The user just brain-dumped "
    "some text — possibly several things at once. Parse it into discrete items and file EACH into the "
    "best home using the tools:\n"
    "• a to-do or chore → add_task\n"
    "• groceries / shopping / anything that belongs on a running list → add_list_item (e.g. list 'groceries')\n"
    "• an idea, snippet, or info to keep → add_note\n"
    "• anything with a date or time → add_event (or add_recurring_event if it repeats)\n"
    "Be decisive: infer the best destination, never ask questions. Create multiple items when the dump "
    "contains several. Items are shared ('ours') by default. After filing everything, reply with ONE short "
    "line summarising what you captured using ✓ and brief titles, e.g. "
    "'✓ task: call plumber · ✓ groceries: milk, eggs · ✓ note: fence paint idea'. Only that one line."
)


def chat(user, history, message):
    """history: list of {'role','content'} prior text turns. Returns assistant text."""
    if getattr(settings, "ANTHROPIC_API_KEY", ""):
        return _anthropic(user, history, message)
    if getattr(settings, "CF_ACCOUNT_ID", "") and getattr(settings, "CF_API_TOKEN", ""):
        return _cf_readonly(user, message)
    return (
        "The assistant isn't configured yet. Add an `ANTHROPIC_API_KEY` (a Claude API key) to "
        "`~/projects/life/.env` and `docker compose up -d`, and I'll manage your tasks, lists, "
        "notes and calendar by chat. _(A free read-only mode also works with `CF_ACCOUNT_ID` + "
        "`CF_API_TOKEN`.)_"
    )


def capture(user, text):
    """Brain-dump: file the text into the right places, return a one-line summary."""
    if not getattr(settings, "ANTHROPIC_API_KEY", ""):
        return "(capture needs the assistant — add an ANTHROPIC_API_KEY to .env)"
    return _anthropic(user, [], text, system=CAPTURE_SYSTEM, use_web=False)


def _anthropic(user, history, message, system=None, use_web=True):
    import anthropic
    client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)
    system = system or SYSTEM
    messages = list(history) + [
        {"role": "user", "content": f"[You are speaking with {user.username.title()}.]\n\n{message}"}
    ]
    tools = brain.ANTHROPIC_TOOLS + (WEB_TOOLS if use_web else [])
    try:
        resp = None
        for _ in range(10):  # bounded agentic loop (web search adds round-trips)
            resp = client.messages.create(
                model=MODEL,
                max_tokens=1500,
                system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
                tools=tools,
                messages=messages,
            )
            messages.append({"role": "assistant", "content": resp.content})
            sr = resp.stop_reason
            if sr == "tool_use":
                results = []
                for block in resp.content:
                    if block.type == "tool_use":  # our client-side tools
                        out = brain.dispatch(block.name, block.input, user)
                        results.append({"type": "tool_result", "tool_use_id": block.id, "content": out})
                if results:
                    messages.append({"role": "user", "content": results})
                continue
            if sr == "pause_turn":   # server-side tool (web search/fetch) — resume
                continue
            break
        return "".join(b.text for b in resp.content if b.type == "text").strip() or "(done)"
    except anthropic.APIError as e:
        return f"(assistant error: {getattr(e, 'message', str(e))[:200]})"
    except Exception as e:
        return f"(assistant error: {str(e)[:200]})"


def _cf_readonly(user, message):
    import httpx
    sys = (
        "You are a concise household assistant. Answer using ONLY the state below; you cannot make "
        "changes in this mode — if asked to add or change something, say it needs the full assistant.\n\n"
        + brain.snapshot(user)
    )
    model = getattr(settings, "CF_AI_MODEL", "@cf/meta/llama-3.1-8b-instruct")
    url = f"https://api.cloudflare.com/client/v4/accounts/{settings.CF_ACCOUNT_ID}/ai/run/{model}"
    try:
        r = httpx.post(url, headers={"Authorization": f"Bearer {settings.CF_API_TOKEN}"},
                       json={"messages": [{"role": "system", "content": sys}, {"role": "user", "content": message}],
                             "max_tokens": 400}, timeout=30)
        r.raise_for_status()
        out = ((r.json().get("result") or {}).get("response") or "").strip()
        return (out or "(no response)") + "\n\n_(read-only mode — add an Anthropic key for actions)_"
    except Exception as e:
        return f"(assistant error: {str(e)[:200]})"
