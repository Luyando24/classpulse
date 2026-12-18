import json

from app.config import settings

_client = None


def _get_client():
    global _client
    if _client is None:
        if not settings.GROQ_API_KEY:
            raise RuntimeError("GROQ_API_KEY is not configured")
        from groq import Groq

        _client = Groq(api_key=settings.GROQ_API_KEY, timeout=20.0, max_retries=2)
    return _client


def reset_client() -> None:
    global _client
    _client = None


def chat(messages, model=None, temperature=0.3, max_tokens=500, json_mode=False):
    """One complete reply as a string."""
    kwargs = dict(
        model=model or settings.GROQ_MAIN_MODEL,
        messages=messages,
        temperature=temperature,
        max_tokens=max_tokens,
    )
    if json_mode:
        kwargs["response_format"] = {"type": "json_object"}
    response = _get_client().chat.completions.create(**kwargs)
    return response.choices[0].message.content


def chat_json(messages, model=None, max_tokens=200):
    """Router-style call: low temperature, parsed JSON, safe default on failure."""
    try:
        raw = chat(
            messages,
            model=model or settings.GROQ_FAST_MODEL,
            temperature=0.0,
            max_tokens=max_tokens,
            json_mode=True,
        )
        data = json.loads(raw)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def chat_stream(messages, model=None, temperature=0.3, max_tokens=500):
    """Yields text pieces as they are generated."""
    stream = _get_client().chat.completions.create(
        model=model or settings.GROQ_MAIN_MODEL,
        messages=messages,
        temperature=temperature,
        max_tokens=max_tokens,
        stream=True,
    )
    for chunk in stream:
        piece = chunk.choices[0].delta.content
        if piece:
            yield piece
