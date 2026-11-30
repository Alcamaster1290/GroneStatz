from __future__ import annotations

import time
from pathlib import Path

import requests

from .config import REQUEST_DELAY_SECONDS, USER_AGENT


def fetch_html(
    url: str,
    cache_path: Path,
    *,
    session: requests.Session | None = None,
    force: bool = False,
) -> str:
    """Devuelve el HTML de `url`, usando cache en disco. Idempotente por defecto."""
    if cache_path.exists() and not force:
        return cache_path.read_text(encoding="utf-8")

    sess = session or requests.Session()
    resp = sess.get(url, headers={"User-Agent": USER_AGENT}, timeout=30)
    resp.raise_for_status()

    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(resp.text, encoding="utf-8")
    time.sleep(REQUEST_DELAY_SECONDS)
    return resp.text
