# Copa Libertadores y Copa Sudamericana: el camino de los clubes peruanos y sus jugadores — plan

> **Nota (2026-12-22):** el esquema 1.26.0 lo tomó la simulación de 2027 y el 1.27.0 la nacionalidad por jugador; este plan usa el siguiente libre, **1.28.0**.

> Para quien lo ejecute: usar `superpowers:subagent-driven-development` o `superpowers:executing-plans`. Los pasos llevan casillas (`- [ ]`). **Es un plan para aprobar: todavía no se ha descargado ni construido nada.** **Las peticiones a SofaScore las lanza Alvaro** con su sesión de Chrome visible (`! comando` en la sesión). Claude no ejecuta los scrapers ni `ScraperFC`, implementa con fixtures y audita lo descargado. La regla de móvil sigue vigente: nada de verificación móvil hasta la fase final (desplegado en Vercel y con usuarios activos).

**Objetivo.** Traer los partidos de la **Copa Libertadores** y la **Copa Sudamericana** (fases previas, grupos y eliminatorias) para ver el año completo de los clubes peruanos y de sus jugadores, no solo la liga. Se guarda el listado completo de cada edición. La web muestra sobre todo **el camino de cada club peruano** (de la ronda en que entró hasta la que lo eliminó) y **el rendimiento del jugador en el año**, separado por competición.

**Resumen de lo que se encontró en el código.**
1. **El vínculo de identidades ya existe.** En el paquete de Liga 1, `player_id` y `team_id` son los ids de SofaScore (`gronestats/web_bundle/schema.py:67-70`), los mismos que traen los partidos de copa. Se midió sin red con los datos que ya hay en el repo: de los jugadores de clubes peruanos en la Libertadores, aparecen con el mismo `player_id` en `player_match` de Liga 1 de esa temporada **96 de 97 (2022), 110 de 112 (2023), 106 de 107 (2024) y 31 de 31 (Alianza Lima 2025)**. No hace falta cruzar por nombre. El `player_key` por club y temporada es del paquete de competiciones (Liga 2 y 3, fichas de DeChalaca) y no participa aquí.
2. **Ya hay datos de la Libertadores en el repo** (`gronestats/data/Copa Libertadores/`, del commit `3444f80`, 2025-08-26, «esqueleto»): el listado de 2022, 2023 y 2024 (464 partidos), estadísticas por jugador y partido en libros por grupo y ronda, y **8 libros `Sofascore_<id>.xlsx` de Alianza Lima 2025 con el formato completo de Liga 1**, dos de ellos de fase previa (ante Nacional y Boca). Esto prueba que **los partidos de clasificación traen el detalle completo**: jugadores, tiros, impulso, posiciones y mapas de calor.
3. **El transporte y la ingesta reanudable sirven tal cual.** `sofascore_results.py` (Liga 2 y 3) ya hace casi todo lo que hace falta para una copa: temporadas, listado paginado, incidentes, alineaciones, libro de registro y corte al primer bloqueo. Lo que está atado a Liga 1, a Liga 2 y 3 o al torneo 406 son unos pocos diccionarios y valores por defecto (detalle en §1).

---

## 1. Inventario: qué existe hoy (verificado en el código)

### 1.1 Descubrir y bajar (Liga 1)

| Pieza | Dónde | Qué hace | Para copas |
|---|---|---|---|
| Transporte | `gronestats/processing/sofascore_session.py:136-182` (`get_json`) | Una sesión de Chrome visible, calentada en www.sofascore.com, que pide `/api/v1/...` con `fetch`. Quita la `/` final (`api_path`, `:34-38`: con `/` final SofaScore da 403). Reintenta y recalienta ante 403 o 429. Variables en `:23-27`: `GRONESTATS_SOFASCORE_HEADLESS`, `_ATTEMPTS`, `_MIN_INTERVAL` (0,4 s), `_CALL_TIMEOUT` | **Tal cual** |
| Protección | `sofascore_batches.py:81-100` (`BlockGuard`), `:66` (`ScrapeBlocked`) | Un 404 es un dato ausente. Cualquier otro error corta todas las llamadas, para no guardar datos a medias | **Tal cual** |
| Reanudación | `sofascore_batches.py:103-128` (`Ledger`, JSON Lines), `:131-171` (`run_batches`: tandas, pausa, corte tras 3 fallos seguidos) | Cada intento queda en `scrape_ledger.jsonl`; lo que tiene `ok` no se vuelve a pedir | **Tal cual** |
| Listado de temporada | `sofascore_batches.py:358-378` (`list_season_events`, `events/last/{página}`; detecta el corte por bloqueo y el listado vacío) | Todos los partidos jugados de una temporada | **Tal cual** |
| Temporadas | `sofascore_team_ids.py:76-85` (`select_seasons`: busca el año en `year` o `name`) | `{año: season_id}` | **Tal cual** (la Libertadores se juega en el año natural: «Copa Libertadores 2022» en los datos antiguos) |
| Rondas | `sofascore_upcoming.py:39` (`CUP_ROUNDS` por `cupRoundType`: 1 final, 2 semifinal, 4 cuartos, 8 octavos, 16 dieciseisavos) y `:60-67` (`round_name`) | Nombre de la ronda eliminatoria | Se reutiliza y se amplía (las fases previas no tienen `cupRoundType`; ver §2) |
| Marcador con penales | `sofascore_results.py:75-98` (`_scores`: `display`, o `current` menos `penalties`) | Goles del partido y tanda aparte | **Tal cual** |
| Fila de partido | `sofascore_results.py:101-124` (`event_row`, `EVENT_COLUMNS` en `:57-60`) | Id, fecha UTC, estado, equipos, marcador, penales, ronda, nombre del torneo, estadio | Se amplía con `group`, `country` del equipo y `customId` (ida y vuelta) |
| Alineaciones e incidentes | `sofascore_results.py:136-189` (`parse_squads`), `sofascore_batches.py:527-582` (`parse_incidents`, `make_incidents_processor`) | Plantilla completa con minutos; goles, tarjetas y cambios con minuto | **Tal cual** |
| Detalle de partido | `data_loader_unprep.py:291-401` (`scrape_match_details`) + `sofascore_batches.py:178-197` (`make_details_processor`) | Un libro `Sofascore_<id>.xlsx` con Team Stats, Player Stats, Average Positions, Shotmap, Match Momentum y Heatmaps | **Tal cual**: recibe un «maestro» (DataFrame con `match_id`/`match_url`) y una carpeta |
| Listado de Liga 1 (maestro) | `data_loader_unprep.py:214-261` (`fetch_matches`: llama a `get_match_dicts` y además a `/event/{id}` **por cada partido**) | Maestro con DT, árbitro, estadio y goles por tiempo | **No**: cuesta una llamada por partido y depende de `ScraperFC.comps` (ver abajo) |
| Pipeline | `processing/pipeline.py` (`PipelinePaths`, `:102-140`; `--league` con valor por defecto «Liga 1 Peru» en `:2736` y `:2748`) → `<liga>/<año>/{raw,staging,curated,dashboard}` | Staging, curated, warehouse y validación por liga y temporada | Sirve como lector de los libros; las copas no necesitan tablas ni torneos cortos |

**Costo medido en los libros de registro de Liga 1, 2 y 3** (mediana de las filas `ok`): `details` 7 llamadas y 4,8 s por partido (131 partidos); `heatmaps` 41 llamadas y 25 s (231); `incidents` y `lineups` 1 llamada y 0,6 s (≈1.900 y ≈1.600). Las pausas por defecto (`sofascore_batches.py:697`) suman: `details` 5 partidos cada 20 s (≈4 s más por partido) y `heatmaps` 3 cada 45 s (≈15 s más). Las «≈35 llamadas por partido» de la skill `update-matchday` son `details` más `heatmaps`. **Los mapas de calor son el 85 % de las llamadas y el 70 % del tiempo.**

### 1.2 Qué está atado a Liga 1, a Liga 2/3 o a un torneo

- `ScraperFC/sofascore.py:23-39` (`comps`) trae «Copa Libertadores»: 384, pero **no la Sudamericana**. El `COMPS` del repo (`data_loader_unprep.py:23-35`, con «Copa Sudamericana»: 480) **no se usa en ningún sitio**: `get_match_dicts` busca en el `comps` de ScraperFC, así que `data_loader_unprep -l "Copa Sudamericana"` fallaría con `InvalidLeagueException`. Lo mismo pasa en `sofascore_batches.py:771` (`sofascore_module.comps[args.league]`, modo `fixtures`). **Conclusión: la ingesta continental no pasa por `get_match_dicts`; usa `list_season_events` con el id explícito, como ya hace `sofascore_results`.**
- `sofascore_results.py:53-54` (`DEFAULT_TOURNAMENTS`, `LEAGUE_FOLDERS`) y `:278` (solo acepta `liga-2=` o `liga-3=`).
- `sofascore_team_ids.py:39` (`ANCHOR_TOURNAMENT_ID = 406`: descubre torneos dentro de la categoría Perú; las copas están en la categoría «South America», hipótesis).
- `web_bundle/build.py:58` (`DEFAULT_SEASONS` 2022-2026), `:84-103` (`build_matches` descarta todo lo que no sea Apertura o Clausura con `tournament_of`, `analysis/title_race.py:41-46`) y `:112-145` (`build_final_matches`, que busca «Grand Final» o «Playoffs»). **Un partido de copa no debe entrar en `matches` ni en `final_matches`**: alimentaría tablas, `title_odds`, `team_match` y la unión `PLAYER_MATCHES` de la API (`api/queries.py:49`).
- `web_bundle/schema.py:52` (`TOURNAMENTS = ("Apertura", "Clausura")`) y el comentario de `player_season` (`:119-122`: liga más fase final).
- Paquete de competiciones: `competitions_schema.py:27-29` (`LIGAS` solo liga-2 y liga-3; claves de club `club_key` de DeChalaca). No sirve de base: las copas tienen ids de SofaScore, xG y tiros, como Liga 1.

### 1.3 Publicación (hoy)

`py -3.11 -m gronestats.web_bundle.build` lee `<año>/dashboard/current/*.parquet` de cada temporada y escribe `gronestats/data/Liga 1 Peru/web/releases/<id>/` más el puntero `current` (`build.py:789-797`, `:832`). La API lee siempre el release inmutable al que apunta `current` (`api/store.py:3`, `:114-119`) y **rechaza un release al que le falta una tabla del esquema**. Por eso, tras subir la versión del esquema, hay que **reconstruir antes de reiniciar la API** (`schema.py:42-50`). La versión actual es **1.25.0** (`schema.py:51`). Liga 2 y 3 tienen otro paquete con su propio esquema y su propio puntero (`competitions_schema.py:25`, 1.6.0; `api/competitions_store.py`).

### 1.4 Datos continentales que ya están en el repo (sin red)

Están versionados: 353 archivos en git. Ojo: `.gitignore:233` ignora `gronestats/data/**/raw/`.

| Qué | Dónde | Contenido |
|---|---|---|
| Listado 2022-2024 | `Copa Libertadores/1_Matches_Played.xlsx` y `<año>/0_Matches.xlsx` | 155 partidos por año (2024: 154). Columnas `match_id, match_url, home(_id), away(_id), *_score, colors, tournament, round_number, season`. **Sin fecha, estadio ni penales** |
| Fases (nombres de SofaScore) | columna `tournament` | `Copa Libertadores, Qualification` (rondas 1-3, 30 partidos), `Group A`…`Group H` (12 cada uno, rondas 1-6), `Knockout stage` (28-29 partidos) |
| Códigos de ronda eliminatoria | `round_number` de `Knockout stage` | 2022: 8, 4, 2, 1 (16, 8, 4 y 1 partidos). **2023-2024: 5, 27, 28, 29**. El código cambia de una temporada a otra: hay que leer `roundInfo.name`/`slug`/`cupRoundType`, no el número |
| Jugadores por partido 2022-2024 | `<año>/Copa Libertadores, <fase>/<ronda>_Players.xlsx` (una hoja por `match_id`) | La misma «Player Stats» de Liga 1: minutos, goles, asistencias, nota, `id`, `teamId` |
| Alianza Lima 2025 | `Copa Libertadores/2025/Sofascore_<id>.xlsx` (8) | Libros completos de seis hojas: dos de fase previa contra Nacional, dos contra Boca y cuatro de grupo (Iquique, Libertad, São Paulo). **Faltan 2 de los 6 de grupo** |
| Partidos de clubes peruanos | cruce con `teams` del paquete de Liga 1 | 2022: 16 (Qualification 4, grupos F y H). 2023: 24 (Qualification 6, grupos D, G y H). 2024: 16 (Qualification 4, grupos A y D). **Ningún club peruano pasó de grupos de la Libertadores en 2022-2024** |
| Sudamericana | — | **Nada** |

---

## 2. Qué hay que averiguar de SofaScore y la sonda

### 2.1 Hipótesis por verificar (no se pueden saber sin red)

| # | Hipótesis | Por qué se cree | Qué la confirma |
|---|---|---|---|
| H1 | Libertadores = unique-tournament **384** | `ScraperFC.comps` y los datos de 2022-2024 bajados con él | `/unique-tournament/384/seasons` lista «Copa Libertadores 2026» |
| H2 | Sudamericana = unique-tournament **480** | Solo el `COMPS` del repo, que no se usa (`data_loader_unprep.py:26`) | `/unique-tournament/480/seasons` lista «Copa Sudamericana 2026» |
| H3 | Hay temporadas de 2022 a 2026 en las dos copas; 2027 aún no existe (empieza en febrero) | Calendario CONMEBOL | La lista de temporadas |
| H4 | Las fases son «torneos hijos» con nombre propio (`tournament.name` = «Copa Libertadores, Qualification», «…, Group A», «…, Knockout stage»); en la Sudamericana se espera algo como «First stage» o «Knockout round play-offs» | Los datos de la Libertadores 2022-2024 | `roundInfo` y `tournament.name` en una página del listado; `/season/{id}/rounds` |
| H5 | Las rondas previas se distinguen por `roundInfo.round` 1, 2 y 3 dentro de «Qualification» (¿con `name`/`slug` «Qualification round 1»?) y no tienen `cupRoundType` | 30 partidos en las rondas 1-3 (3+8+4 llaves de ida y vuelta) | `/rounds` |
| H6 | El equipo trae su país (`homeTeam.country.alpha2` = «PE») | Lo traen las alineaciones (columna `country` en «Player Stats»); en el equipo no se ha visto | Una página del listado |
| H7 | La ida y la vuelta comparten `customId` | Así es en la URL del partido (`match_url` con `customId` igual en las dos piernas) | El listado |
| H8 | En la eliminatoria el marcador `display` incluye la prórroga y `penalties` trae la tanda; sin gol de visitante (CONMEBOL lo eliminó en 2022) | `_scores` ya resuelve Liga 2 y 3 con penales | Una llave definida por penales en el listado |
| H9 | Los partidos de la Sudamericana y de las fases previas traen el detalle de seis hojas | Ya confirmado para las fases previas de la **Libertadores** 2025 (libros de Alianza ante Nacional y Boca); sin confirmar para la Sudamericana | Un `details` de un partido de un club peruano en la Sudamericana (T4) |
| H10 | `events/last/{p}` devuelve todos los jugados (unos 6 páginas de 30 por edición) y `events/next/{p}` los por jugar | `list_season_events` funciona así con Liga 1, 2 y 3 | El listado |

### 2.2 La sonda (la lanza Alvaro; 6 GET de solo lectura, ≈15 s)

Usa el transporte y la protección que ya existen. Guarda las respuestas en `gronestats/data/continental/raw/sonda/`, que **git ignora** (`.gitignore:233`). Si hay que recortar, con `PASO=1` solo pide las dos listas de temporadas (2 GET).

```bash
cd "C:/Users/Alvaro/Proyectos/Proyecto Gronestats/GroneStatz"
PASO=2 py -3.11 - <<'EOF'
import json, os, pathlib
os.environ.setdefault("GRONESTATS_SOFASCORE_ATTEMPTS", "2")
os.environ["GRONESTATS_SOFASCORE_MIN_INTERVAL"] = "1.5"
from gronestats.processing import sofascore_session
from gronestats.processing.sofascore_batches import BlockGuard
from gronestats.processing.sofascore_team_ids import select_seasons
API = "https://api.sofascore.com/api/v1"
out = pathlib.Path("gronestats/data/continental/raw/sonda"); out.mkdir(parents=True, exist_ok=True)
guard = BlockGuard(sofascore_session.get_json)
def get(name, url):
    data = guard(url)
    (out / f"{name}.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    if guard.tripped:
        raise SystemExit(f"bloqueo: {guard.reason} (no se pide nada más)")
    return data
for slug, tid in (("libertadores", 384), ("sudamericana", 480)):
    seasons = get(f"{slug}_seasons", f"{API}/unique-tournament/{tid}/seasons")
    ids = select_seasons(seasons.get("seasons") or [], years={2022, 2023, 2024, 2025, 2026, 2027})
    print(slug, tid, "temporadas:", ids)
    if os.environ.get("PASO") == "2" and 2026 in ids:
        get(f"{slug}_2026_rounds", f"{API}/unique-tournament/{tid}/season/{ids[2026]}/rounds")
        get(f"{slug}_2026_events_last0", f"{API}/unique-tournament/{tid}/season/{ids[2026]}/events/last/0")
print("llamadas:", guard.calls)
EOF
```

**Qué lee Claude después, sin red** (lo deja escrito en `docs/recursos-dashboard/continental-sofascore.md`): los `season_id` de 2022-2026 (H1-H3); las rondas con `round`, `name`, `slug` y `prefix` (H4-H5); de una página del listado, `tournament.name`, `roundInfo`, `homeTeam.country`, `customId`, `status`, `homeScore` y `venue` (H6-H8, H10). Si el 480 no es la Sudamericana, el paso siguiente es una sola llamada más: `/category/<id de la categoría de la 384>/unique-tournaments` (la misma técnica que `discover_tournaments`, `sofascore_team_ids.py:45-60`).

H9 (detalle de la Sudamericana) no se prueba en la sonda: se confirma con el primer partido de la tanda T4 (`--limit 1`).

---

## 3. Alcance de datos, volumen y tandas

### 3.1 Volumen por edición (estimado; se ajusta con la sonda)

- **Libertadores:** 155 partidos por año (medido en 2022-2024: 30 de fases previas, 96 de grupos y 29 de eliminatorias). Partidos de clubes peruanos: 16-24 por año (medido).
- **Sudamericana:** unos 155-160 (hipótesis: 16 de primera fase, 96 de grupos, 16 de play-offs y 29 de eliminatorias). Partidos de clubes peruanos: **estimación de 8-30 por año**. Peruanos llegan por dos vías: Perú 5-8, que en la primera fase se cruzan entre ellos, y los terceros de grupo de la Libertadores, que caen a los play-offs. Desconocido hasta la sonda.
- **Total de partidos con un club peruano:** unos 25-50 por año y unos 150-230 en 2022-2026.

### 3.2 Llamadas y tiempo, con el ritmo actual (§1.1)

| Opción | Llamadas por año (las dos copas) | Tiempo por año | 2022-2026 |
|---|---|---|---|
| Listado completo (temporadas, rondas, `events/last`) | ≈20 | <1 min | ≈100 llamadas |
| Detalle sin mapas de calor (`details` + `incidents` + `lineups`): **solo partidos peruanos** (≈40) | ≈360 | ≈7 min | ≈35 min |
| Mapas de calor, solo partidos peruanos | ≈1.650 | ≈27 min | ≈2,3 h |
| Detalle sin mapas de calor, **torneo completo** (≈310) | ≈2.800 | ≈55 min | ≈4,5 h |
| Mapas de calor, torneo completo | ≈12.700 | ≈3,5 h | ≈17 h |

**Qué se recorta en copas:** los mapas de calor (como hoy, con `GRONESTATS_SKIP_HEATMAPS=1` y la ejecución aparte `heatmaps`, `data_loader_unprep.py:339-344`). Más adelante, solo para los partidos peruanos y solo si la ficha del jugador los va a usar («Dónde jugó»). No se recorta: `details`, que da jugadores, tiros, impulso y posiciones con 7 llamadas, ni `incidents`/`lineups`, que dan el minuto exacto de los cambios por 1 llamada cada uno.

### 3.3 Orden de descarga (tandas que lanza Alvaro; todas son reanudables)

1. **Sonda** (§2.2).
2. **Listados completos 2026 y 2025** de las dos copas (≈40 llamadas).
3. **Detalle de los partidos peruanos de 2026 y 2025**, en tandas de 5 con pausa de 20 s (≈15 min en total). Antes, el primer partido de la Sudamericana solo, con `--limit 1` (H9).
4. Listados y detalle peruano de **2024, 2023 y 2022**. En 2022-2024 de la Libertadores, las estadísticas por jugador **ya están en el repo** (§1.4) y solo faltan fecha, estadio, penales, tiros e impulso: decidir si se re-baja (D6).
5. Opcional: mapas de calor de los partidos peruanos y detalle de partidos sin peruanos (D1).

---

## 4. Modelo de datos y publicación

### 4.1 Dónde viven los datos crudos

`gronestats/data/<Copa Libertadores|Copa Sudamericana>/<año>/`:
- `sofascore/events.parquet`: el listado completo, `EVENT_COLUMNS` más `stage`, `group`, `round_slug`, `custom_id`, `home_country`, `away_country`.
- `sofascore/rounds.json`.
- `sofascore/{incidents,lineups}.jsonl` y `sofascore/scrape_ledger.jsonl`.
- `raw/details/xlsx/Sofascore_<id>.xlsx`: el mismo formato de Liga 1, así que `load_player_rows`, los lectores de tiros y el de impulso valen tal cual.

Los 8 libros de Alianza 2025 se **copian** (no se mueven) a esa ruta, sin red. `PipelinePaths` (`pipeline.py:102-140`) ya admite otra `league`, pero las copas no necesitan staging, curated ni warehouse: el constructor lee los libros directamente.

### 4.2 Paquete: tablas nuevas en el de Liga 1 (recomendado, D2)

Razón: los ids de jugador y de equipo son los mismos que los de Liga 1, la ficha del jugador y la del club viven en ese paquete, y unir dentro de un mismo DuckDB es una consulta SQL. Regla dura: **ningún partido de copa entra en `matches`, `final_matches`, `player_match`, `shot_events`, `player_season`, `teams` ni `players`**, para no tocar tablas de posiciones, percentiles, `title_odds`, `team_match`, `PLAYER_MATCHES`, ni las listas de equipos y jugadores. Todo va en tablas `cup_*`. Esquema **1.28.0**: solo añade, pero la API abre todas las tablas del esquema, así que **hay que reconstruir antes de reiniciar la API**.

| Tabla | Clave | Columnas (propuesta) |
|---|---|---|
| `cup_editions` | `competition, season` | `competition` (`libertadores`/`sudamericana`), `season`, `name`, `n_matches`, `n_matches_detail`, `n_peru_clubs`, `champion_id`, `status` (en curso/terminada), `data_as_of` |
| `cup_stages` | `competition, season, stage` | `stage` (`q1`, `q2`, `q3`, `primera-fase`, `grupos`, `playoffs`, `octavos`, `cuartos`, `semifinal`, `final`), `name` (en español), `ordinal`, `kind` (`previa`/`grupos`/`eliminatoria`), `legs` (1 o 2) |
| `cup_matches` | `match_id` | `competition, season, stage, group_key, leg, tie_key, date, status, home_id, away_id, home_score, away_score, home_pens, away_pens, estadio, ciudad, has_detail, peru_involved`. `match_id` es el id de SofaScore, que no choca con los de Liga 1 (la validación lo exige) |
| `cup_ties` | `competition, season, stage, tie_key` | `team_a, team_b, agg_a, agg_b, pens_a, pens_b, winner_id, decided_by` (`global`/`penales`/`partido único`) |
| `cup_group_standings` | `competition, season, group_key, team_id` | `pos, pj, pg, pe, pp, gf, gc, dg, pts` (calculada; no se baja) |
| `cup_club_runs` | `competition, season, team_id` | Solo clubes peruanos: `entry_stage, exit_stage, outcome` (`eliminado`/`pasa a Sudamericana`/`campeón`/`en curso`), `pj, pg, pe, pp, gf, gc`, `next_competition` |
| `cup_teams` | `team_id` | Rivales extranjeros y peruanos: `name, short_name, country_code, is_peru, color`. Los peruanos repiten el `team_id` de `teams` |
| `cup_players` | `player_id` | Solo jugadores que no están en `players` (rivales y juveniles que solo jugaron la copa): `name, short_name, position, team_id` |
| `cup_player_match` | `match_id, player_id` | `competition, season, team_id, position, minutesplayed, goals, assists, yellowcards, redcards, saves, rating` (los dos equipos del partido con detalle) |
| `cup_shot_events` | `match_id, shot_id` | Las columnas de `shot_events` (para el mapa de tiros del jugador con filtro por competición) |
| `cup_match_momentum`, `cup_average_positions`, `cup_player_stints` | como sus pares de Liga 1 | Se dejan para la segunda entrega |

**Vínculo de jugadores entre competiciones:** por `player_id`, que ya es el mismo (§ resumen, medido). No hay tabla de alias. Un jugador de copa sin fila en `players` va a `cup_players` y su página muestra solo la copa. **Cruce de clubes peruanos:**
1. `team_id` ∈ ids conocidos de Perú: `teams` de Liga 1, `teams.team_id` del paquete de competiciones (`competitions_schema.py:20`, 78), `club_registry` y `club_identidad.csv`.
2. Si `country.alpha2 == "PE"` (H6) pero el id no está entre los conocidos, el partido va a revisión: **nunca se acepta solo**.
3. El nombre solo se usa para avisar, con `norm_team` (`scrapers/dechalaca/mapping.py:17`) e igualdad exacta. No se baja el umbral de coincidencia (lección de `minutos-entrada-salida-partidos`).

Prueba que fija esto: los 16, 24 y 16 partidos peruanos de 2022-2024 (§1.4) salen identificados por `team_id`.

### 4.3 Reglas de validación (`validate`, falla cerrado)

- Los `match_id` de `cup_matches` no cruzan con `matches` ni con `final_matches`.
- Cada llave de dos piernas tiene sus dos partidos (o un hueco declarado en `known_gaps` con `kind = cup`). `winner_id` cuadra con el global y la tanda.
- Cada grupo tiene 4 equipos y 12 partidos jugados, salvo en la edición en curso.
- Cada club peruano tiene una sola eliminación por competición y temporada, y el «pasa a Sudamericana» aparece como entrada en la Sudamericana de ese año.
- Los goles de `cup_player_match` del lado peruano igualan el marcador, contando los autogoles de los incidentes. Si no cuadran, se avisa y no se publica el partido como «con detalle».
- Un partido con un equipo peruano por id y sin detalle bloquea, salvo que esté declarado.
- El tipo y la nulidad, como en `_typed` (`build.py:75-81`).

### 4.4 Orden de despliegue

1. Alvaro baja (§3.3).
2. `py -3.11 -m gronestats.web_bundle.build`: nuevo release 1.28.0.
3. Validar.
4. **Reiniciar la API** (carga el release al arrancar).
5. Web.

Volver atrás es apuntar `current` a un release 1.25.0 **con el código anterior**.

---

## 5. Experiencia en la web

**Qué ver y dónde** (propuesta, con las rutas que existen hoy):
- **Página del club** (`web/app/equipos/[slug]`), sección nueva «Copas internacionales». Muestra, por año, el camino del club como una tira de rondas, por ejemplo «Fase 2 → Fase 3 → Grupo D (3.º) → Play-offs Sudamericana». Cada llave lleva ida, vuelta, global y penales; la fila de grupo lleva su tabla. Enlaza a cada partido.
- **Página del torneo** `/copa-libertadores/<año>` y `/copa-sudamericana/<año>`. La primera vista es «Clubes peruanos»: sus caminos uno debajo del otro. Debajo, las fases completas: llaves de las previas, grupos con los peruanos resaltados y el cuadro desde octavos. Pestañas de año como en las ligas (`web/lib/nav.ts:57`, `seasonTabs`). 2027 aparece como vista previa con los clasificados por Perú, sin partidos, hasta que exista la temporada (H3).
- **Página del partido de copa**: reutiliza la ficha de Liga 1 (marcador, tiros, alineaciones) leyendo las tablas `cup_*`. Ruta `/copa-<x>/<año>/partidos/<match_id>`.
- **Página del jugador** (`web/app/jugadores/[slug]/page.tsx`): la tabla «Por temporada» (`:294-335`) gana una fila por competición del año (Liga 1, Libertadores, Sudamericana) y una fila **«Año completo»** con la suma de minutos, partidos, goles, asistencias y tarjetas. El resumen de arriba (`:159`) puede alternar «Liga» o «Todas las competiciones». El mapa de tiros (`:271`) gana un filtro de competición.
- **Encabezado:** una entrada «Copas» junto a Liga 1, 2 y 3. Ningún texto nombra la fuente: las guardas de `scripts/check_links.py:54-57` (`SOURCE_ANY_PAGE`) se extienden a las rutas `/copa-*` (nueva `KINDS`). «Copa Libertadores» y «CONMEBOL» son nombres de competición, no de fuente.

**Cómo encaja con la regla de 7da9307.** Hoy `player_season` cuenta liga más fase final (`jugadores-incluyen-fase-final`; `schema.py:119-122`) porque **es la misma competición**: un gol de semifinal es un gol de la temporada de liga. Una copa es otra competición, con otro nivel de rival. Si se sumara a `player_season`, se mezclarían los percentiles, los «parecidos», los líderes de la liga y los goles por 90 contra rivales de otro nivel. Recomendación: **`player_season` no cambia** y la suma del año completo se hace aparte, con el desglose visible.

### Decisiones que necesita Alvaro

| # | Decisión | Opciones | Recomendación |
|---|---|---|---|
| D1 | Qué se descarga | (a) listado completo de las dos copas y detalle solo de los partidos peruanos; (b) todo con detalle; (c) solo partidos peruanos, también el listado | **(a)**: el listado completo cuesta ≈20 llamadas por año y da cuadros y grupos enteros; el detalle completo multiplica el tiempo por 8 (§3.2) para jugadores que no son del foco |
| D2 | Dónde se publica | (a) tablas `cup_*` en el paquete de Liga 1 (esquema 1.28.0); (b) un paquete aparte `continental` con su propio puntero; (c) dentro del paquete de competiciones | **(a)**: mismos ids y uniones en un solo DuckDB. (b) es más aislado, pero la ficha del jugador tendría que unir dos releases. (c) mezcla claves de DeChalaca con ids de SofaScore |
| D3 | ¿Los minutos y goles de copa suman a los de liga? | (a) no: `player_season` sigue siendo liga más fase final y se añade «Año completo» con desglose; (b) sí, todo en `player_season`; (c) copa solo en su propia sección, sin suma | **(a)** |
| D4 | Años | (a) 2022-2026, como Liga 1; (b) solo 2025-2026; (c) desde 2020 | **(a)**, empezando por 2026 y 2025. Antes de 2022 no hay Liga 1 en el paquete con la que unir |
| D5 | Mapas de calor en copas | (a) no en la primera entrega; (b) solo en partidos peruanos; (c) todos | **(a)**, y después (b) si la ficha los usa |
| D6 | Libertadores 2022-2024 ya en el repo | (a) re-bajar el detalle de los partidos peruanos (≈56 partidos, ≈10 min) para tener fecha, estadio, tiros e impulso; (b) usar solo los libros antiguos (sin fecha ni tiros) | **(a)**. Los libros antiguos quedan como control cruzado de minutos y goles |
| D7 | Rivales extranjeros | (a) solo nombre y escudo, con estadísticas en la ficha del partido; (b) página propia del rival | **(a)** |
| D8 | Escudos de rivales | (a) bajarlos con `sofascore_team_crests` (lo lanza Alvaro, ≈60-90 escudos por año); (b) monograma de color | **(a)** solo para los rivales de peruanos y (b) para el resto |

---

## 6. Riesgos y supuestos

- **Bloqueos y términos de uso de SofaScore.** Hoy da 403 a clientes automatizados. El transporte funciona con una sesión visible lanzada por Alvaro, y `BlockGuard` corta sin dejar datos a medias. No se aumenta el ritmo: los mismos `--batch-size`/`--pause` de Liga 1. Sus términos no se revisaron en este análisis. Publicar datos derivados sin nombrar la fuente es la práctica actual del proyecto para Liga 1; si Alvaro quiere certeza legal, es una revisión aparte.
- **Fases previas con menos datos.** Para la Libertadores 2025 la duda está resuelta (libros completos). Para la Sudamericana y para años anteriores no se sabe (H9). Un partido sin detalle se publica con su marcador y queda declarado como hueco, sin cifras inventadas.
- **El formato cambia por temporada.** Los códigos de ronda ya cambiaron entre 2022 y 2023 (§1.4) y la primera fase de la Sudamericana cambió de forma desde 2023 (hipótesis). Las fases se mapean con un CSV revisado a mano (`continental_fases.csv`: competición, año, `tournament_name`, `round`, `slug` → `stage`), igual que `sofascore_fases.csv` en Liga 2 y 3. **Nada se infiere por número de ronda.**
- **Calendario.** Las fases previas empiezan a inicios de febrero, antes que la Liga 1, y la final es en noviembre. La temporada es el año natural, la misma clave `season` que Liga 1. Para los partidos por jugar, `sofascore_upcoming` necesita `events/next` de las copas (T9).
- **Un club cambia de competición a mitad de año** (tercero de grupo de la Libertadores → play-offs de la Sudamericana). `cup_club_runs.next_competition` lo une; la validación lo exige.
- **Resultados administrativos** (walkover, partido suspendido). Se aplica la regla vigente (`adjudicaciones-y-aplazados-regla`): última adjudicación legal, con motivo investigado en prensa o CONMEBOL; sin datos = aplazado.
- **Identidad.** Si un club peruano cambia de id en SofaScore (refundación, como UCV Moquegua → Deportivo Moquegua en `club_identidad.csv`), entra por `club_identidad.csv`, no por nombre.
- **Lo que no se sabe sin la sonda:** ids de la Sudamericana y de las temporadas, nombres y slugs de las rondas, si el equipo trae país, si hay `customId` común por llave, cómo se marca la prórroga y cuántas páginas tiene el listado (H1-H10).

---

## 7. Tareas (en este orden; cada una termina con sus pruebas y un commit)

- [ ] **T0. Sonda (Alvaro, pequeño).** Correr §2.2. Después Claude escribe `docs/recursos-dashboard/continental-sofascore.md` con los ids, rondas y campos confirmados, y marca H1-H8 y H10 como verificadas o refutadas. *Acepta:* los 6 JSON guardados, 0 bloqueos y una tabla de `season_id` 2022-2026 por copa.
- [ ] **T1. Identidad de clubes peruanos (Claude, sin red, pequeño-mediano).** `gronestats/analysis/continental_identity.py` (o un módulo de `processing`): conjunto de `team_id` peruanos desde los paquetes y CSV (§4.2), con la regla de revisión por país y los avisos por nombre exacto. *Acepta:* prueba con los listados de 2022-2024 del repo (16, 24 y 16 partidos peruanos; 0 falsos con el umbral exacto) y prueba de que un id con país PE no conocido va a revisión y no se acepta.
- [ ] **T2. Ingesta continental (Claude, mediano).** `gronestats/processing/sofascore_continental.py`, hermano de `sofascore_results.py`, que reutiliza `BlockGuard`, `Ledger`, `run_batches`, `list_season_events`, `select_seasons`, `_scores`, `parse_squads` y `make_incidents_processor`, y el `make_details_processor` de los libros con un maestro sintético (`match_id`, `match_url` desde `slug` y `customId`). Opciones: `--competition libertadores=384|sudamericana=480`, `--year`, `--scope peru|all`, `--modes listing,details,incidents,lineups`, `--limit`, `--dry-run`. Sin `ScraperFC.comps` y sin `fetch_matches`. *Acepta:* pruebas con transporte inyectado (como `sofascore_results.main(transport=…)`): paginación, bloqueo a mitad que no escribe nada, reanudación por el libro y alcance `peru` que pide solo los partidos con id peruano. `--dry-run` imprime las URL.
- [ ] **T3. Legado sin red (Claude, pequeño).** Copiar los 8 libros de Alianza 2025 a `Copa Libertadores/2025/raw/details/xlsx/`. Escribir un lector de los libros por grupo de 2022-2024 (hoja = `match_id`) que sirva solo como **control cruzado** de minutos y goles (D6). *Acepta:* los 8 libros pasan `find_required_sheet_gaps` y el lector da los mismos goles que el listado.
- [ ] **T4. Tandas de descarga (Alvaro).** Listado 2026 y 2025 de las dos copas, después 1 partido peruano de la Sudamericana (`--limit 1`, H9), después el detalle de todos los peruanos 2026 y 2025, y por último 2024-2022 (§3.3). *Acepta:* el resumen de cada corrida con 0 bloqueos; los `vacio` quedan declarados.
- [ ] **T5. Mapa de fases (Claude, pequeño).** `docs/recursos-dashboard/datos-de-apoyo/continental_fases.csv` con evidencia por fila; aviso de toda combinación sin mapear. *Acepta:* 0 partidos sin fase en 2022-2026.
- [ ] **T6. Constructor y esquema 1.28.0 (Claude, mediano-grande).** `gronestats/web_bundle/cups_build.py` con las tablas de §4.2 (llaves, grupos y caminos calculados), integrado en `build_web_bundle` y validado con §4.3. *Acepta:* pruebas de fixture para una llave por penales, una llave sin vuelta (hueco declarado), un club que cae de la Libertadores a la Sudamericana y `match_id` disjuntos; con datos reales, el camino de Alianza Lima 2025 (fase 2 ante Nacional, fase 3 ante Boca, grupo con Iquique, Libertad y São Paulo). **`matches`, `player_season` y `player_match` no cambian** (prueba de no regresión sobre el release actual).
- [ ] **T7. API (Claude, mediano).** `/v1/cups`, `/v1/cups/{competition}/{season}` (fases, cuadro y peruanos), `/v1/cups/matches/{id}`, `/v1/teams/{id}/cups` (caminos) y `/v1/players/{id}/competitions` (año por competición y «Año completo»). *Acepta:* pruebas de consulta; `PLAYER_MATCHES` intacta.
- [ ] **T8. Web (Claude, grande).** Rutas `/copa-libertadores/[año]` y `/copa-sudamericana/[año]` (con su partido), la sección de copas del club y las filas por competición del jugador; extender `check_links.py` a `/copa-*`. *Acepta:* `check_links` sin nombres de fuente; medidas del DOM a 1280 px en claro y oscuro. **Móvil pendiente de la fase final.**
- [ ] **T9. Partidos por jugar (Claude más Alvaro, pequeño).** Copas en `sofascore_upcoming` (`events/next`) para fechas de llaves y la vista previa de 2027.
- [ ] **T10. Crítico en frío (otro agente).** Revisa el release y la web contra una rúbrica escrita antes de T6: el camino de cada club peruano coincide con lo publicado por CONMEBOL o la prensa (no SofaScore) en 2025 y 2026, no hay ningún nombre de fuente en la web y no se modificó ningún total de liga.

**Paralelización.** T1, T3 y T5 son independientes y van en paralelo (archivos distintos) mientras Alvaro corre T0 y T4. T6 necesita T1, T5 y los datos de T4. T7 (API) y T8 (web) van en paralelo una vez fijado el contrato de T6. Ningún agente construye ni reinicia servidores: Claude integra y verifica al final. Tamaño total: **grande** (función nueva y contrato entre módulos), así que lleva suite completa al cerrar T6-T8 y un crítico en frío.

## Qué no se sabe todavía

- H1-H10 (§2.1): todo lo que depende de la respuesta de SofaScore.
- Cuántos partidos peruanos tiene la Sudamericana por año (la estimación de 8-30 es amplia).
- Si la Sudamericana y las previas de años anteriores traen detalle completo.
- Los términos de uso de SofaScore para datos derivados (no revisados).

## Fuentes consultadas

- **Código:** `gronestats/processing/{sofascore_session,sofascore_batches,sofascore_results,sofascore_team_ids,sofascore_upcoming,data_loader_unprep,pipeline}.py`; `gronestats/web_bundle/{schema,competitions_schema,build}.py`; `gronestats/api/{queries,store}.py`; `gronestats/analysis/title_race.py`; `scripts/check_links.py`; `web/app/jugadores/[slug]/page.tsx`; `web/lib/nav.ts`; `.gitignore`.
- **Código instalado de ScraperFC** (`site-packages/ScraperFC/sofascore.py`: `comps`, `get_valid_seasons`, `get_match_dicts`, `scrape_heatmaps`), leído como documentación, no ejecutado.
- **Datos locales, solo lectura:** `gronestats/data/Copa Libertadores/` (listados 2022-2024, libros de 2025); paquete de Liga 1 `web/current` (`teams`, `players`, `player_match`, `matches`, `final_matches`); libros de registro de Liga 1, 2 y 3 (costo por partido).
- **Notas del proyecto:** `fuentes-calendario-partidos`, `sofascore-results-liga2-3`, `jugadores-incluyen-fase-final`, `minutos-entrada-salida-partidos`, `adjudicaciones-y-aplazados-regla`, `fantasy-liga1-estado` y la skill `update-matchday`.
- `football-docs` no documenta SofaScore (la búsqueda de rondas y `cupRoundType` no dio resultados).
- **No se hizo ninguna petición de red** a SofaScore ni a otro sitio.
