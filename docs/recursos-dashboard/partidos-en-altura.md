# Partidos en altura

Cómo rinden los equipos según la altitud del estadio donde se juega: un filtro en la tabla de la liga y en la lista de partidos, y una página con el ranking de clubes de altura en el llano (y el inverso). Diseño: `docs/superpowers/specs/2026-11-30-partidos-en-altura-design.md`; plan: `docs/superpowers/plans/2026-11-30-partidos-en-altura.md`. Cálculo en `gronestats/analysis/altitude.py` y `gronestats/api/queries.py`; no hay tabla nueva ni cambio de esquema (la altitud ya está en `venues`).

## Definiciones

- **Altitud del partido**: la de la **sede donde se jugó** (`venues.altitud_msnm`, unida por estadio y ciudad), no la del club local según el fixture.
- **Llano**: sede de menos de **1.500 m**. **Altura**: sede de **2.000 m o más**. Entre los dos cortes el partido no es ninguno de los dos (en 2026 no hay sedes así). Los cortes son las constantes `LLANO_MAX_M` y `ALTURA_MIN_M`, y la API los informa en `cuts`.
- **Sede habitual** de un club: la mediana de la altitud de sus partidos de local de la temporada. **Club de altura**: sede habitual de 2.000 m o más (en 2026 son 10: Garcilaso, Cusco FC, Cienciano, Sport Huancayo, ADT, Los Chankas, UTC, FC Cajamarca, Comerciantes Unidos y Melgar, que juega a 2.370 m). **Club de llano**: sede habitual de menos de 1.500 m.
- **Sin altitud de la sede** (2 partidos de 2026, ambos de Moquegua): no es llano ni altura; solo entra en «todas». La pantalla lo avisa.
- Solo cuentan los partidos jugados y no anulados.

## Dónde está

| Dónde | Qué hace |
|---|---|
| Liga: píldoras «Altura de la sede» (`/liga/{temporada}/{torneo}?altura=llano\|altura`) | La tabla cuenta solo los partidos de ese tipo de sede. Se combina con torneo, fecha, local/visitante y los valores. Se calcula desde los partidos, sin sanciones de puntos, y el pie de la tabla lo dice con los cortes y los partidos sin altitud |
| Partidos: selector «Altura de la sede» (`/partidos?altura=llano\|altura`) | Filtra la lista; con un equipo elegido, el resumen da su balance en ese tipo de sede. Cada fila muestra la altitud de su sede |
| Página de cada equipo (`/equipos/{id}-{nombre}?season=&torneo=`) | La sección «Según la altitud de la sede» da su % de puntos y su récord en los partidos de llano y de altura del torneo elegido, con un enlace a esos partidos filtrados. La API lo trae en `altitude` de `GET /v1/teams/{id}/seasons/{temporada}/matches` (por torneo y «Acumulada»; los anulados no cuentan) |
| Página «Altura» (`/altura?season=&torneo=`) | Clubes de altura en el llano y clubes de llano en la altura, con partidos, G-E-D, % de puntos y efecto altura; cada club se despliega con sus partidos (sin JavaScript) |
| API `GET /v1/seasons/{temporada}/league-table?altitude=` y `/matches?altitude=` | `todas` (por defecto), `llano` o `altura` |
| API `GET /v1/seasons/{temporada}/altitude?tournament=` | El ranking de la página: `high_clubs`, `low_clubs`, `cuts`, `matches_considered`, `unknown_matches` |

## Cómo se calcula el ranking

- **% de puntos** = puntos / (3 × partidos jugados en ese contexto). En pantalla se redondea a entero con las mitades hacia arriba (12,5 → 13).
- **Efecto altura** = % de puntos de local − % de puntos en el contexto, en puntos porcentuales. Positivo: el club saca menos puntos en el llano (o en la altura, para los de llano) que de local. «De local» es ser local por fixture **en una sede del mismo tipo que la habitual**: un partido de local jugado en una sede de otro tipo (una sede neutral, por ejemplo) no cuenta como de local. Sin partidos de ese tipo no hay efecto.
- Un club sin partidos en el contexto no aparece. Orden: % de puntos, luego partidos jugados.
- No se ajusta por la fuerza del rival: es el balance bruto, y con 6 a 10 partidos por club una diferencia de unos puntos porcentuales puede ser azar. La pantalla siempre muestra los partidos y no pinta veredictos.

## Corrección de la sede de 29 partidos

El ranking que motivó la pantalla (clubes de altura con más % de puntos en el llano) contaba cada club de altura como visitante frente a clubes de llano. Al calcularlo por la altitud del estadio salían cifras distintas en 7 de los 10 clubes, y la causa estaba en los datos, no en el ranking:

- **El error.** Cuando SofaScore no trae la sede de un partido, `data_loader_unprep.fetch_matches` usaba la sede por defecto del local y, si el local no la tenía, **la del visitante**. FC Cajamarca, CD Moquegua y Juan Pablo II no tienen sede por defecto en la fuente, así que sus partidos de local sin sede salieron en el estadio del rival (por ejemplo, Moquegua–Garcilaso del Apertura, fecha 4, figuraba en Cusco). Ese partido se jugó en el Estadio 25 de Noviembre de Moquegua, con Moquegua de local y 1–0 (verificado en la ficha pública del partido). El orden local/visita estaba bien: lo equivocado era la sede.
- **Alcance.** 29 partidos: 21 de 2026 (7 de CD Moquegua, 7 de FC Cajamarca y 7 de Juan Pablo II) y 8 de 2025 (todos de Juan Pablo II).
- **Corrección.** El cargador ya no usa la sede del visitante. Para los partidos ya descargados, el constructor del bundle aplica `datos-de-apoyo/correcciones_sede.csv` por `match_id`: la sede habitual del local (el estadio con 30 % o más de sus partidos de local de la temporada), salvo los cruces de Juan Pablo II con Universitario, Alianza Lima y Sporting Cristal, que quedan **sin dato** (ese club no puede ser local en su estadio ante los tres grandes y la sede real puede ser otra). Son 4 partidos sin dato: 3 de 2025 y 1 de 2026.
- **Cómo se regenera.** `py -3.11 scripts/generate_venue_corrections.py` (con `--check` solo lista). El archivo se revisa a mano y se versiona; la regla está en `gronestats/web_bundle/venue_fixes.py`.
- **Sin verificar uno por uno.** Solo comprobé en una fuente pública el Moquegua–Garcilaso; los otros 28 siguen la regla de la sede habitual del local. Si alguno se jugó en otra sede, se corrige editando su fila del CSV (el constructor del bundle tiene la última palabra por `match_id`).
- **Siguen sin sede 2 partidos de 2026** (Juan Pablo II–Moquegua y FC Cajamarca–Moquegua del Clausura): la fuente no la trae ni para el local ni para el visitante, y no se completan. Con el de Juan Pablo II–Cristal son los 3 «sin altitud de la sede» que avisa la pantalla.

Con la sede corregida el ranking por altitud real **coincide con el original en los 10 clubes** (Melgar 42 %, Cienciano 25 %, Los Chankas 25 %, Garcilaso 21 %, Cusco FC 17 %, UTC 17 %, ADT 13 %, Comerciantes Unidos 13 %, FC Cajamarca 8 %, Sport Huancayo 4 %), con 8 partidos cada uno.

El Elo con altitud del simulador y la sinergia de compañeros se recalculan con la sede corregida al construir el bundle; la probabilidad de campeonar precalculada (`analytics/title-race`) no se recalculó y puede diferir en milésimas en los partidos corregidos.

## Límites

- Muestras chicas: de 6 a 15 partidos por club en una temporada.
- Sin ajuste por rival ni por otros factores (descanso, viaje, clima): la altura es una de las causas posibles de la diferencia, no la única.
- La sede habitual sale de los partidos de la temporada elegida; un club sin partidos de local con altitud no tiene sede habitual y no aparece como club de altura ni de llano.
- Las temporadas anteriores usan la misma regla; la página funciona con cualquiera de las cargadas.

## Verificación

- `tests/test_altitude.py` (bordes 1.499, 1.500, 1.999 y 2.000 m, nulos, redondeo, ranking y efecto con casos armados a mano), `tests/test_api.py` y `tests/test_api_matches.py` (filtro en la tabla y el catálogo) y `tests/test_api_altitude.py` (el ranking sobre un bundle sintético con sedes propias).
- `web/lib/altitude.test.ts` y `web/lib/matches.test.ts` (lectura y armado de la URL, textos).
- Cifras reales contra el ranking original: coinciden los 10 clubes de altura (con la sede corregida; ver arriba) y contra una consulta directa a los parquet.
- `tests/test_venue_fixes.py` y `tests/test_web_bundle.py` (la detección de sedes sospechosas, la corrección y su aplicación al construir el bundle).
- `scripts/smoke_web.py` recorre la página, el filtro de la tabla y el de partidos.
