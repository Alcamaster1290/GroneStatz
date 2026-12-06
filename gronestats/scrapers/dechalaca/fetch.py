from __future__ import annotations

import time
import urllib.robotparser
from pathlib import Path
from typing import Callable
from urllib.parse import urlsplit

import requests

from .config import REQUEST_DELAY_SECONDS, USER_AGENT

MAX_ATTEMPTS = 4
RETRY_STATUSES = {429, 500, 502, 503, 504}


class FetchError(RuntimeError):
    pass


class Blocked(FetchError):
    """El sitio respondió 403: se detiene todo el lote, no se insiste."""


class RobotsDisallowed(FetchError):
    """El `robots.txt` no permite esa ruta para nuestro User-Agent."""


class CacheMiss(FetchError):
    """Modo sin red: la página no estaba en la caché."""


class OfflineSession:
    """Sesión que nunca sale a la red: con ella, `fetch_html` solo sirve lo que ya está en la caché."""

    def get(self, url: str, **kwargs) -> None:  # noqa: ANN003
        raise CacheMiss(url)


def decode(content: bytes, declared: str | None) -> str:
    """UTF-8 estricto; si no lo es, la codificación declarada o cp1252, para no perder las tildes."""
    try:
        return content.decode("utf-8")
    except UnicodeDecodeError:
        fallback = declared if declared and declared.lower() != "utf-8" else "cp1252"
        return content.decode(fallback, errors="replace")


class Robots:
    """`robots.txt` del sitio evaluado para nuestro User-Agent."""

    def __init__(self, base_url: str, *, session: requests.Session | None = None) -> None:
        parts = urlsplit(base_url)
        sess = session or requests.Session()
        resp = sess.get(
            f"{parts.scheme}://{parts.netloc}/robots.txt",
            headers={"User-Agent": USER_AGENT},
            timeout=30,
        )
        self._parser = urllib.robotparser.RobotFileParser()
        self._parser.parse(decode(resp.content, resp.encoding).splitlines())

    def allowed(self, url: str) -> bool:
        return self._parser.can_fetch(USER_AGENT, url)


def fetch_html(
    url: str,
    cache_path: Path,
    *,
    session: requests.Session | None = None,
    force: bool = False,
    robots: Robots | None = None,
    sleep: Callable[[float], None] | None = None,
) -> str:
    """Devuelve el HTML de `url`, usando cache en disco. Idempotente por defecto.

    Reintenta con espera creciente ante 429/5xx, se detiene (`Blocked`) ante 403 y,
    si se pasa `robots`, no pide rutas que el sitio no permite.
    """
    if cache_path.exists() and not force:
        return cache_path.read_text(encoding="utf-8")
    if robots is not None and not robots.allowed(url):
        raise RobotsDisallowed(url)

    pause = sleep or time.sleep
    sess = session or requests.Session()
    for attempt in range(MAX_ATTEMPTS):
        resp = sess.get(url, headers={"User-Agent": USER_AGENT}, timeout=30)
        if resp.status_code == 403:
            raise Blocked(url)
        if resp.status_code in RETRY_STATUSES and attempt < MAX_ATTEMPTS - 1:
            pause(REQUEST_DELAY_SECONDS * 2 ** (attempt + 1))
            continue
        resp.raise_for_status()
        break

    text = decode(resp.content, resp.encoding)
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(text, encoding="utf-8")
    pause(REQUEST_DELAY_SECONDS)
    return text
