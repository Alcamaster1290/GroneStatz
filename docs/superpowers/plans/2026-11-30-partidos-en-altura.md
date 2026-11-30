# Partidos en altura: filtro y página «Altura»

## Contexto
Alvaro quiere ver el rendimiento según la altitud de la sede, a partir de un ranking de la Liga 1 2026 («clubes de altura con más % de puntos en el llano»). Diseño aprobado y subido: `docs/superpowers/specs/2026-11-30-partidos-en-altura-design.md` (2e74f99). Decisiones ya tomadas: «llano» y «altura» por **altitud real de la sede**; filtro en la tabla de liga y en Partidos **más** una página `/altura`.

Hallazgos de la exploración (reutilizar, no reinventar):
- `venues.altitud_msnm` ya está en el bundle (33 sedes; solo 2 partidos de 2026 sin altitud). Se une por `estadio`+`ciudad`, igual que `team_matches` (`queries.py:414`) y `match_detail` (`queries.py:520`). **No hay cambio de esquema ni rebuild del bundle** (sigue en 1.8.0).
- `league_table` (`queries.py:337`) y `matches_catalog` (`queries.py:219`) ya filtran por condición local/visita; el filtro de altura se suma a eso.
- Web: `leagueParams`/`LeagueView` en `web/components/LeagueTable.tsx:40-57`, `Pills` en `web/app/liga/[season]/[tournament]/page.tsx`, `parseMatchView`/`matchParams` en `web/lib/matches.ts`, `MatchFilters.tsx`, `web/app/partidos/page.tsx`.
- Patrón de módulo analítico puro con tests: `gronestats/analysis/teammates.py`.
- Fixture de pruebas: `tests/fixtures/web_inputs.py` (altitud = 100 × id de equipo → 100/200/300/400 m; el equipo 4 nunca es local). Las pruebas de API **fijan los cortes con `monkeypatch`** (p. ej. llano < 250, altura ≥ 300) para no tocar el fixture compartido.

## Enfoque
Cinco commits, uno a uno y probando cada uno (regla del proyecto); empuje a `feat/web-v1` sin merge. Antes del primero: copiar este plan a `docs/superpowers/plans/2026-11-30-partidos-en-altura.md` y subirlo.

### Commit 1 · API: clasificación y parámetro `altura`
- Nuevo `gronestats/analysis/altitude.py` (puro, sin I/O): constantes `LLANO_MAX_M = 1500`, `ALTURA_MIN_M = 2000`; `band(metros) -> "llano" | "altura" | "media" | None` (None si no hay dato); `club_class(sede_habitual)`; `points_pct(g, e, p)` y `round_pct` (mitades hacia arriba: 12,5 → 13).
- `queries.py`: helper `_matches_with_altitude(release, season)` (join a `venues`) y `_club_bases(...)` (mediana de la altitud de local, como `base_altitude_m`).
- `league_table(..., altitude="todas")`: carga la altitud en `played`, filtra por banda; con `altura` ≠ todas los resultados se calculan desde `matches` (sin sanciones, como local/visita): la rama `condition == "general"` pasa a `condition == "general" and altitude == "todas"`; la nota al pie se amplía y avisa de partidos sin altitud.
- `matches_catalog(..., altitude="todas")` (parámetro al final, con valor por defecto): suma `LEFT JOIN venues`, máscara por banda y devuelve `altitude_m` en cada fila.
- `app.py`: `class Altitude(str, Enum)` (`todas|llano|altura`) y query param `altura` en ambas rutas.
- Pruebas: `tests/test_altitude.py` (bordes 1.499/1.500/1.999/2.000, nulos, redondeo) y casos nuevos en `tests/test_api.py` / `tests/test_api_matches.py` (altura combinada con condición, torneo y fecha; 422 con valor inválido).

### Commit 2 · API: `GET /v1/seasons/{season}/altitude?tournament=`
- `queries.altitude_report(release, season, tournament)` sobre `gronestats/analysis/altitude.py`:
  - `high_clubs`: clubes de altura (sede habitual ≥ 2.000 m) en el llano; `low_clubs`: clubes de llano (< 1.500 m) en la altura.
  - Por club: `played, wins, draws, losses, points, pct`, `home_pct` y `effect = home_pct − pct`, con «de local» = local por fixture **y** sede del mismo tipo que su sede habitual (así los «locales» de llano jugados en altura no cuentan como de local). Orden por `pct` descendente; sin partidos → no aparece.
  - `matches[]` por club (id, fecha, torneo, rival, local/visita, estadio, ciudad, altitud, marcador, resultado) para el detalle desplegable.
  - `unknown_matches` (sin altitud) y `cuts`.
- Ruta en `app.py` (`Tournament`, por defecto Acumulada).
- Pruebas `tests/test_api_altitude.py` (G-E-D, %, efecto, orden, club sin partidos, sin altitud, torneo, 404/422).
- Chequeo cruzado con el bundle real: Melgar 2G-4E-2D, 42 %; Cienciano 2G-0E-6D, 25 %; ADT 0G-3E-5D, 13 %. FC Cajamarca da 1G-3E-6D, 20 % (10 partidos), porque 2 partidos de «local» se jugaron en sedes de llano.

### Commit 3 · Web: filtro en tabla y Partidos
- `web/lib/altitude.ts` (+ `altitude.test.ts`): `ALTITUDES`, lectura de `altura=` (inválido → `todas`), `pctText` (redondeo mitad arriba), `effectText`, `ALTITUDE_CAUTION`.
- `LeagueView.altura` y `leagueParams` (omite el valor por defecto); `liga/[season]/[tournament]/page.tsx`: lee `altura`, lo pasa a la API (`altitude=`), píldoras «Altura de la sede» junto a «Condición», `keep` conserva el filtro al cambiar temporada/torneo.
- `MatchView.alt`, `parseMatchView`/`matchParams`, `MatchFilters` (select «Altura de la sede»), `partidos/page.tsx` (`altitude=` a la API). Actualizar `web/lib/matches.test.ts`.
- `web/lib/types.ts`: tipos de respuesta.

### Commit 4 · Web: página `/altura`
- `web/app/altura/page.tsx` (servidor): píldoras temporada y torneo; dos bloques («Clubes de altura en el llano», «Clubes de llano en la altura») con partidos, G-E-D, puntos, % y efecto; aviso de muestras chicas y de partidos sin altitud; sin veredictos de color.
- Detalle por club con `<details>`/`<summary>` nativo (sin JavaScript, sin componente cliente) y enlaces con `matchHref`.
- Enlace «Partidos en altura» en el `nav` de la página de liga.

### Commit 5 · Documentación y humo
- `docs/recursos-dashboard/partidos-en-altura.md`: definiciones, cortes, diferencia con el ranking de origen (7 de 10 clubes cambian), lista de los 14 partidos con «local» del fixture en la sede del rival (12 de llano en sede de altura y 2 de FC Cajamarca en sede de llano), y que la fuente de datos solo se nombra aquí (nunca en páginas públicas); línea en `README.md` del mismo directorio.
- `scripts/smoke_web.py`: needles de `/altura?season=…`, `/liga/{season}/Apertura?altura=llano` y `/partidos?season=…&altura=altura`.

## Archivos críticos
`gronestats/analysis/altitude.py` (nuevo), `gronestats/api/queries.py`, `gronestats/api/app.py`, `web/lib/altitude.ts` (nuevo), `web/lib/matches.ts`, `web/lib/types.ts`, `web/components/LeagueTable.tsx`, `web/components/MatchFilters.tsx`, `web/app/liga/[season]/[tournament]/page.tsx`, `web/app/partidos/page.tsx`, `web/app/altura/page.tsx` (nuevo), `scripts/smoke_web.py`.

## Verificación (al cerrar cada commit y al final)
1. `PYTHONIOENCODING=utf-8 py -3.11 -m pytest tests -q` (hoy 512 pasan, 2 omitidas).
2. `cd web && npx jest` (hoy 201) y `npx tsc --noEmit`.
3. Con la API (8000) y la web (`npm run build && npm run start`, 3000) levantadas: `py -3.11 scripts/smoke_web.py` (hoy 65/65 más los nuevos) y `scripts/check_links.py`.
4. Cifras reales vía `curl` a `/v1/seasons/2026/altitude` contra la consulta directa a los parquet (Melgar, Cienciano y ADT coinciden con el ranking de origen; los otros 7 cambian por la sede real, FC Cajamarca de 8 % a 20 %).
5. Capturas con Edge headless de `/altura?season=2026`, la liga con `altura=llano` y Partidos con equipo + `altura=llano`. Los clics de `<details>` y de las píldoras quedan sin probar con ratón real si la extensión de Chrome sigue desconectada; se dirá.

## Fuera de alcance
Resumen en altura/llano en la página de cada equipo; corregir el orden local/visita de los 14 partidos dudosos; cortes elegibles desde la interfaz.
