from __future__ import annotations

import re

from bs4 import BeautifulSoup

from .models import Match

# Texto del anchor: "FINAL: Alianza Lima B 3 - Boys B 0". El sitio mezcla guiones: Liga 3 2026 escribe «UDA 0 – Ecosem Pasco 0» (guion largo).
# Un partido definido por penales los trae entre paréntesis pegados al marcador («Mannucci 2(3) - Comercio 2(1)»): el marcador es el de los goles y los penales (`pl`, `pv`) son los de la tanda.
_SCORE_RE = re.compile(
    r"(?P<local>.+?)\s+(?P<gl>\d+)(?:\s*\((?P<pl>\d+)\))?\s*[-–—‐‑−]\s*(?P<visit>.+?)\s+(?P<gv>\d+)(?:\s*\((?P<pv>\d+)\))?\s*$"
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


def _read_match(anchor, *, fase: str, slug: str, href: str, teams: tuple[str, ...] | None) -> Match | None:
    """El partido terminado que cuenta el texto de un enlace, o `None` si no trae marcador (no jugado u otro enlace) o no es de `teams`."""
    text = " ".join(anchor.get_text(" ", strip=True).split())
    text = re.sub(r"^(?:FINAL|FINALIZADO):\s*", "", text, flags=re.IGNORECASE)
    walkover = text.upper().startswith("WALK OVER:")
    if walkover:
        text = text[len("WALK OVER:"):].strip()
    m = _SCORE_RE.match(text)
    if not m:
        return None
    local, visitante = m.group("local").strip(), m.group("visit").strip()
    if not _is_target(local, visitante, teams):
        return None
    # cada lado trae lo que el texto dice: si solo uno trae paréntesis no se inventa el otro (la validación del registro lo avisa)
    penales_local, penales_visitante = (int(n) if n is not None else None for n in (m.group("pl"), m.group("pv")))
    return Match(match_id=slug, fase=fase, url=href, local=local, visitante=visitante, goles_local=int(m.group("gl")), goles_visitante=int(m.group("gv")), walkover=walkover,
                 penales_local=penales_local, penales_visitante=penales_visitante)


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
        match = _read_match(a, fase=fase, slug=slug, href=href, teams=teams)
        if match is not None:
            seen[slug] = match

    return list(seen.values())


def parse_other_folders(html: str, *, fase: str, base_url: str, teams: tuple[str, ...] | None = None) -> list[Match]:
    """Las fichas que el índice de la fase lista pero cuyo enlace cuelga de la carpeta de otra competición.

    El sitio archiva algunas fichas mal (un partido de Liga 2 bajo `liga3-2026-fase-regional/`, uno de la Clausura 2025 de Liga 1 bajo `liga1-2025-apertura/`) aunque el índice
    de la fase correcta las muestra con su marcador. `parse_index` solo lee la carpeta de la fase, porque la página también enlaza partidos de otras competiciones; aquí se devuelven
    todos los que traen marcador y quien conoce los clubes de la competición decide cuáles son de ella (ver `discover_matches`)."""
    soup = BeautifulSoup(html, "lxml")
    root = base_url.rstrip("/").rpartition("/")[0]
    own = base_url.rstrip("/") + "/"
    seen: dict[str, Match] = {}

    for a in soup.find_all("a", href=True):
        href = a["href"]
        if not href.startswith(root + "/") or href.startswith(own):
            continue
        parts = href[len(root) + 1:].strip("/").split("/")   # `<carpeta>/<ficha>`
        if len(parts) != 2:
            continue
        match = _read_match(a, fase=fase, slug=parts[1], href=href, teams=teams)
        if match is not None:
            seen[href] = match

    return list(seen.values())
