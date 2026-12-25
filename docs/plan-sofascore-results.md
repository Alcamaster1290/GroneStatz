# Plan: resultados de Liga 2 y Liga 3 desde SofaScore (`sofascore_results`)

Escrito el 2026-12-06. Pide Alvaro: SofaScore publica los resultados antes que DeChalaca (la vuelta de la semifinal de Liga 1 y el último partido de las definiciones de Liga 2 ya estaban en SofaScore y no en DeChalaca). Hoy SofaScore solo alimenta Liga 1 (ScraperFC conoce solo el torneo 406) y el calendario de Liga 2 y 3 (`sofascore_upcoming`, sin marcador).

Restricción permanente: **Claude no descarga de sofascore.com ni de dechalaca.com**. Lo lanza Alvaro (Chrome visible, `sofascore_session`). Todo lo que construye Claude se prueba con un transporte simulado, nunca con red.

## Partes

| Parte | Qué | Archivos |
|---|---|---|
| A | Ingesta: `gronestats/processing/sofascore_results.py` | `gronestats/processing/sofascore_results.py`, `tests/test_sofascore_results.py` |
| B | Integración: partidos que SofaScore trae y DeChalaca aún no, dentro del cargador de competiciones | `gronestats/web_bundle/competitions_sofascore.py`, `tests/test_competitions_sofascore.py`, una llamada en `assemble_competitions` de `competitions_build.py`, `docs/recursos-dashboard/datos-de-apoyo/sofascore_fases.csv` |

A y B solo comparten el **contrato de archivos** de abajo. B no importa código de A.

## Contrato de salida (A escribe, B lee)

Carpeta por liga y temporada: `gronestats/data/<Liga 2 Peru|Liga 3 Peru>/<temporada>/sofascore/`.

### `events.parquet` (una fila por evento de la temporada, escritura atómica)
| columna | tipo | notas |
|---|---|---|
| `source_match_id` | Int64 | id del evento en SofaScore |
| `kickoff_utc` | string | ISO 8601 con zona, `2026-12-06T16:00:00+00:00` |
| `status` | string | `finished`, `notstarted`, `inprogress`, `canceled`, `postponed`, ... tal cual `status.type` |
| `home_id`, `away_id` | Int64 | ids de equipo de SofaScore |
| `home_name`, `away_name` | string | |
| `home_score`, `away_score` | Int64 | marcador al terminar el juego, tiempo extra incluido y **sin penales**; nulo si no empezó |
| `home_pens`, `away_pens` | Int64 | goles de la tanda de penales; nulo si no hubo tanda |
| `round` | Int64 | |
| `round_name` | string | como `sofascore_upcoming.round_name` (Final, Semifinal, `roundInfo.name`...) |
| `tournament_name` | string | p. ej. `Liga 2, Playoffs` |
| `venue` | string | |
| `fetched_at` | string | ISO UTC |

Regla de marcador: en SofaScore `homeScore.current` puede traer los penales sumados (verificado en Liga 1: «marcador con los penales sumados (7-8)»). Si hay `penalties`, `home_score = current - penalties` y `home_pens = penalties`; si no, `home_score = current`.

### `incidents.jsonl` (una línea por partido terminado)
`{"match_id": <int>, "incidents": [<salida de sofascore_batches.parse_incidents>]}`: tipos `card`, `substitution`, `goal` con `type, class, minute, added_time, is_home, player_id, player_name, player_in_id, player_out_id, assist_id`.

### `lineups.jsonl` (una línea por partido terminado; **plantilla completa**, no solo titulares)
```
{"match_id": <int>, "confirmed": <bool>,
 "home": {"team_id": <int|null>, "formation": <str|null>, "players": [
    {"player_id": <int>, "name": <str>, "short_name": <str|null>, "position": <str|null>, "shirt": <int|null>,
     "substitute": <bool>, "minutes_played": <int|null>} ]},
 "away": { ...igual... }}
```
`minutes_played` sale de `statistics.minutesPlayed` si existe; si no, nulo (B deriva los minutos con los cambios y las rojas de `incidents.jsonl`).

### `scrape_ledger.jsonl`
Líneas del `Ledger` de `sofascore_batches` con `mode` `incidents` o `lineups`, `match_id`, `status` (`ok`, `vacio`, `error`, `bloqueado`...). Es lo que hace reanudable la ingesta.

## CLI de A

```
py -3.11 -m gronestats.processing.sofascore_results --tournament liga-2=10297 --tournament liga-3=29030 --year 2026
    [--since AAAA-MM-DD]   # solo pide incidentes y alineaciones de partidos desde esa fecha (el listado se baja siempre entero)
    [--limit N] [--batch-size N] [--pause S] [--min-interval S] [--retry-empty] [--dry-run]
```
1. `/unique-tournament/{id}/seasons` → temporada del año (`sofascore_team_ids.select_seasons`).
2. `events/last/{página}` hasta agotar (`sofascore_batches.list_season_events`) → `events.parquet` (reemplaza el de esa liga y temporada).
3. Para cada evento `finished` (y desde `--since`) sin `ok` en el ledger: `/event/{id}/incidents` y `/event/{id}/lineups` por `run_batches`, con parada ante bloqueo (`BlockGuard`).
4. Un bloqueo no escribe nada a medias; un 404 es dato ausente (`vacio`). Resumen final por liga: eventos, terminados, con incidentes, con alineaciones, pendientes.

Reutiliza (importa, no copia) de `sofascore_batches`: `BlockGuard`, `ScrapeBlocked`, `Ledger`, `run_batches`, `list_season_events`, `JsonlStore`, `parse_incidents`, `error_code`; de `sofascore_team_ids`: `select_seasons`; de `sofascore_upcoming`: `kickoff_iso`, `round_name`, `write_atomic`.

## Integración (B)

Entrada: el contrato de arriba, `gronestats/images/sofascore_team_ids.csv` (`club_key, team_id, club, sofascore_name, liga`) y las fuentes curadas de DeChalaca.

- Para cada (liga, temporada) con carpeta `sofascore/`: los eventos `finished` cuyo cruce club-local, club-visitante y fecha (en hora de Lima) **no está** en `Source.matches` de DeChalaca (misma `match_key`, tolerando ±1 día) se agregan como partido nuevo con goles, tarjetas y alineaciones en las mismas tablas y columnas que trae DeChalaca. DeChalaca manda si el partido ya está; si el marcador difiere, aviso.
- `fase` de cada partido nuevo: `sofascore_fases.csv` (`liga,season,tournament_name,round_name,fase`; `round_name` vacío = cualquiera). Sin fila que cruce → el partido no se agrega y se avisa con la pareja `tournament_name, round_name`.
- Sin carpeta `sofascore/`, el cargador se comporta exactamente igual que hoy.
- Los partidos agregados no tienen técnico: no deben romper el modo estricto del build (quedan como `known_gaps` esperados o avisos).

## Criterios de aceptación

- Pruebas con transporte simulado: paginación, marcador con penales, 404 como `vacio`, bloqueo que corta, reanudación (el ledger evita repetir), `--since`, escritura atómica.
- Cargador: un partido de SofaScore ausente en DeChalaca entra con marcador, goles, tarjetas y alineaciones; uno ya presente no se duplica; fase sin mapear se avisa; el build de las 13 tablas no cambia sin carpeta `sofascore/`.
- Suite completa en verde y release de competiciones reconstruible.
