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
    """Páginas 2, 3... de un índice (`<carpeta>/pagina-N-50`, o `pagina-N` de a 10), en orden.

    El sitio no es regular: enlaza `liga1-2024-Apertura/...` y el catálogo guarda `...-apertura` (mayúsculas), el Apertura de 2023 pagina sin el sufijo de tamaño y el de 2025
    pagina por la carpeta general (`liga1-2025/pagina-2-50`), donde están el resto de sus fichas. Se siguen los paginadores de la carpeta de la fase o de su carpeta general
    (la de la competición sin fase), nunca los de otra competición."""
    soup = BeautifulSoup(html, "lxml")
    root, _, folder = base_url.rstrip("/").rpartition("/")
    pattern = re.compile(rf"^{re.escape(root)}/(?P<folder>[^/]+)/pagina-(?P<n>\d+)(?:-\d+)?/?$", re.IGNORECASE)
    pages: dict[str, int] = {}
    for a in soup.find_all("a", href=True):
        m = pattern.match(a["href"])
        if m and (folder.lower() == m["folder"].lower() or folder.lower().startswith(m["folder"].lower() + "-")):
            pages[a["href"]] = int(m["n"])
    return sorted(pages, key=lambda href: (pages[href], href))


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
