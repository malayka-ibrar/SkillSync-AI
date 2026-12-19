"""Modular text-generation provider. Everything degrades to the deterministic template path."""
import logging
import httpx
from app.core.config import settings

log = logging.getLogger("skillsync.ai")


class ProviderUnavailable(Exception):
    pass


def active_provider() -> str:
    p = settings.AI_PROVIDER.lower()
    if p == "gemini" and settings.GEMINI_API_KEY and settings.GEMINI_MODEL:
        return "gemini"
    if p == "ollama":
        return "ollama"
    return "template"  # deterministic / local (local = embeddings only)


def generate_text(prompt: str, system: str = "") -> tuple[str, str]:
    """Returns (text, provider). Raises ProviderUnavailable so callers can use their template fallback."""
    prov = active_provider()
    try:
        if prov == "ollama":
            r = httpx.post(f"{settings.OLLAMA_BASE_URL}/api/generate", timeout=90,
                           json={"model": settings.OLLAMA_MODEL, "prompt": prompt, "system": system, "stream": False})
            r.raise_for_status()
            return r.json()["response"].strip(), "ollama"
        if prov == "gemini":
            r = httpx.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/{settings.GEMINI_MODEL}:generateContent",
                headers={"x-goog-api-key": settings.GEMINI_API_KEY}, timeout=60,
                json={"systemInstruction": {"parts": [{"text": system}]},
                      "contents": [{"role": "user", "parts": [{"text": prompt}]}]})
            r.raise_for_status()
            return r.json()["candidates"][0]["content"]["parts"][0]["text"].strip(), "gemini"
    except Exception as e:
        log.warning("LLM provider %s failed: %s", prov, type(e).__name__)
        raise ProviderUnavailable(str(type(e).__name__)) from e
    raise ProviderUnavailable("no LLM provider configured")
