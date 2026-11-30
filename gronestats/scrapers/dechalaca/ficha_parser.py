from __future__ import annotations

import re

from bs4 import BeautifulSoup

from .models import Goal

# og:title contiene el marcador, p.ej. "FINAL: Alianza Lima B 3 - Boys B 0"
_TITLE_SCORE_RE = re.compile(r"(\d+)\s*-\s*[A-Za-zÁÉÍÓÚÑáéíóúñ ]*(\d+)")
# item de gol dentro del og:description ya sin "Goles:", p.ej. "Braidy Paz 75'"
_GOAL_ITEM_RE = re.compile(r"(?P<jugador>[A-Za-zÁÉÍÓÚÑáéíóúñ. -]+?)\s+(?P<min>\d+)\s*'")


def _meta_content(soup: BeautifulSoup, prop: str) -> str | None:
    tag = soup.find("meta", property=prop)
    if tag and tag.has_attr("content"):
        return tag["content"]
    return None


def parse_score(html: str) -> tuple[int | None, int | None]:
    soup = BeautifulSoup(html, "lxml")
    title = _meta_content(soup, "og:title") or ""
    m = _TITLE_SCORE_RE.search(title)
    if not m:
        return (None, None)
    return (int(m.group(1)), int(m.group(2)))


def parse_goals(html: str, *, match_id: str) -> list[Goal]:
    """Goles (jugador + minuto) desde el og:description. Equipo = None (atribución en Capa 2)."""
    soup = BeautifulSoup(html, "lxml")
    desc = _meta_content(soup, "og:description") or ""
    desc = re.sub(r"^\s*Goles:\s*", "", desc, flags=re.IGNORECASE)

    goals: list[Goal] = []
    for chunk in desc.split(","):
        m = _GOAL_ITEM_RE.search(chunk)
        if not m:
            continue
        goals.append(
            Goal(
                match_id=match_id,
                equipo=None,
                jugador=m.group("jugador").strip(),
                minuto=int(m.group("min")),
            )
        )
    return goals
