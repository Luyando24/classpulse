import time

from app.config import settings
from app.privacy import scrub_text

_exa = None
_cache = {}
CACHE_SECONDS = 24 * 3600


def _get_client():
    global _exa
    if _exa is None:
        if not settings.EXA_API_KEY:
            raise RuntimeError("EXA_API_KEY is not configured")
        from exa_py import Exa

        _exa = Exa(api_key=settings.EXA_API_KEY)
    return _exa


def clear_cache() -> None:
    _cache.clear()


def find_resources(topic: str, level: str = "high school", n: int = 5):
    topic = scrub_text((topic or "").strip())
    if not topic:
        return []
    query = f"beginner friendly explanation and practice for {topic}, {level}"
    hit = _cache.get(query)
    if hit and time.time() - hit[0] < CACHE_SECONDS:
        return hit[1]

    approved = list(settings.APPROVED_DOMAINS)
    extra = {"include_domains": approved} if approved else {}
    client = _get_client()
    try:
        res = client.search(query, num_results=n, type="auto", contents={"highlights": True}, **extra)
    except TypeError:  # older SDK versions
        res = client.search_and_contents(query, num_results=n, highlights=True, **extra)

    items = []
    for r in res.results:
        highlights = getattr(r, "highlights", None) or []
        snippet = highlights[0] if highlights else ""
        items.append(
            {
                "title": (r.title or "Untitled")[:120],
                "url": r.url,
                "snippet": str(snippet)[:300],
            }
        )
    _cache[query] = (time.time(), items)
    return items
