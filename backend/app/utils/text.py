import hashlib
import re
from bs4 import BeautifulSoup

_INJECTION = re.compile(
    r"(ignore (all |any )?(previous|prior|above) (instructions|prompts)|disregard (the )?(above|previous)|"
    r"you are now|system prompt|act as an? (ai|assistant)|reveal your (instructions|prompt)|"
    r"forget (everything|all) (above|previous))", re.I)
_CTRL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def html_to_text(html: str, max_len: int = 20000) -> str:
    """Strips tags/scripts and control chars from untrusted content. Never executed, never rendered as HTML."""
    soup = BeautifulSoup(html or "", "html.parser")
    for t in soup(["script", "style", "iframe", "object", "embed"]):
        t.decompose()
    for br in soup.find_all(["br", "p", "li", "div", "h1", "h2", "h3"]):
        br.append("\n")
    text = _CTRL.sub("", soup.get_text(" "))
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n\n", text).strip()
    return text[:max_len]


def has_injection(text: str) -> bool:
    return bool(_INJECTION.search(text or ""))


def neutralize_injection(text: str) -> str:
    return _INJECTION.sub("[removed]", text or "")


def sha(*parts: str) -> str:
    return hashlib.sha256("||".join(p or "" for p in parts).encode()).hexdigest()


def norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()
