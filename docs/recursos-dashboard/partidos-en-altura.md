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
| Página «Altura» (`/altura?season=&torneo=`) | Clubes de altura en el llano y clubes de llano en la altura, con partidos, G-E-D, % de puntos y efecto altura; cada club se despliega con sus partidos (sin JavaScript) |
| API `GET /v1/seasons/{temporada}/league-table?altitude=` y `/matches?altitude=` | `todas` (por defecto), `llano` o `altura` |
| API `GET /v1/seasons/{temporada}/altitude?tournament=` | El ranking de la página: `high_clubs`, `low_clubs`, `cuts`, `matches_considered`, `unknown_matches` |

## Cómo se calcula el ranking

- **% de puntos** = puntos / (3 × partidos jugados en ese contexto). En pantalla se redondea a entero con las mitades hacia arriba (12,5 → 13).
- **Efecto altura** = % de puntos de local − % de puntos en el contexto, en puntos porcentuales. Positivo: el club saca menos puntos en el llano (o en la altura, para los de llano) que de local. «De local» es ser local por fixture **en una sede del mismo tipo que la habitual**: así los partidos donde el local no jugó en su sede no cuentan como de local. Sin partidos de ese tipo no hay efecto.
- Un club sin partidos en el contexto no aparece. Orden: % de puntos, luego partidos jugados.
- No se ajusta por la fuerza del rival: es el balance bruto, y con 6 a 10 partidos por club una diferencia de unos puntos porcentuales puede ser azar. La pantalla siempre muestra los partidos y no pinta veredictos.

## Diferencia con el ranking que motivó la pantalla

El ranking original contaba a cada club de altura como **visitante, según el fixture, frente a clubes de llano**, sin mirar el estadio. Con los datos de 2026 se reproduce exacto (los 10 clubes coinciden). La pantalla usa la sede real, y 7 de los 10 clubes cambian:

| Club | Por fixture (original) | Por sede real |
|---|---|---|
| Melgar | 42 % · 2G-4E-2D (8) | 42 % · 2G-4E-2D (8) |
| Cienciano | 25 % · 2G-0E-6D (8) | 25 % · 2G-0E-6D (8) |
| Deportivo Garcilaso | 21 % · 1G-2E-5D (8) | 22 % · 1G-1E-4D (6) |
| FC Cajamarca | 8 % · 0G-2E-6D (8) | 20 % · 1G-3E-6D (10) |
| UTC | 17 % · 1G-1E-6D (8) | 19 % · 1G-1E-5D (7) |
| ADT | 13 % · 0G-3E-5D (8) | 13 % · 0G-3E-5D (8) |
| Los Chankas | 25 % · 1G-3E-4D (8) | 11 % · 0G-2E-4D (6) |
| Cusco FC | 17 % · 1G-1E-6D (8) | 5 % · 0G-1E-6D (7) |
| Comerciantes Unidos | 13 % · 0G-3E-5D (8) | 10 % · 0G-2E-5D (7) |
| Sport Huancayo | 4 % · 0G-1E-7D (8) | 6 % · 0G-1E-5D (6) |

## Los 11 partidos con el local fuera de su sede

En 11 partidos jugados de 2026 el «local» del fixture aparece en una sede de otro tipo que la suya. La fuente de datos (SofaScore) no aclara si fueron sedes cedidas o si el orden local/visita está cambiado, y no pude confirmarlo en otras fuentes; los datos traen la sede y aquí se respeta. Cada partido cuenta según donde se jugó, y la página los marca («Figura de local, pero se jugó fuera de su sede habitual»). Explican toda la diferencia con el ranking original: ese ranking contó los 9 de llano en sede de altura como partidos «en el llano» y dejó fuera los 2 de FC Cajamarca.

| Local según el fixture | Torneo y fecha | Rival | Sede | Marcador | Partido |
|---|---|---|---|---|---|
| CD Moquegua | Apertura F4 | Deportivo Garcilaso | Estadio Inca Garcilaso de la Vega (3.361 m) | 1–0 | 15447031 |
| CD Moquegua | Apertura F6 | Sport Huancayo | Estadio Huancayo (3.254 m) | 2–1 | 15590544 |
| CD Moquegua | Apertura F8 | Cusco FC | Estadio Inca Garcilaso de la Vega (3.361 m) | 1–2 | 15655692 |
| CD Moquegua | Clausura F15 | Los Chankas | Estadio Los Chankas (2.907 m) | 0–0 | 16281148 |
| Juan Pablo II College | Apertura F7 | Los Chankas | Estadio Los Chankas (2.907 m) | 2–3 | 15607095 |
| Juan Pablo II College | Apertura F9 | UTC | Estadio Heroes de San Ramon (2.707 m) | 2–1 | 15716001 |
| Juan Pablo II College | Apertura F11 | Comerciantes Unidos | Estadio Municipal Juan Maldonado Gamarra (2.617 m) | 2–2 | 15885654 |
| Juan Pablo II College | Clausura F14 | Sport Huancayo | Estadio Huancayo (3.254 m) | 2–0 | 16281146 |
| Juan Pablo II College | Clausura F17 | Deportivo Garcilaso | Estadio Inca Garcilaso de la Vega (3.361 m) | 2–2 | 16281155 |
| FC Cajamarca | Apertura F17 | Alianza Lima | Estadio Alejandro Villanueva (144 m) | 1–1 | 16153415 |
| FC Cajamarca | Clausura F16 | Alianza Atlético | Estadio Campeones del 36 (56 m) | 2–0 | 16281151 |

En los dos cruces de FC Cajamarca (con Alianza Lima y con Alianza Atlético) los dos partidos se jugaron en el estadio del rival. Si el orden local/visita de estos partidos estuviera cambiado en la fuente, cambiarían los resultados de esos clubes en el ranking; no se corrige aquí.

## Límites

- Muestras chicas: de 6 a 15 partidos por club en una temporada.
- Sin ajuste por rival ni por otros factores (descanso, viaje, clima): la altura es una de las causas posibles de la diferencia, no la única.
- La sede habitual sale de los partidos de la temporada elegida; un club sin partidos de local con altitud no tiene sede habitual y no aparece como club de altura ni de llano.
- Las temporadas anteriores usan la misma regla; la página funciona con cualquiera de las cargadas.

## Verificación

- `tests/test_altitude.py` (bordes 1.499, 1.500, 1.999 y 2.000 m, nulos, redondeo, ranking y efecto con casos armados a mano), `tests/test_api.py` y `tests/test_api_matches.py` (filtro en la tabla y el catálogo) y `tests/test_api_altitude.py` (el ranking sobre un bundle sintético con sedes propias).
- `web/lib/altitude.test.ts` y `web/lib/matches.test.ts` (lectura y armado de la URL, textos).
- Cifras reales contra una consulta directa a los parquet: Melgar 2G-4E-2D (42 %), Cienciano 2G-0E-6D (25 %) y ADT 0G-3E-5D (13 %) coinciden con el ranking original.
- `scripts/smoke_web.py` recorre la página, el filtro de la tabla y el de partidos.
