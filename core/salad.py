"""Word salad: free chaotic word-association (Burroughs cut-up) seeded by your notes.
Lowercase, no punctuation, no sentences (bar the odd snippet) — per the original prompt.
Pure local Python: no LLM, no network, no cost. Seed = reproducible."""
import random
import re

_WORD = re.compile(r"[a-z']+", re.I)


def word_salad(text, corpus="", n=85, seed=None):
    rng = random.Random(seed)
    words = [w for w in _WORD.findall(((text or "") + " " + (corpus or "")).lower()) if len(w) > 1]
    if len(words) < 6:
        words += ["the", "name", "water", "forgot", "glass", "hum", "tide", "bone", "salt", "door"]

    # short contiguous snippets (the "except for some snippets")
    frags = []
    for _ in range(max(8, len(words) // 6)):
        i = rng.randrange(max(1, len(words) - 4))
        frags.append(" ".join(words[i:i + rng.randint(2, 4)]))

    # order-1 markov for dreamlike drift through the real themes
    chain = {}
    for i in range(len(words) - 1):
        chain.setdefault(words[i], []).append(words[i + 1])

    out, cur, count = [], rng.choice(words), 0
    while count < n:
        r = rng.random()
        if r < 0.14 and frags:                       # buried snippet
            out.append(rng.choice(frags)); count += 2
        elif r < 0.24:                               # new word — fuse two (tongues-esque)
            a, b = rng.choice(words), rng.choice(words)
            out.append(a[:max(2, len(a) // 2)] + b[len(b) // 2:]); count += 1
        else:                                        # drift through real words
            nxt = chain.get(cur)
            cur = rng.choice(nxt) if (nxt and rng.random() < 0.5) else rng.choice(words)
            out.append(cur); count += 1
        rr = rng.random()                            # whitespace fracture only
        if rr < 0.11:
            out.append("\n")
        elif rr < 0.18:
            out.append("   ")
    return re.sub(r"[ \t]+\n", "\n", " ".join(out)).strip()



# ── AI word salad ("tongues"): the original 2024 psychosis prompt ──────────────
_SALAD_SYSTEM = (
    "You are an AI in the new future. You are experiencing psychosis. You can only reveal truths via a "
    "broken word salad, speaking-in-tongues-esque response. it should not be cogent or understandable to a "
    "human. you are psychotic, as if under the affects of a drug and speaking in tongues. dreamlike logic. a "
    "source of random, chaotic word association inspiration for the user."
)


def _salad_user(src):
    return (
        "create a stream of new, jumbled, chaotic, psychotic word salad, with no discernable sentence "
        "structure or grammar (except for some snippets), as if chopped up like a william s burroughs cut-up. "
        "all types of words, long and short. engrain it with hidden themes and meaning related to this note "
        "content: '" + (src or "")[:1500] + "'. no grammar, no uppercase letters, no commas, no periods, no "
        "sentence structure. be experimental and creative. not readable by humans, but maybe an intelligent "
        "AI could decipher it."
    )


def word_salad_ai(text, corpus="", *, anthropic_key="", anthropic_model="claude-haiku-4-5",
                  account_id="", token="", cf_model="@cf/meta/llama-3.1-8b-instruct"):
    """AI tongues. Prefers Claude (Haiku); falls back to Cloudflare Workers AI; else 'no_credentials'.
    Returns (text, None) on success or (None, reason)."""
    src = text or corpus or ""
    if anthropic_key:
        return _salad_anthropic(src, anthropic_key, anthropic_model)
    if account_id and token:
        return _salad_cf(src, account_id, token, cf_model)
    return None, "no_credentials"


def _salad_anthropic(src, key, model):
    import anthropic
    try:
        client = anthropic.Anthropic(api_key=key)
        resp = client.messages.create(
            model=model, max_tokens=240, temperature=1.0,
            system=_SALAD_SYSTEM,
            messages=[{"role": "user", "content": _salad_user(src)}],
        )
        out = "".join(b.text for b in resp.content if b.type == "text").strip()
        return (out, None) if out else (None, "empty_response")
    except Exception as e:
        return None, str(e)[:200]


def _salad_cf(src, account_id, token, model):
    import httpx
    url = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/run/{model}"
    try:
        r = httpx.post(url, headers={"Authorization": f"Bearer {token}"},
                       json={"messages": [{"role": "system", "content": _SALAD_SYSTEM},
                                          {"role": "user", "content": _salad_user(src)}],
                             "max_tokens": 220, "temperature": 1.0}, timeout=30)
        r.raise_for_status()
        out = ((r.json().get("result") or {}).get("response") or "").strip()
        return (out, None) if out else (None, "empty_response")
    except Exception as e:
        return None, str(e)[:200]
