# Liga 2 y Liga 3 en GroneStatz: diseño

**Estado:** borrador. Las secciones 1 a 5 las aprobó Alvaro el 2026-12-01 (la 1 se corrige abajo por el hallazgo de los alias de clubes). Se construye sobre la rama `feat/web-v1`. Datos de origen: `gronestats/data/<liga>/<temporada>/dechalaca/curated/` (ver `docs/recursos-dashboard/dechalaca-normalizacion.md`). Estructura oficial de las competiciones: `docs/recursos-dashboard/ligas-2-y-3-estructura-wikipedia.md`.

## Alcance y decisiones previas

- **Primera entrega:** competición, partidos y equipos de Liga 2 (2020-2026) y Liga 3 (2025-2026). Sin fichas de jugador, xG, tiros, heatmaps, probabilidad de título, simulador ni tarjetas para compartir: dechalaca no trae esos datos, y los jugadores esperan a cerrar los alias de nombres.
- **Arquitectura:** bundle propio y ligero, misma API y misma web. Liga 1 no se toca. Se descartaron generalizar el bundle de Liga 1 (riesgo de regresión y pantallas llenas de «sin dato») y montar un servicio aparte (duplica despliegue y diseño).
- **Orden:** el soporte multiliga se construye ya con los datos actuales; la verificación de datos va como fase propia y es la condición para publicar.
- **Fuente:** Alvaro tiene permiso o acuerdo con DeChalaca para publicar datos derivados (declarado el 2026-12-01; no se revisaron los términos del sitio). La atribución pública se implementa en el pie y en las páginas de estas ligas. Decisión abierta: el texto exacto de la atribución.
- **Reglas heredadas:** Claude no corre el scraper ni pide páginas de dechalaca (su `robots.txt` bloquea a los bots de IA); construir el bundle solo lee parquets locales. Las correcciones manuales viven en CSV versionados con evidencia.

## 1. Datos y bundle

Un constructor nuevo, `gronestats/web_bundle/competitions_build.py`, lee los `curated/` de las dos ligas y escribe un release inmutable en `gronestats/data/competiciones/web/releases/<id>/`, con `current` como puntero atómico (como Liga 1). El esquema se versiona aparte (`competitions_schema.py`, desde 1.0.0).

**Identidad de partido.** `match_key` (fecha y clubes), no el slug de la ficha, que cambia de `en-vivo-` a `final-`. El id público se arma con liga, temporada y ese `match_key`.

**Identidad de club.** Los nombres llegaban tal como los escribe el sitio. `dechalaca_alias_clubes.csv` (hecho, ver `dechalaca-normalizacion.md`) los unifica en el pipeline, y los clubes por temporada coinciden con Wikipedia. El `club_key` del bundle enlaza al mismo club entre temporadas; `UCV Moquegua` (2024) y `Deportivo Moquegua` (2025) quedan como clubes distintos hasta confirmar que son el mismo.

**Tablas:** `competitions`, `phases`, `groups`, `group_teams`, `teams`, `matches`, `goals`, `lineups`, `cards`, `coaches`, `coach_matches`, `standings`, `known_gaps` y `release_log`.

**Grupos.** Los decide un CSV versionado y revisado a mano, `competiciones_estructura.csv` (`liga, temporada, fase, grupo, club, evidencia`), sembrado con la estructura oficial de `ligas-2-y-3-estructura-wikipedia.md`. La inferencia por componentes conexos del calendario queda como contraste, no como fuente. El constructor se detiene si un partido cae fuera de un grupo o un club queda sin asignar.

**Tablas por fase.** Los grupos de 3 o más clubes tienen tabla; los de 2 son series y se muestran como partidos. Orden por puntos, diferencia y goles a favor, con el aviso «no incluye sanciones ni desempates oficiales». Las bonificaciones y descuentos que dice Wikipedia (+2 y +1 al pasar de fase, 12 puntos a Binacional en 2024, 2 a Mannucci en 2025) no están en los partidos: se anotan en un CSV de ajustes, como `ajustes_tabla.csv` de Liga 1.

## 2. API

Módulo nuevo `gronestats/api/competitions.py` con su almacén; `queries.py` no se toca. `create_app` recibe `competitions_dir` (o `GRONESTATS_COMPETITIONS_BUNDLE`). Sin ese bundle la API arranca igual, Liga 1 funciona como hoy y los endpoints nuevos responden 404 «competiciones no disponibles». `/internal/reload` recarga ambos.

| Ruta (`liga` = `liga-2` o `liga-3`) | Devuelve |
|---|---|
| `GET /v1/competiciones` | ligas y temporadas disponibles, con cobertura y release |
| `GET /v1/competiciones/{liga}/{temporada}` | fases, grupos con sus tablas y series de ida y vuelta |
| `.../{temporada}/partidos?fase=&grupo=&club=&desde=&hasta=&pag=` | partidos filtrables y paginados |
| `.../{temporada}/clubes/{club}` | resumen, partido a partido, plantel (partidos, minutos, goles, tarjetas, nota media) y técnicos con sus tramos |
| `GET /v1/competiciones/{liga}/partidos/{id}` | marcador, fase, fecha, estadio, árbitro, técnicos, goles, alineaciones con minutos y nota 0-20, tarjetas y huecos del partido |
| `GET /v1/competiciones/estado` | cobertura y huecos conocidos |

Convenciones heredadas: errores 404 y 422 con las mismas clases; `ETag` por release combinando los ids de ambos bundles; el dato ausente viaja como `null`; el campo `nota` se documenta como la escala 0-20 de DeChalaca, no la valoración de SofaScore.

## 3. Web

URLs públicas `/liga-2/...` y `/liga-3/...`, con una sola implementación bajo `app/competicion/[liga]/...` y un `rewrite` en `next.config.mjs`.

| URL | Pantalla |
|---|---|
| `/liga-2/[temporada]` | píldoras de temporada y de fase; una tabla por grupo y las series con marcador global; nota del método |
| `/liga-2/[temporada]/partidos` | lista paginada con filtros de fase, grupo, club y fechas |
| `/liga-2/partidos/[id]` | marcador, goles con minuto, alineaciones (titular o suplente, entrada y salida, nota 0-20), tarjetas, técnicos, árbitro, estadio y huecos |
| `/liga-2/[temporada]/clubes/[club]` | partido a partido, plantel y técnicos con sus tramos |
| `/estado` | sección «Liga 2 y Liga 3»: cobertura por temporada y huecos con su motivo |

El encabezado suma un selector Liga 1 · Liga 2 · Liga 3; el layout consulta `/v1/competiciones` y tolera que falle. Se reutilizan `Pills`, `Breadcrumb` y `MatchStrip`; son nuevos `GroupTable`, `SeriesCard`, `MatchLineups`, `GoalList`, `SquadTable` y `CoachStints` (en `web/components/competitions/`). Sin escudos propios se usa un monograma con el color del club. Reglas visibles: toda cifra derivada muestra su n, el dato ausente dice «sin dato en origen», la nota se rotula «nota DeChalaca (0-20)», tema claro y oscuro, móvil primero, hora de Lima y atribución a la fuente en el pie.

## 4. Calidad y entrega

- **Validación** (`validate_competitions`): claves únicas; todo partido dentro de un grupo; goles, alineaciones y tarjetas ligados a un partido y a un club que juega; goles por equipo iguales al marcador salvo partidos de oficio; nota entre 0 y 20. Si falla, sigue sirviendo el release anterior.
- **Huecos:** los errores abiertos de `quality_report.csv` pasan a `known_gaps` con su motivo (por ejemplo, los 2 partidos de Liga 2 2024 sin hoja: «no disponible en origen»).
- **Tablas:** se contrastan con Wikipedia (por ejemplo Liga 2 2025, fase de grupos, y una zona de Liga 3 2025) antes de publicar, y se documentan las diferencias.
- **Entrega:** el bundle de competiciones tiene su propio release y `current`, se sube por el mismo `tar` sobre `ssh` y Compose monta los dos bundles; un fallo en uno no baja al otro. Se reconstruye con `py -3.11 -m gronestats.web_bundle.competitions_build` después de cada `scrape` o `reparse`, que corre Alvaro.

## 5. Fases del plan

| Fase | Contenido | Resultado |
|---|---|---|
| **0. Datos** (condición para publicar) | Descargar las fichas que el lector del índice ya descubre (92 en las tres ligas, corregido el 2026-12-01) y revisar los 15 huecos que siguen sin explicar (ver el documento de Wikipedia, sección 2); los alias de clubes ya están. Cerrar los errores abiertos (hoy 8 en Liga 2 y 25 en Liga 3) y revisar solo los alias de jugadores que afectan a los planteles. Resolver las dudas de Liga 3 2026. Escribir y revisar `competiciones_estructura.csv` y los ajustes de tabla; contrastar las tablas con Wikipedia. | datos limpios y grupos decididos |
| **1. Bundle** | Esquema 1.0.0, ids estables, tablas por fase, `known_gaps`, validación y CLI, con pruebas sobre fixtures. | release local de Liga 2 y 3 |
| **2. API** | Módulo y almacén aislados, los 6 endpoints, `ETag` combinado y recarga. | `/v1/competiciones/*` probado |
| **3. Web base** | Tipos, selector de liga, `rewrite`, página de temporada con tablas y series, y lista de partidos. | `/liga-2/2026` navegable |
| **4. Partido y club** | Ficha de partido con alineaciones y nota 0-20; página de club con plantel y técnicos. | flujo de lectura completo |
| **5. Cierre** | Sección en `/estado`, atribución a DeChalaca, humo y enlaces ampliados, documentación, Compose con el segundo bundle y memoria. | listo para publicar |

Las fases 1 a 4 corren en paralelo a la 0 con los datos actuales. La publicación exige la 0 y la 5. El cálculo de tramos de técnico es un módulo puro (`gronestats/analysis/managers.py`), el mismo que prevé la Tarea 8 del plan de técnicos de Liga 1 (`docs/superpowers/plans/2026-11-30-dechalaca-ligas.md`), que sigue pendiente.

**Fuera de esta entrega:** fichas de jugador y líderes (tras cerrar todos los alias), Elo y probabilidad de título para Liga 2 y 3, técnicos en el estilo de juego, tarjetas para compartir.

## Decisiones abiertas

- Texto exacto de la atribución a DeChalaca.
- Desempates oficiales de cada torneo: la tabla usa puntos, diferencia y goles a favor hasta que se documenten.
- Si se publican las temporadas antiguas de Liga 2 (2020-2022), que tienen formatos distintos y finales o revalidaciones cuya fase de dechalaca no está confirmada.
