"""Embedding provider. Sentence Transformers when installed and loadable; otherwise a deterministic hashing
bag-of-words vectoriser so the app always works offline. Embeddings are cached in the DB by content hash."""
import hashlib
import logging
import math
import re
from app.core.config import settings

log = logging.getLogger("skillsync.embeddings")
_DIM = 384
_model = None
_model_failed = False
_STOP = set("the a an and or of to in for with on at by is are be as from that this we you our your will".split())


def _load_model():
    global _model, _model_failed
    if _model is not None or _model_failed or settings.AI_PROVIDER == "deterministic":
        return _model
    try:
        from sentence_transformers import SentenceTransformer
        _model = SentenceTransformer(settings.EMBEDDING_MODEL)
        log.info("Loaded sentence-transformers model %s", settings.EMBEDDING_MODEL)
    except Exception as e:  # not installed, offline first run, corrupt files...
        _model_failed = True
        log.warning("Sentence Transformers unavailable (%s). Using keyword hashing fallback.", type(e).__name__)
    return _model


def backend_name() -> str:
    return "sentence-transformers" if _load_model() is not None else "keyword-hashing-fallback"


def reset_for_tests(fail: bool = False):
    global _model, _model_failed
    _model, _model_failed = None, fail


def _hash_vec(text: str) -> list[float]:
    v = [0.0] * _DIM
    toks = [t for t in re.findall(r"[a-z0-9+#.]{2,}", (text or "").lower()) if t not in _STOP]
    grams = toks + [f"{a}_{b}" for a, b in zip(toks, toks[1:])]
    for g in grams:
        h = int(hashlib.md5(g.encode()).hexdigest(), 16)
        v[h % _DIM] += 1.0
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / n for x in v]


def embed_texts(texts: list[str]) -> list[list[float]]:
    m = _load_model()
    if m is not None:
        try:
            return [list(map(float, e)) for e in m.encode(texts, normalize_embeddings=True, show_progress_bar=False)]
        except Exception as e:
            log.warning("Embedding failed (%s); using fallback", type(e).__name__)
    return [_hash_vec(t) for t in texts]


def cosine(a: list[float] | None, b: list[float] | None) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a)) or 1.0
    nb = math.sqrt(sum(y * y for y in b)) or 1.0
    return max(0.0, min(1.0, dot / (na * nb)))
