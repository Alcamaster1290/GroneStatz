from __future__ import annotations

import re

from bs4 import BeautifulSoup

from .models import Match

# Texto del anchor: "FINAL: Alianza Lima B 3 - Boys B 0"
_SCORE_RE = re.compile(
    r"(?P<local>.+?)\s+(?P<gl>\d+)\s*-\s*(?P<visit>.+?)\s+(?P<gv>\d+)\s*$"
)


def _is_target(local: str, visitante: str, teams: tuple[str, ...] | None) -> bool:
    if teams is None:
        return True
    texto = f"{local} {visitante}".lower()
    return any(team in texto for team in teams)


def page_links(html: str, base_url: str) -> list[str]:
    """Páginas 2, 3... de un índice (`<base>/pagina-N-50`), en orden. Cada página trae 50 partidos."""
    soup = BeautifulSoup(html, "lxml")
    prefix = re.escape(base_url.rstrip("/") + "/")
    pattern = re.compile(rf"^{prefix}pagina-(\d+)-\d+/?$")
    pages: dict[int, str] = {}
    for a in soup.find_all("a", href=True):
        m = pattern.match(a["href"])
        if m:
            pages[int(m.group(1))] = a["href"]
    return [pages[n] for n in sorted(pages)]


def parse_index(html: str, *, fase: str, base_url: str, teams: tuple[str, ...] | None = None) -> list[Match]:
    """Extrae los partidos FINALIZADOS de una página índice; con `teams`, solo los de esos equipos."""
    soup = BeautifulSoup(html, "lxml")
    prefix = base_url.rstrip("/") + "/"
    seen: dict[str, Match] = {}

    for a in soup.find_all("a", href=True):
        href = a["href"]
        if not href.startswith(prefix):
            continue
        slug = href[len(prefix):].strip("/")
        if not slug or "/" in slug:  # ignora paginación u otras subrutas
            continue

        text = " ".join(a.get_text(" ", strip=True).split())
        text = re.sub(r"^(?:FINAL|FINALIZADO):\s*", "", text, flags=re.IGNORECASE)
        walkover = text.upper().startswith("WALK OVER:")
        if walkover:
            text = text[len("WALK OVER:"):].strip()
        m = _SCORE_RE.match(text)
        if not m:
            continue  # partido sin marcador (no jugado) u otro anchor

        local = m.group("local").strip()
        visitante = m.group("visit").strip()
        if not _is_target(local, visitante, teams):
            continue

        seen[slug] = Match(
            match_id=slug,
            fase=fase,
            url=href,
            local=local,
            visitante=visitante,
            goles_local=int(m.group("gl")),
            goles_visitante=int(m.group("gv")),
            walkover=walkover,
        )

    return list(seen.values())
