# Scraper DeChalaca multiliga y estilo por DT: plan de implementación

> **Para quien ejecute el plan:** usar `superpowers:executing-plans` (o subagent-driven-development). Los pasos usan casillas `- [ ]`. Regla del proyecto: un commit por tarea, probando antes de cada uno; se empuja a `feat/web-v1`, sin merge a `main`.

**Objetivo:** generalizar el scraper de las fichas de DeChalaca (hoy fijo a Liga 3 2025, solo Alianza Lima B y Universitario B) para cubrir Liga 1 y Liga 2 de las temporadas que el sitio publique, y usar los técnicos (DT) por partido de DeChalaca para hacer el «Estilo de juego por DT».

**Arquitectura:** el paquete pasa de `dechalaca_liga3` a `dechalaca`, con un catálogo versionado de competiciones (liga, temporada, fases, URL del índice) que alimenta al mismo flujo de siempre: índice → ficha → Google Sheet embebido → staging JSON → parquets curados. Un módulo nuevo cruza cada ficha con el `match_id` del bundle web por fecha y equipos (con una tabla de alias de clubes) y escribe un CSV versionado `tecnicos_por_partido.csv`, que `build_web_bundle` carga como tabla `match_managers`. El análisis por DT reutiliza `analysis/style.py` filtrando los partidos del técnico.

**Stack:** Python 3.11 (`py -3.11`), requests, BeautifulSoup + lxml, pandas/pyarrow, FastAPI/DuckDB, Next.js 14, pytest y Jest.

## Reglas de este plan (no se negocian)

1. **Quién corre el scraper.** DeChalaca bloquea de forma explícita a `ClaudeBot`, `anthropic-ai` y otros bots de IA en su `robots.txt`. Por eso las peticiones de red las lanza **Alvaro** con los comandos de este plan; la implementación, las pruebas (con fixtures locales) y el análisis de lo ya descargado los hace Claude. Donde el plan dice «**Punto de control**», se para y se espera lo que Alvaro descargue.
2. **Cortesía con el sitio.** User-Agent propio e identificable (`GroneStats-research`), pausa mínima de 1,5 s, caché en disco (nada se pide dos veces), reintentos con espera creciente solo ante 429/5xx, parada inmediata ante 403, y se respeta el `robots.txt` para ese User-Agent (hoy solo prohíbe `/administrator/` y `/buscada`).
3. **La fuente solo se nombra en documentos del repositorio**, no en páginas públicas de la web. La atribución en la web, si se quisiera, la decide Alvaro.
4. Las tablas de técnicos son datos de apoyo versionados (como `correcciones_sede.csv`); los datos crudos (`gronestats/data/**/raw|staging|curated`) siguen fuera de git.

## Hallazgos que condicionan el plan

- **Codificación (corregido tras revisar).** Al principio creí que los datos de Liga 3 tenían las tildes rotas; era la consola. En la caché cruda y en los parquets hay 0 caracteres de reemplazo y los nombres están bien. `fetch_html` decodifica de forma defensiva (UTF-8 y, si falla, cp1252), pero no hace falta volver a bajar Liga 3 por eso.
- **Identificador del partido.** Hoy es el slug de la URL y los archivos se nombran solo con él. En varias fases o ligas puede repetirse, así que el nombre pasa a `<fase>-<slug>`.
- **Titulares.** La heurística «los primeros 11 de cada equipo» falló en una final de Liga 3 (9 titulares detectados). Se reemplaza por una regla basada en quién entró, la nota y los minutos de salida, probada con esa misma hoja.
- **Fechas y nombres.** La fecha del Sheet viene como `Domingo 03/08/2025`; los clubes como `Alianza Lima B`, no como en el bundle. Hace falta parser de fecha y tabla de alias.
- **Cobertura del bundle.** El bundle web es solo Liga 1 (2022–2026). Liga 2 se descarga y cura (parquets propios en `gronestats/data/Liga 2 Peru/<temporada>/curated`), pero no entra a la web en este plan.
- **Lo que no sé todavía** (se resuelve en el punto de control 1): qué temporadas y fases publica el sitio para Liga 1 y Liga 2, si hay paginación en `/fichas`, y si el Sheet de Liga 1/2 tiene la misma estructura que el de Liga 3.

## Estructura de archivos

| Archivo | Qué hace |
|---|---|
| `gronestats/scrapers/dechalaca/` (renombrado de `dechalaca_liga3`) | Paquete del scraper |
| `.../fetch.py` | Descarga con caché, decodificación correcta, reintentos y `robots.txt` |
| `.../competitions.py` (nuevo) | `Phase`, `Competition`, lectura del catálogo CSV, Liga 3 2025 como entrada fija |
| `.../discover.py` (nuevo) | Lee el índice general `/fichas` y escribe el catálogo candidato |
| `.../index_scraper.py` | Índice de una fase; el filtro de equipos pasa a ser opcional |
| `.../ficha_sheet.py` | Parser del Sheet; nueva clasificación de titulares |
| `.../mapping.py` (nuevo) | Fecha, alias de clubes y cruce con el bundle |
| `.../run.py` | CLI: `discover`, `scrape`, `map` |
| `docs/recursos-dashboard/datos-de-apoyo/dechalaca_catalogo.csv` | Catálogo revisado de competiciones |
| `docs/recursos-dashboard/datos-de-apoyo/dechalaca_alias_equipos.csv` | Nombre en DeChalaca → `team_id` |
| `docs/recursos-dashboard/datos-de-apoyo/tecnicos_por_partido.csv` | `match_id`, `team_id`, técnico |
| `gronestats/web_bundle/build.py` | Carga el CSV y escribe `match_managers.parquet` |
| `gronestats/analysis/managers.py` (nuevo) | Tramos y registro por técnico |
| `gronestats/api/queries.py`, `app.py` | `managers` y `style?manager=` |
| `web/components/TeamStyle.tsx`, `web/app/equipos/[slug]/page.tsx` | Selector de técnico |

---

## Tarea 1: traer el scraper a `feat/web-v1` y renombrar el paquete

**Archivos:** crear `gronestats/scrapers/dechalaca/*`, `tests/test_dechalaca_*.py`, `tests/fixtures/dechalaca/*`; borrar los equivalentes `liga3`.

- [ ] **Paso 1: traer los archivos de la rama sin mezclar su historial**

```powershell
git checkout feat/web-v1
git checkout feature/liga3-alianza-univ-b-scraper -- gronestats/scrapers/dechalaca_liga3 tests/fixtures/dechalaca_liga3 tests/test_dechalaca_liga3_fetch.py tests/test_dechalaca_liga3_ficha.py tests/test_dechalaca_liga3_index.py tests/test_dechalaca_liga3_parquets.py tests/test_dechalaca_liga3_run.py tests/test_dechalaca_liga3_sheet.py tests/test_dechalaca_liga3_staging.py
git mv gronestats/scrapers/dechalaca_liga3 gronestats/scrapers/dechalaca
git mv tests/fixtures/dechalaca_liga3 tests/fixtures/dechalaca
foreach ($f in Get-ChildItem tests -Filter test_dechalaca_liga3_*.py) { git mv $f.FullName ($f.FullName -replace 'dechalaca_liga3','dechalaca') }
```

- [ ] **Paso 2: cambiar los imports y las rutas de fixtures**

```powershell
Get-ChildItem gronestats/scrapers/dechalaca, tests -Recurse -Include *.py | ForEach-Object { (Get-Content $_ -Raw -Encoding utf8) -replace 'dechalaca_liga3','dechalaca' | Set-Content $_ -Encoding utf8 -NoNewline }
```

- [ ] **Paso 3: ejecutar lo que ya había**

Run: `$env:PYTHONIOENCODING='utf-8'; py -3.11 -m pytest tests -q -k dechalaca`
Expected: todo en verde, igual que en la rama original.

- [ ] **Paso 4: commit**

```bash
git add -A gronestats/scrapers tests
git commit -m "chore(dechalaca): trae el scraper de Liga 3 y renombra el paquete a dechalaca"
```

---

## Tarea 2: fetch correcto (codificación, reintentos, robots, parada ante 403)

**Archivos:** modificar `gronestats/scrapers/dechalaca/fetch.py`, `tests/test_dechalaca_fetch.py`.

- [ ] **Paso 1: pruebas que fallan**

```python
# tests/test_dechalaca_fetch.py (añadir)
import pytest

from gronestats.scrapers.dechalaca import fetch
from gronestats.scrapers.dechalaca.fetch import Blocked, RobotsDisallowed, decode, fetch_html


class FakeResponse:
    def __init__(self, status=200, content=b"", encoding=None):
        self.status_code = status
        self.content = content
        self.encoding = encoding
        self.text = content.decode("latin-1")

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(self.status_code)


class FakeSession:
    def __init__(self, *responses):
        self.responses = list(responses)
        self.calls = 0

    def get(self, url, **kwargs):
        self.calls += 1
        return self.responses.pop(0)


def test_decode_prefers_utf8_and_falls_back_to_cp1252():
    assert decode("Yerón".encode("utf-8"), None) == "Yerón"
    assert decode("Yerón".encode("cp1252"), "utf-8") == "Yerón"


def test_retries_on_429_with_growing_waits(tmp_path):
    waits = []
    session = FakeSession(FakeResponse(429), FakeResponse(503), FakeResponse(200, "ok".encode()))
    html = fetch_html("https://x/y", tmp_path / "y.html", session=session, sleep=waits.append)
    assert html == "ok"
    assert session.calls == 3
    assert waits[0] < waits[1]  # espera creciente entre reintentos


def test_403_stops_immediately(tmp_path):
    session = FakeSession(FakeResponse(403), FakeResponse(200, b"no debe pedirse"))
    with pytest.raises(Blocked):
        fetch_html("https://x/y", tmp_path / "y.html", session=session, sleep=lambda s: None)
    assert session.calls == 1


def test_robots_disallow_blocks_without_request(tmp_path):
    class Robots:
        def allowed(self, url):
            return False

    session = FakeSession(FakeResponse(200, b"x"))
    with pytest.raises(RobotsDisallowed):
        fetch_html("https://x/administrator/a", tmp_path / "a.html", session=session, robots=Robots())
    assert session.calls == 0


def test_cache_hit_makes_no_request(tmp_path):
    cache = tmp_path / "c.html"
    cache.write_text("cacheado", encoding="utf-8")
    session = FakeSession()
    assert fetch_html("https://x/c", cache, session=session) == "cacheado"
    assert session.calls == 0
```

Run: `py -3.11 -m pytest tests/test_dechalaca_fetch.py -q` → falla (`Blocked`, `decode` no existen).

- [ ] **Paso 2: implementación**

```python
# gronestats/scrapers/dechalaca/fetch.py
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
    pass


def decode(content: bytes, declared: str | None) -> str:
    """UTF-8 estricto; si no es UTF-8 válido, la codificación declarada o cp1252 (sin perder tildes)."""
    try:
        return content.decode("utf-8")
    except UnicodeDecodeError:
        return content.decode(declared if declared and declared.lower() != "utf-8" else "cp1252", errors="replace")


class Robots:
    """`robots.txt` del sitio evaluado para nuestro User-Agent."""

    def __init__(self, base: str, *, session: requests.Session | None = None):
        parts = urlsplit(base)
        self._parser = urllib.robotparser.RobotFileParser()
        sess = session or requests.Session()
        resp = sess.get(f"{parts.scheme}://{parts.netloc}/robots.txt", headers={"User-Agent": USER_AGENT}, timeout=30)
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
    sleep: Callable[[float], None] = time.sleep,
) -> str:
    """HTML de `url` con caché en disco (idempotente), decodificado sin perder tildes."""
    if cache_path.exists() and not force:
        return cache_path.read_text(encoding="utf-8")
    if robots is not None and not robots.allowed(url):
        raise RobotsDisallowed(url)

    sess = session or requests.Session()
    for attempt in range(MAX_ATTEMPTS):
        resp = sess.get(url, headers={"User-Agent": USER_AGENT}, timeout=30)
        if resp.status_code == 403:
            raise Blocked(url)
        if resp.status_code in RETRY_STATUSES and attempt < MAX_ATTEMPTS - 1:
            sleep(REQUEST_DELAY_SECONDS * 2 ** (attempt + 1))
            continue
        resp.raise_for_status()
        break

    text = decode(resp.content, resp.encoding)
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(text, encoding="utf-8")
    sleep(REQUEST_DELAY_SECONDS)
    return text
```

- [ ] **Paso 3:** `py -3.11 -m pytest tests -q -k dechalaca` → verde.
- [ ] **Paso 4: commit** `fix(dechalaca): decodifica con tildes, reintenta ante 429/5xx, respeta robots y se detiene ante 403`

---

## Tarea 3: competiciones (catálogo) y filtro de equipos opcional

**Archivos:** crear `competitions.py`; modificar `config.py`, `index_scraper.py`, `models.py`, `staging.py`, `build_parquets.py`, `run.py`; pruebas `tests/test_dechalaca_competitions.py` y las existentes.

- [ ] **Paso 1: pruebas**

```python
# tests/test_dechalaca_competitions.py
from pathlib import Path

from gronestats.scrapers.dechalaca.competitions import Competition, Phase, classify_slug, load_catalog, liga3_2025


def test_classify_slug_reads_league_season_and_phase():
    assert classify_slug("liga1-2026-apertura") == ("Liga 1 Peru", 2026, "apertura")
    assert classify_slug("liga-1-2026-definición") == ("Liga 1 Peru", 2026, "definición")
    assert classify_slug("liga3-2025-fase-regional") == ("Liga 3 Peru", 2025, "fase-regional")
    assert classify_slug("liga2-2025-fase-1") == ("Liga 2 Peru", 2025, "fase-1")


def test_classify_slug_without_season_returns_none_season():
    assert classify_slug("liga3-definiciones") == ("Liga 3 Peru", None, "definiciones")


def test_classify_slug_ignores_other_pages():
    assert classify_slug("copa-libertadores-2026") is None


def test_liga3_keeps_its_two_teams_filter():
    comp = liga3_2025()
    assert comp.teams == ("alianza lima b", "universitario b")
    assert [p.key for p in comp.phases] == ["fase-regional", "fase-final", "definiciones"]


def test_load_catalog_groups_phases_by_competition(tmp_path: Path):
    csv = tmp_path / "cat.csv"
    csv.write_text(
        "league,season,phase,url,teams\n"
        "Liga 1 Peru,2026,apertura,https://dechalaca.com/fichas/liga1-2026-apertura,\n"
        "Liga 1 Peru,2026,clausura,https://dechalaca.com/fichas/liga1-2026-clausura,\n",
        encoding="utf-8",
    )
    comps = load_catalog(csv)
    assert len(comps) == 1
    assert comps[0].league == "Liga 1 Peru" and comps[0].season == 2026
    assert comps[0].teams is None
    assert [p.key for p in comps[0].phases] == ["apertura", "clausura"]
```

- [ ] **Paso 2: implementación de `competitions.py`**

```python
from __future__ import annotations

import csv
import re
from dataclasses import dataclass
from pathlib import Path

from gronestats.data_layout import SeasonDataLayout, season_layout

LEAGUES = {"1": "Liga 1 Peru", "2": "Liga 2 Peru", "3": "Liga 3 Peru"}
_SLUG_RE = re.compile(r"^liga-?(?P<n>[123])(?:-(?P<season>20\d{2}))?-(?P<phase>.+)$", re.IGNORECASE)
BASE = "https://dechalaca.com/fichas/"


@dataclass(frozen=True)
class Phase:
    key: str
    url: str


@dataclass(frozen=True)
class Competition:
    league: str
    season: int
    phases: tuple[Phase, ...]
    teams: tuple[str, ...] | None = None   # None = todos los equipos

    def layout(self, repo_root: Path | None = None) -> SeasonDataLayout:
        return season_layout(self.season, league=self.league, repo_root=repo_root)


def classify_slug(slug: str) -> tuple[str, int | None, str] | None:
    """(liga, temporada o None, fase) de un slug del índice general; None si no es de liga 1-3."""
    m = _SLUG_RE.match(slug.strip("/"))
    if not m:
        return None
    season = int(m.group("season")) if m.group("season") else None
    return LEAGUES[m.group("n")], season, m.group("phase").lower()


def liga3_2025() -> Competition:
    return Competition(
        league="Liga 3 Peru",
        season=2025,
        phases=(
            Phase("fase-regional", BASE + "liga3-2025-fase-regional"),
            Phase("fase-final", BASE + "liga3-2025-fase-final"),
            Phase("definiciones", BASE + "liga3-definiciones"),
        ),
        teams=("alianza lima b", "universitario b"),
    )


def load_catalog(path: Path) -> list[Competition]:
    """Competiciones desde el catálogo revisado (`league,season,phase,url,teams`; `teams` separado por `|`)."""
    grouped: dict[tuple[str, int], list[Phase]] = {}
    teams: dict[tuple[str, int], tuple[str, ...] | None] = {}
    with path.open(encoding="utf-8-sig", newline="") as fh:
        for row in csv.DictReader(fh):
            key = (row["league"], int(row["season"]))
            grouped.setdefault(key, []).append(Phase(row["phase"], row["url"]))
            raw = (row.get("teams") or "").strip()
            teams[key] = tuple(t.strip().lower() for t in raw.split("|")) if raw else None
    return [Competition(league, season, tuple(phases), teams[(league, season)]) for (league, season), phases in grouped.items()]
```

- [ ] **Paso 3: filtro opcional en `parse_index`** — firma `parse_index(html, *, fase, base_url, teams=None)`; `if teams is not None and not _is_target(local, visitante, teams): continue`; `_is_target(local, visitante, teams)` usa el parámetro en vez de la constante `TARGET_TEAMS` (se borra de `config.py`). Probar con los fixtures de Liga 3 (`teams=("alianza lima b", "universitario b")` da lo de antes) y con `teams=None` (devuelve todos los partidos del índice del fixture).
- [ ] **Paso 4: clave de partido.** En `models.py` añadir a `Match` la propiedad `stem` → `safe_stem(f"{self.fase}-{self.match_id}")`; `run.py`, `staging.write_record` y los parquets usan `match.stem` para nombrar archivos de caché y staging (el `match_id` del registro sigue siendo el slug). `build_parquets` deduplica por `(fase, match_id)`. Prueba: dos partidos con el mismo slug en fases distintas no se pisan.
- [ ] **Paso 5: CLI.** `run.py` pasa a tener subcomandos: `scrape --league "Liga 1 Peru" --season 2026 [--catalog RUTA] [--limit N] [--force] [--layer1-only]` (sin `--catalog` y con Liga 3 2025 usa `liga3_2025()`; si no, lee `docs/recursos-dashboard/datos-de-apoyo/dechalaca_catalogo.csv`). El `layout` sale de `Competition.layout()`, no de `config.layout()`. Un `Blocked` aborta el lote con mensaje claro; `--limit N` procesa solo N partidos por fase (para el punto de control 2). Pruebas en `tests/test_dechalaca_run.py` con `fetch_html` parcheado.
- [ ] **Paso 6:** `py -3.11 -m pytest tests -q -k dechalaca` → verde (Liga 3 sigue dando los mismos 21 partidos con los fixtures).
- [ ] **Paso 7: commit** `feat(dechalaca): competiciones por catálogo, filtro de equipos opcional y clave fase+slug`

---

## Tarea 4: descubrir las temporadas y fases que publica el sitio

**Archivos:** crear `discover.py`; modificar `run.py`; prueba `tests/test_dechalaca_discover.py`.

- [ ] **Paso 1: implementar el descubrimiento con `classify_slug`**

```python
# gronestats/scrapers/dechalaca/discover.py
from __future__ import annotations

import csv
from pathlib import Path

from bs4 import BeautifulSoup

from .competitions import BASE, classify_slug


def parse_fichas_index(html: str) -> list[dict]:
    """Enlaces `/fichas/<slug>` del índice general que corresponden a Liga 1, 2 o 3."""
    soup = BeautifulSoup(html, "lxml")
    found: dict[str, dict] = {}
    for a in soup.find_all("a", href=True):
        href = a["href"]
        if not href.startswith(BASE) and not href.startswith("/fichas/"):
            continue
        slug = href.rstrip("/").rsplit("/", 1)[-1]
        parsed = classify_slug(slug)
        if parsed is None:
            continue
        league, season, phase = parsed
        url = href if href.startswith("http") else f"https://dechalaca.com{href}"
        found[slug] = {"league": league, "season": season, "phase": phase, "url": url, "slug": slug}
    return sorted(found.values(), key=lambda r: (r["league"], r["season"] or 0, r["phase"]))


def write_catalog_candidate(rows: list[dict], path: Path) -> None:
    """CSV para revisar a mano: la temporada vacía (p. ej. `liga3-definiciones`) se completa a mano."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow(["league", "season", "phase", "url", "teams"])
        for r in rows:
            w.writerow([r["league"], r["season"] or "", r["phase"], r["url"], ""])
```

- [ ] **Paso 2: prueba con un HTML sintético** (enlaces `liga1-2026-apertura`, `liga-1-2026-definición`, `liga3-definiciones`, `copa-libertadores-2026`, `/administrator/x`): espera 3 filas, orden por liga/temporada/fase, y la temporada `None` conservada.
- [ ] **Paso 3: subcomando** `discover [--pages N]` descarga `https://dechalaca.com/fichas` (y `?page=2…` si el HTML trae paginación; se decide en el punto de control, no se adivina), guarda el HTML crudo en `gronestats/data/dechalaca/raw/fichas_index_<n>.html` y escribe el catálogo candidato en `gronestats/data/dechalaca/catalogo_candidato.csv`.
- [ ] **Paso 4: commit** `feat(dechalaca): descubrimiento de competiciones desde el índice general`

### Punto de control 1 (Alvaro corre; Claude revisa)

```powershell
py -3.11 -m gronestats.scrapers.dechalaca.run discover
```

Son 1 o pocas peticiones. Claude lee `gronestats/data/dechalaca/catalogo_candidato.csv` y el HTML guardado, y con eso: (a) corrige el parser si el índice general pagina o agrupa distinto, (b) propone el catálogo definitivo (temporadas de Liga 1 y Liga 2, fases, años que faltan) y (c) lo guarda como `docs/recursos-dashboard/datos-de-apoyo/dechalaca_catalogo.csv` para que Alvaro lo apruebe antes de cualquier descarga masiva. **No se sigue sin esa aprobación.**

---

## Tarea 5: comprobar el Sheet de Liga 1 y Liga 2, y arreglar los titulares

**Archivos:** modificar `ficha_sheet.py`; añadir fixtures `tests/fixtures/dechalaca/sheet_final_u_b_juventus.html` (copiada de `gronestats/data/Liga 3 Peru/2025/raw/sheets/`) y la de un partido de Liga 1 y otro de Liga 2 tras el punto de control 2; pruebas en `tests/test_dechalaca_sheet.py`.

### Punto de control 2 (Alvaro corre; Claude revisa)

```powershell
py -3.11 -m gronestats.scrapers.dechalaca.run scrape --league "Liga 1 Peru" --season 2026 --limit 2
py -3.11 -m gronestats.scrapers.dechalaca.run scrape --league "Liga 2 Peru" --season <año del catálogo> --limit 2
```

Son unas 4 fichas por fase (ficha + sheet). Claude abre `staging/review_manual.csv` y los JSON y confirma: etiquetas del Sheet (`DT`, `Jugadores`, `Entra/Sale`), si la fecha y el estadio salen completos, y cuántas filas de jugadores hay (en Liga 1 puede haber más suplentes). Ajusta el parser si algo cambia, copiando un Sheet real de cada liga como fixture.

- [ ] **Paso 1: prueba que reproduce el fallo de la final (9 titulares)**

```python
def test_final_universitario_b_detects_eleven_starters():
    sheet = Path("tests/fixtures/dechalaca/sheet_final_u_b_juventus.html").read_text(encoding="utf-8")
    match = Match(match_id="final-universitario-b-2-juventus-huamachuco-1", fase="definiciones", url="", local="Universitario B", visitante="Juventus Huamachuco", goles_local=2, goles_visitante=1)
    lineups = parse_ficha_sheet(sheet, match=match)["lineups"]
    for team in (match.local, match.visitante):
        assert 10 <= sum(1 for p in lineups if p["equipo"] == team and p["es_titular"]) <= 11
```

(El orden local/visitante del partido se toma de `matches_manifest.csv` del propio fixture.)

- [ ] **Paso 2: nueva regla.** En `_parse_lineups`/`_apply_substitutions`, `es_titular` deja de salir de la posición. Se calcula al final por equipo con `classify_starters(players, entrants)`: 
  1. entran como suplente los que figuran en la columna «Entra» → no titulares;
  2. entre el resto, titular = tiene nota, o `min_sale`, o tarjeta (jugó);
  3. si salen menos de 10 titulares (hoja sin notas), vuelve a la regla posicional pero **saltando** a los que entraron como suplentes; si aun así no son 10–11, se deja la fila para `review_manual.csv`.
  La prueba del paso 1 pasa y las existentes de Liga 3 siguen verdes.
- [ ] **Paso 3: commit** `fix(dechalaca): titulares por quién entró y quién jugó, no por la posición de la fila`

---

## Tarea 6: cruzar cada ficha con el `match_id` del bundle y escribir los técnicos

**Archivos:** crear `mapping.py`, `tests/test_dechalaca_mapping.py`; datos `dechalaca_alias_equipos.csv` y `tecnicos_por_partido.csv`.

- [ ] **Paso 1: pruebas**

```python
from datetime import date

import pandas as pd

from gronestats.scrapers.dechalaca.mapping import match_to_bundle, norm_team, parse_fecha


def test_parse_fecha_reads_weekday_prefixed_dates():
    assert parse_fecha("Domingo 03/08/2025") == date(2025, 8, 3)
    assert parse_fecha("") is None


def test_norm_team_ignores_accents_case_and_punctuation():
    assert norm_team("Sport Huancayo ") == norm_team("sport  huancayo")
    assert norm_team("Cienciano") == norm_team("CIENCIANO")


def test_match_to_bundle_pairs_by_date_and_alias_and_reports_leftovers():
    bundle = pd.DataFrame(
        {"match_id": [1, 2], "date": pd.to_datetime(["2026-02-01 15:00", "2026-02-08 15:00"]), "home_id": [10, 20], "away_id": [20, 10]}
    )
    ficha = pd.DataFrame(
        [
            {"slug": "a", "fecha": "Domingo 01/02/2026", "local": "Club A", "visitante": "Club B", "dt_local": "Pérez, Juan", "dt_visitante": "Soto, Ana"},
            {"slug": "z", "fecha": "Sábado 14/02/2026", "local": "Club A", "visitante": "Club B", "dt_local": "x", "dt_visitante": "y"},
        ]
    )
    aliases = {norm_team("Club A"): 10, norm_team("Club B"): 20}
    rows, unmatched = match_to_bundle(ficha, bundle, aliases)
    assert [(r["match_id"], r["team_id"], r["manager"]) for r in rows] == [(1, 10, "Pérez, Juan"), (1, 20, "Soto, Ana")]
    assert [u["slug"] for u in unmatched] == ["z"]


def test_match_to_bundle_tolerates_one_day_of_difference():
    bundle = pd.DataFrame({"match_id": [1], "date": pd.to_datetime(["2026-02-01 22:00"]), "home_id": [10], "away_id": [20]})
    ficha = pd.DataFrame([{"slug": "a", "fecha": "Lunes 02/02/2026", "local": "A", "visitante": "B", "dt_local": "x", "dt_visitante": "y"}])
    rows, unmatched = match_to_bundle(ficha, bundle, {norm_team("A"): 10, norm_team("B"): 20})
    assert len(rows) == 2 and unmatched == []
```

- [ ] **Paso 2: implementación**

```python
# gronestats/scrapers/dechalaca/mapping.py
from __future__ import annotations

import re
import unicodedata
from datetime import date, timedelta

import pandas as pd

_DATE_RE = re.compile(r"(\d{1,2})/(\d{1,2})/(\d{4})")


def parse_fecha(text: str | None) -> date | None:
    m = _DATE_RE.search(text or "")
    return date(int(m.group(3)), int(m.group(2)), int(m.group(1))) if m else None


def norm_team(name: str) -> str:
    base = unicodedata.normalize("NFKD", name or "")
    base = "".join(c for c in base if not unicodedata.combining(c)).lower()
    return re.sub(r"[^a-z0-9]+", " ", base).strip()


def match_to_bundle(ficha: pd.DataFrame, bundle: pd.DataFrame, aliases: dict[str, int], *, tolerance_days: int = 1):
    """Une cada ficha con un partido del bundle por (local, visitante) y fecha ±`tolerance_days`.

    Devuelve (filas `match_id, team_id, manager, slug`, fichas sin pareja o ambiguas)."""
    games = bundle.assign(day=pd.to_datetime(bundle["date"]).dt.date)
    rows: list[dict] = []
    unmatched: list[dict] = []
    for f in ficha.to_dict("records"):
        day = parse_fecha(f.get("fecha"))
        home, away = aliases.get(norm_team(f["local"])), aliases.get(norm_team(f["visitante"]))
        if day is None or home is None or away is None:
            unmatched.append({**f, "motivo": "fecha o club sin alias"})
            continue
        hits = games[
            (games["home_id"] == home)
            & (games["away_id"] == away)
            & games["day"].between(day - timedelta(days=tolerance_days), day + timedelta(days=tolerance_days))
        ]
        if len(hits) != 1:
            unmatched.append({**f, "motivo": f"{len(hits)} partidos en el bundle"})
            continue
        match_id = int(hits.iloc[0]["match_id"])
        for team_id, manager in ((home, f.get("dt_local")), (away, f.get("dt_visitante"))):
            rows.append({"match_id": match_id, "team_id": team_id, "manager": manager, "slug": f["slug"]})
    return rows, unmatched
```

- [ ] **Paso 3: subcomando `map --season 2026`** — lee `curated/matches.parquet` de la competición y el `matches.parquet` del bundle, carga `dechalaca_alias_equipos.csv` (`dechalaca_nombre,team_id`); si falta un alias, **lo escribe en `alias_pendientes.csv`** con los nombres de `teams.parquet` más parecidos como sugerencia, y no adivina. Escribe `tecnicos_por_partido.csv` (`season,match_id,team_id,team,manager,source_slug`) y `tecnicos_sin_pareja.csv`. Reglas de calidad antes de escribir: cada `match_id` aparece en 2 filas (una por equipo); ningún técnico vacío; los nombres se normalizan de `Apellido, Nombre` a `Nombre Apellido` solo para mostrar (el original se conserva).
- [ ] **Paso 4: commit** `feat(dechalaca): cruce de fichas con el bundle y tabla de técnicos por partido`

---

## Tarea 7: descargar las temporadas aprobadas y auditar los técnicos

**Esta tarea la corre Alvaro; Claude audita.**

- [ ] **Paso 1: completar Liga 3 2025** (baja las páginas 2 en adelante de cada índice; la caché existente se reutiliza sin pedirla de nuevo):

```powershell
py -3.11 -m gronestats.scrapers.dechalaca.run scrape --league "Liga 3 Peru" --season 2025
```

- [ ] **Paso 2: Liga 1 2026** (≈ 306 fichas, ≈ 15 min, reanudable gracias a la caché):

```powershell
py -3.11 -m gronestats.scrapers.dechalaca.run scrape --league "Liga 1 Peru" --season 2026
```

- [ ] **Paso 3: auditoría (Claude).** Con `review_manual.csv`, `errors.csv` y `tecnicos_sin_pareja.csv`: porcentaje de partidos cruzados (meta: 100 % de los terminados en 2026), partidos con goles ≠ marcador, y comparación de técnicos DeChalaca vs SofaScore: cuántos clubes cambian de DT, en qué fechas, y qué nombres difieren solo por escritura. El resultado va a `docs/recursos-dashboard/tecnicos-dechalaca-vs-sofascore.md`.
- [ ] **Paso 4: el resto de las temporadas** del catálogo aprobado (Liga 1 2022–2025 y Liga 2) en tandas por temporada, una por una; tras cada una, auditoría corta como la del paso 3. Si una temporada no cruza bien, se corrige antes de pasar a la siguiente.
- [ ] **Paso 5: commit** del CSV de alias, `tecnicos_por_partido.csv` y el informe: `data(dechalaca): técnicos por partido de Liga 1 <temporadas> y auditoría contra SofaScore`

---

## Tarea 8: técnicos en el bundle y en la API

**Archivos:** `gronestats/web_bundle/build.py`, `gronestats/analysis/managers.py` (nuevo), `gronestats/api/queries.py`, `gronestats/api/app.py`; pruebas `tests/test_managers.py`, `tests/test_api_managers.py`; fixture `tests/fixtures/web_inputs.py`.

- [ ] **Paso 1: pruebas de `analysis/managers.py`** (módulo puro, patrón de `analysis/style.py`): `stints(team_games, managers)` devuelve, por técnico y equipo, partidos, G-E-P, puntos, % de puntos (mitades hacia arriba), primera y última fecha; un técnico que vuelve tras otro queda en **dos tramos**; partidos sin técnico en la tabla se cuentan aparte como `sin_dato`.
- [ ] **Paso 2: bundle.** `build.py` carga `docs/recursos-dashboard/datos-de-apoyo/tecnicos_por_partido.csv` (como `correcciones_sede.csv`) y escribe `match_managers.parquet` (`season, match_id, team_id, manager`). El esquema sube a **1.9.0** (tabla nueva, sin cambiar las existentes); `manifest.json` la lista; si el CSV no existe, la tabla sale vacía y la API responde «sin técnicos» en vez de fallar. Prueba de esquema y de bundle vacío.
- [ ] **Paso 3: API.**
  - `GET /v1/teams/{team_id}/seasons/{season}/managers` → lista de técnicos con sus tramos (de `stints`).
  - `GET /v1/teams/{team_id}/seasons/{season}/style?tournament=&manager=` → mismo cálculo de bloques de cinco partidos, pero solo con los partidos de ese técnico (`team_style` filtra `games` por `match_id` del técnico antes de `blocks`); sin `manager` todo queda como hoy. `manager` inexistente → 404; con técnico y torneo «Acumulada» los bloques siguen cruzando de torneo.
  - Pruebas: filtro por técnico, técnico con dos tramos, partidos sin dato, 404.
- [ ] **Paso 4: reconstruir el bundle real** (`py -3.11 -m gronestats.web_bundle.build` o el comando del proyecto) y comprobar con `curl` que Sport Huancayo 2026 muestra los técnicos de DeChalaca y que los cambios coinciden con el informe de la Tarea 7.
- [ ] **Paso 5: commit** `feat(api): técnicos por partido (DeChalaca) y estilo de juego por técnico`

---

## Tarea 9: web, documentación y cierre

**Archivos:** `web/lib/types.ts`, `web/lib/style.ts` (+ test), `web/components/TeamStyle.tsx`, `web/app/equipos/[slug]/page.tsx`, `scripts/smoke_web.py`, `docs/recursos-dashboard/estilo-de-juego-equipo.md`, `README.md` de ese directorio.

- [ ] **Paso 1:** tipos `TeamManagers` y `TeamStyle.manager`; selector «Técnico» (píldoras, como «Torneo») en la sección Estilo de juego, que añade `?dt=<nombre>` a la URL; cada píldora muestra los partidos del tramo. Con un técnico elegido, el título aclara «Solo con <técnico> (n partidos)» y se mantiene el aviso de muestras chicas (menos de 5 partidos), sin veredictos de color.
- [ ] **Paso 2:** pruebas Jest para las etiquetas nuevas; `npx tsc --noEmit`.
- [ ] **Paso 3:** humo y enlaces con API (8000) y web (3000) levantadas: `py -3.11 scripts/smoke_web.py` (hoy 74/74, más las agujas del selector de técnico) y `py -3.11 scripts/check_links.py`. Capturas con Edge headless de un equipo con dos técnicos y de uno con uno; se dirá que los clics del selector no se probaron con ratón real si la extensión de Chrome sigue desconectada.
- [ ] **Paso 4: documentación.** `estilo-de-juego-equipo.md`: sustituir el párrafo «no está hecho» por el método por técnico y sus límites (tramos, muestras chicas, partidos sin técnico); un `README` del scraper actualizado (`gronestats/scrapers/dechalaca/README.md`) con los comandos de este plan, el robots, y la cobertura real lograda; fila nueva en el `README` de `docs/recursos-dashboard`.
- [ ] **Paso 5: verificación final y commit.** `pytest tests -q` completo (hoy 580 pasan, 2 omitidas), `npx jest` (hoy 221), `tsc` limpio, humo y enlaces. Commit `feat(web): estilo de juego por técnico` y push a `feat/web-v1`.
- [ ] **Paso 6:** actualizar la memoria `liga3-scraper-dechalaca.md` (ahora el scraper es multiliga y vive en `feat/web-v1`).

## Riesgos y cómo se tratan

| Riesgo | Tratamiento |
|---|---|
| El sitio cambia la estructura entre temporadas viejas y nuevas | Se descarga por temporada y se audita cada una antes de seguir; los parsers buscan por etiquetas, no por posición fija |
| Un club se llama distinto entre temporadas | `dechalaca_alias_equipos.csv` es explícito y los faltantes se listan en `alias_pendientes.csv`, sin adivinar |
| Una ficha sin Sheet publicado | Se anota en `fallback_needed.csv`; se aceptan huecos de técnico y la web los muestra como «sin dato» |
| Bloqueo del sitio (403) | El lote se detiene; se retoma otro día con la caché intacta |
| Técnicos con escrituras distintas (`Pérez, Juan` / `Juan Pérez`) | Se normaliza para agrupar y se conserva el original |

## Fuera de alcance

Mostrar Liga 2 o Liga 3 en la web; notas de los jugadores de DeChalaca (escala 0–20) en las páginas; «Compañeros» del equipo y «Pases y zonas» del jugador; atribución pública de la fuente.

---

## Notas de ejecución (2026-11-30)

Tareas 1 a 6 hechas (commits e7c0ff7, ea1d17b, 5542110, 65440bc, 7ea699b, 77724b7 y el del cruce con el bundle). Lo que cambió respecto a lo previsto:

- **Tarea 4.** El catálogo salió del menú de competiciones que trae cada página del sitio (ya estaba en el fixture del índice de Liga 3), sin pedir nada a la red: `datos-de-apoyo/dechalaca_catalogo.csv`, con 30 fases de Liga 1 y 2 desde 2020 y los huecos anotados en `dechalaca-catalogo.md`. Los slugs son muy irregulares, así que el clasificador se reescribió. `discover` queda para refrescar el catálogo.
- **Tarea 5.** La causa de los titulares mal marcados no era la regla posicional: el parser de cambios seguía leyendo la tabla de goles y marcaba a los goleadores como suplentes. Afectaba a 3 de los 21 partidos de Liga 3. Se corrigió ahí, con la hoja real como fixture, y no hizo falta la regla nueva de `classify_starters`.
- **Paginación (no estaba en el plan).** Cada índice de fase pagina de a 50 partidos (`/pagina-2-50`...) y el scraper original solo leía la primera página: los 21 partidos de Liga 3 son incompletos. `discover_matches` ahora recorre todas las páginas.
- **Tarea 6.** `map` usa como alias los nombres del propio bundle y una tabla manual `dechalaca_alias_equipos.csv` (que se crea tras la primera descarga, con sugerencias en `alias_pendientes.csv`).

Pendiente que requiere red (lo corre Alvaro): punto de control 2 (`scrape ... --limit 2` de Liga 1 y Liga 2) y la tarea 7.

---

## Estado al 2026-12-02

- **Tarea 7 hecha.** Liga 1 2020-2026 (2.108 partidos), Liga 2 2020-2026 (1.016) y Liga 3 2025-2026 (665) están descargadas y auditadas. Errores de calidad abiertos: Liga 1, 11; Liga 2, 8; Liga 3, 25.
- **Se hizo fuera del plan**, todo con pruebas y sin commitear: marcadores verificados con otra fuente (`dechalaca_marcadores_corregidos.csv`); correcciones automáticas de la hoja (`repair.py`: notas fuera de rango, jugador repetido, goleador con otro nombre, autogol o gol en la columna equivocada; la regla «sale sin entrar = titular» se probó y se quitó porque SofaScore la refutó en 12 de 13 casos); tabla de alias de clubes de Liga 2 y 3 (`dechalaca_alias_clubes.csv`); y dos arreglos del lector del índice (fichas archivadas bajo la carpeta de otra competición y marcadores con guion largo). Ver `docs/recursos-dashboard/dechalaca-normalizacion.md` y `dechalaca-catalogo.md`.
- **Pendiente que requiere red (lo corre Alvaro):** `scrape` de Liga 1 (2021, 2024, 2025, 2026), Liga 2 (2021, 2023, 2025, 2026) y Liga 3 (2025, 2026) para bajar las 92 fichas que el lector ya descubre.
- **Tareas 8 y 9** (técnicos en el bundle y la API, y selector en la web) siguen sin hacerse. La inclusión de Liga 2 y 3 en la web, que este plan dejaba fuera de alcance, tiene su propio diseño: `docs/superpowers/specs/2026-12-01-ligas-2-y-3-web-design.md`.
