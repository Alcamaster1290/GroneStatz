"""Recorre la web con datos reales y comprueba la navegación entre pantallas.

Sigue los enlaces internos desde las pantallas principales (hasta unas pocas páginas de cada tipo) y comprueba tres cosas:

1. Ningún enlace interno está roto (todos responden 200).
2. Toda pantalla lleva en el encabezado a las secciones principales (liga, partidos, jugadores, comparador y estado de los datos), marca la
   que le corresponde (`aria-current`) y conserva la temporada que se está mirando.
3. Cada tipo de pantalla enlaza, en su contenido, a las que le corresponden (por ejemplo, un partido lleva a sus dos equipos, a la tabla del
   torneo, a sus jugadores y a los demás partidos de ambos).

Requiere la API (127.0.0.1:8000) y la web (127.0.0.1:3000) en marcha:
    py -3.11 scripts/check_links.py
"""

from __future__ import annotations

import html
import re
import sys
from collections import defaultdict, deque

import httpx

WEB = "http://127.0.0.1:3000"
API = "http://127.0.0.1:8000"
PER_TYPE = 5  # páginas que se visitan de cada tipo
MAX_PAGES = 200

# Secciones que el encabezado tiene que ofrecer en toda pantalla.
SECTIONS = {"liga", "partidos", "jugadores", "comparador-clubes", "simulador", "estado"}

# Tipo de pantalla -> tipos a los que tiene que enlazar su contenido (sin contar el encabezado).
EXPECTED = {
    "liga": {"equipo", "jugadores", "comparador-clubes", "partidos", "simulador"},
    "equipo": {"liga", "jugador", "partido", "comparador-clubes", "partidos", "jugadores", "simulador"},
    "jugador": {"equipo", "jugadores", "comparador-jugadores", "liga", "partidos"},
    "jugadores": {"jugador", "equipo", "comparador-jugadores", "liga", "partidos", "lista"},
    "lista": {"jugador", "equipo", "jugadores", "comparador-jugadores"},
    "comparador-clubes": {"equipo", "liga", "comparador-jugadores", "partidos", "jugadores"},
    "comparador-jugadores": {"jugador", "equipo", "jugadores", "comparador-clubes", "liga"},
    "partido": {"equipo", "liga", "jugador", "partidos", "comparador-clubes", "partido", "simulador"},
    "simulador": {"liga", "equipo", "partidos"},
    "partidos": {"partido", "equipo", "liga", "jugadores", "comparador-clubes"},
    "estado": {"liga", "partidos", "jugadores"},
    # Liga 2 y Liga 3 (tipos `c-*`): solo se exigen si la API tiene el bundle de competiciones
    "c-temporada": {"c-partidos", "c-club", "c-partido"},
    "c-partidos": {"c-partido", "c-club", "c-temporada"},
    "c-partido": {"c-club", "c-temporada", "c-partidos"},
    "c-club": {"c-partido", "c-temporada", "c-partidos", "c-jugador"},
    "c-clubes": {"c-club", "c-jugador"},
    "c-jugadores": {"c-jugador", "c-club"},
    "c-jugador": {"c-club", "c-jugadores", "c-partido"},
}

# Secciones del encabezado en el contexto de Liga 2 y Liga 3 (menú reducido, D7).
COMP_SECTIONS = {"c-temporada", "c-partidos", "c-clubes", "c-jugadores", "estado"}
# Las fuentes de datos no se nombran en la web pública. Cualquier página: ni SofaScore ni Transfermarkt en NINGÚN lugar del HTML (ni siquiera en un enlace). Las de Liga 2 y 3: tampoco DeChalaca,
# en el texto que ve la persona. Transfermarkt solo se usa como referencia privada y nada suyo se publica ni se nombra.
SOURCE_ANY_PAGE = re.compile(r"sofascore|transfermarkt", re.I)
SOURCE_COMPETITIONS = re.compile(r"dechalaca|sofascore|transfermarkt", re.I)

KINDS = (
    (r"^/liga-[23]/\d+/partidos/[^/?]+", "c-partido"),  # la ficha va primero: la lista comparte su prefijo
    (r"^/liga-[23]/\d+/partidos", "c-partidos"),
    (r"^/liga-[23]/\d+/clubes/[^/?]+", "c-club"),
    (r"^/liga-[23]/\d+/clubes", "c-clubes"),
    (r"^/liga-[23]/\d+/jugadores/[^/?]+/[^/?]+", "c-jugador"),  # la ficha va primero: la lista comparte su prefijo
    (r"^/liga-[23]/\d+/jugadores", "c-jugadores"),
    (r"^/liga-[23]/\d+", "c-temporada"),
    (r"^/liga/\d+/[^/?]+", "liga"),
    (r"^/equipos/[^/?]+", "equipo"),
    (r"^/jugadores/lista", "lista"),
    (r"^/jugadores/[^/?]+", "jugador"),
    (r"^/jugadores(\?|$)", "jugadores"),
    (r"^/comparador/clubes", "comparador-clubes"),
    (r"^/comparador/jugadores", "comparador-jugadores"),
    (r"^/comparador/?$", "comparador-clubes"),
    (r"^/partidos/\d+", "partido"),
    (r"^/partidos(\?|$)", "partidos"),
    (r"^/simulador", "simulador"),
    (r"^/estado", "estado"),
    (r"^/$", "inicio"),
)


def kind_of(path: str) -> str:
    for pattern, kind in KINDS:
        if re.search(pattern, path):
            return kind
    return "otro"


def links(body: str) -> set[str]:
    found = set()
    for match in re.finditer(r'href="(/[^"#]*)"', body):
        target = html.unescape(match.group(1))
        if target.startswith("/_next") or target.startswith("/assets") or "." in target.split("?")[0].rsplit("/", 1)[-1]:
            continue
        found.add(target)
    return found


def visible_text(page: str) -> str:
    """El texto que ve la persona: sin scripts, estilos ni etiquetas (los atributos como href tampoco cuentan)."""
    page = re.sub(r"<(script|style)\b.*?</\1>", " ", page, flags=re.S)
    return html.unescape(re.sub(r"<[^>]+>", " ", page))


def season_of(path: str) -> str | None:
    found = re.match(r"^/liga/(\d+)/", path) or re.match(r"^/liga-[23]/(\d+)", path) or re.search(r"[?&]season=(\d+)", path)
    return found.group(1) if found else None


def main_of(page: str) -> str:
    found = re.search(r"<main\b.*?</main>", page, re.S)
    return found.group(0) if found else page


def header_of(page: str) -> str:
    found = re.search(r"<header\b.*?</header>", page, re.S)
    return found.group(0) if found else ""


def main() -> int:
    api = httpx.Client(base_url=API, timeout=30)
    web = httpx.Client(base_url=WEB, timeout=60, follow_redirects=True)
    season = api.get("/v1/release").json()["seasons"][0]
    top = api.get(f"/v1/seasons/{season}/player-leaders", params={"limit": 3}).json()["categories"][0]["rows"]
    seeds = [
        "/", f"/liga/{season}/Clausura", f"/liga/{season}/Acumulada", "/jugadores", f"/jugadores/lista?ids={top[0]['player_id']},{top[1]['player_id']}&season={season}",
        "/comparador/clubes", "/comparador/jugadores", "/partidos", "/simulador", "/estado",
    ]
    competitions = api.get("/v1/competiciones")
    has_competitions = competitions.status_code == 200
    if has_competitions:  # semillas de Liga 2 y Liga 3: la última temporada de cada una
        latest = [(item["liga"], item["temporadas"][0]["season"]) for item in competitions.json()["ligas"] if item["temporadas"]]
        seeds += [f"/{liga}/{year}" for liga, year in latest]
        seeds += [f"/{liga}/{year}/{tab}" for liga, year in latest for tab in ("clubes", "jugadores")]   # las pestañas Clubes y Jugadores: se enlazan desde el encabezado, que el rastreo no sigue
    queue = deque(seeds)
    names_dechalaca: list[str] = []
    names_source: list[str] = []
    seen: set[str] = set()
    visited: dict[str, int] = defaultdict(int)
    reached: dict[str, set[str]] = defaultdict(set)
    no_header: list[str] = []
    no_active: list[str] = []
    lost_season: list[str] = []
    no_match_season: list[str] = []
    broken: list[tuple[str, str, int]] = []
    pages = 0
    while queue and pages < MAX_PAGES:
        path = queue.popleft()
        if path in seen:
            continue
        kind = kind_of(path)
        if visited[kind] >= PER_TYPE:
            continue
        seen.add(path)
        visited[kind] += 1
        response = web.get(path)
        pages += 1
        if response.status_code != 200:
            broken.append(("semilla o enlace", path, response.status_code))
            continue
        if SOURCE_ANY_PAGE.search(response.text):  # la fuente de datos se nombra en el repositorio, no en la página pública
            names_source.append(path)
        if kind.startswith("c-") and SOURCE_COMPETITIONS.search(visible_text(response.text)):  # la web de competiciones no nombra ninguna fuente
            names_dechalaca.append(path)
        head = {kind_of(target) for target in links(header_of(response.text))}
        needed = COMP_SECTIONS if kind.startswith("c-") else SECTIONS
        if needed - head:
            no_header.append(f"{path} (falta {', '.join(sorted(needed - head))})")
        if kind not in ("inicio", "otro") and "aria-current" not in header_of(response.text):
            no_active.append(path)
        shown = season_of(path)
        if shown and kind.startswith("c-"):  # el menú reducido conserva la temporada que se mira
            if not any(re.match(rf"^/liga-[23]/{shown}(/|$)", target) and kind_of(target) != "c-partido" for target in links(header_of(response.text))):
                lost_season.append(path)
        elif shown and shown != str(season) and not any(f"season={shown}" in target or f"/liga/{shown}/" in target for target in links(header_of(response.text))):
            lost_season.append(path)  # miras una temporada anterior y el menú te devuelve a la última
        for target in sorted(links(f"{header_of(response.text)}{main_of(response.text)}")):
            if re.fullmatch(r"/partidos/\d+", target):
                no_match_season.append(f"{path} -> {target}")  # sin ?season= el menú de la pantalla del partido vuelve a la última temporada
        for target in sorted(links(main_of(response.text))):
            reached[kind].add(kind_of(target))
            if target not in seen:
                queue.append(target)
    # lo que no se visitó por el límite por tipo también debe responder: se comprueba una muestra de cada tipo
    sample: dict[str, str] = {}
    for path in list(queue):
        sample.setdefault(kind_of(path), path)
    for path in sample.values():
        status = web.get(path).status_code
        if status != 200:
            broken.append(("muestra", path, status))

    print(f"{pages} páginas visitadas: " + ", ".join(f"{kind} {count}" for kind, count in sorted(visited.items())))
    failures = 0
    for kind, needed in EXPECTED.items():
        if kind.startswith("c-") and not has_competitions:
            continue
        if kind not in visited:
            print(f"FALLA  no se llegó a ninguna pantalla de tipo «{kind}»")
            failures += 1
            continue
        missing = sorted(needed - reached[kind])
        if missing:
            failures += 1
            print(f"FALLA  {kind:22s} no enlaza a: {', '.join(missing)}")
        else:
            print(f"OK     {kind:22s} enlaza a: {', '.join(sorted(needed))}")
    for item in no_header:
        failures += 1
        print(f"FALLA  encabezado sin todas las secciones: {item}")
    for path in no_active:
        failures += 1
        print(f"FALLA  el encabezado no marca la sección activa: {path}")
    for path in lost_season:
        failures += 1
        print(f"FALLA  el encabezado pierde la temporada que se mira: {path}")
    for item in sorted(set(no_match_season))[:20]:
        failures += 1
        print(f"FALLA  enlace a un partido sin temporada: {item}")
    for path in names_source:
        failures += 1
        print(f"FALLA  la página pública nombra la fuente de datos: {path}")
    for path in names_dechalaca:
        failures += 1
        print(f"FALLA  la página de competiciones nombra una fuente de datos: {path}")
    for origin, path, status in broken:
        failures += 1
        print(f"ROTO   {status} {path}  ({origin})")
    print(f"\n{'sin problemas de navegación' if not failures else f'{failures} problemas de navegación'}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
