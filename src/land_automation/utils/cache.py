from __future__ import annotations
from pathlib import Path
import hashlib, json, time

CACHE_DIR = Path(__file__).resolve().parents[3] / "data" / "cache"
CACHE_DIR.mkdir(parents=True, exist_ok=True)


def _key(namespace: str, key: str) -> Path:
    h = hashlib.sha1(key.encode()).hexdigest()[:16]
    d = CACHE_DIR / namespace
    d.mkdir(parents=True, exist_ok=True)
    return d / f"{h}.json"


def get(namespace: str, key: str, ttl_s: int = 86400):
    p = _key(namespace, key)
    if not p.exists():
        return None
    if time.time() - p.stat().st_mtime > ttl_s:
        return None
    try:
        return json.loads(p.read_text())
    except Exception:
        return None


def set(namespace: str, key: str, value) -> None:
    _key(namespace, key).write_text(json.dumps(value, default=str))
