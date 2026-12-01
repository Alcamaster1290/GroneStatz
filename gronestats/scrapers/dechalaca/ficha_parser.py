from __future__ import annotations

import re

from bs4 import BeautifulSoup

from .models import Goal
from .normalize import fold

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


# frase de goles del og:description: «Goles: A 9' (Club); B 87' penal, C 92'+ (Otro club). Arbitró…»
_GOALS_SENTENCE_RE = re.compile(r"^\s*Gol(?:es)?:\s*(?P<body>.+?)\.(?:\s|$)", re.IGNORECASE)
_GOAL_MINUTE_RE = re.compile(r"\d+\+?\d*['’]")   # 9', 92'+, 91+', 45+2' y las comillas curvas que a veces trae el artículo
_GROUP_SEPARATOR_RE = re.compile(r"(?<=\))\s*(?:[;:]|\by\b)\s*")   # los grupos por club se separan con `;`, `:` o « y » tras el paréntesis del club


def _goals_in(item: str) -> int:
    """Goles de un goleador: tantos como minutos cite, el multiplicador `(2)` o, sin nada de eso, uno."""
    minutes = len(_GOAL_MINUTE_RE.findall(item))
    multiplier = re.search(r"\((\d+)\)", item)
    return max(minutes, int(multiplier.group(1)) if multiplier else 0) or 1


def _side(team: str, local: str, visitante: str) -> str | None:
    """`local` o `visitante` según el club entre paréntesis (su nombre puede ser más corto o más largo que el del índice); None si no encaja o encaja con los dos."""
    wanted = fold(team)
    hits = [side for side, name in (("local", fold(local)), ("visitante", fold(visitante))) if wanted and name and (wanted in name or name in wanted)]
    return hits[0] if len(hits) == 1 else None


def parse_article_score(html: str, *, local: str, visitante: str) -> tuple[int, int] | None:
    """Marcador que se desprende de los goles que cuenta el artículo, atribuidos por el club entre paréntesis de cada grupo.

    Es una segunda fuente del marcador, independiente del titular: sirve para detectar un titular equivocado. Devuelve None si el artículo no
    trae la frase de goles o si algún grupo no se puede atribuir a uno de los dos equipos (no se adivina)."""
    soup = BeautifulSoup(html, "lxml")
    sentence = _GOALS_SENTENCE_RE.match(_meta_content(soup, "og:description") or "")
    if not sentence:
        return None
    totals = {"local": 0, "visitante": 0}
    for group in _GROUP_SEPARATOR_RE.split(sentence.group("body")):
        group = group.strip()
        club = re.search(r"\(([^()]*)\)\s*$", group)
        side = _side(club.group(1), local, visitante) if club else None
        if side is None:
            return None
        totals[side] += sum(_goals_in(item) for item in group[: club.start()].split(",") if item.strip())
    return totals["local"], totals["visitante"]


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
