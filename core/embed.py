"""Pluggable text embeddings for semantic note search.

Uses Voyage AI (Anthropic's recommended embeddings) when VOYAGE_API_KEY is set.
Returns None when no provider is configured, so callers fall back to keyword search.
(A local ONNX backend can be added later once the box has more RAM.)"""
import httpx
from django.conf import settings

DIM = 512            # voyage-3-lite output dimension (matches the Note.embedding column)
MODEL = "voyage-3-lite"


def configured():
    return bool(getattr(settings, "VOYAGE_API_KEY", ""))


def embed(texts, input_type="document"):
    """Return a list of float vectors (one per text), or None if unavailable."""
    if not configured() or not texts:
        return None
    try:
        r = httpx.post(
            "https://api.voyageai.com/v1/embeddings",
            headers={"Authorization": f"Bearer {settings.VOYAGE_API_KEY}"},
            json={"model": MODEL, "input": texts, "input_type": input_type},
            timeout=30,
        )
        r.raise_for_status()
        return [d["embedding"] for d in r.json().get("data", [])]
    except Exception:
        return None


def embed_one(text, input_type="document"):
    v = embed([text], input_type=input_type)
    return v[0] if v else None
