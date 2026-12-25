# Edad y nacionalidad de los jugadores de Liga 2 y 3 con fuentes publicables — plan (T6)

> Para quien lo ejecute: usar `superpowers:subagent-driven-development` o `superpowers:executing-plans`. Los pasos llevan casillas (`- [ ]`). Es la Fase 3 (T6) de `2026-12-21-transfermarkt-referencia-privada.md`. Lo investigó un agente el 2026-12-22 (solo lectura: no escribió código de producción, no corrió la suite completa, no construyó ni reinició nada). **Nada de Transfermarkt entra en este documento**: la muestra privada solo sirvió para medir el acierto de las fuentes candidatas y aquí figuran únicamente porcentajes agregados; el detalle con nombres está en `gronestats/data/transfermarkt/informe/t6_medicion_privada.md` (ignorado por git). No hay web en esta tarea; lo móvil queda para la fase final.

**Objetivo.** Saber si existe una fuente con licencia que permita **mostrar** la fecha de nacimiento (basta el año) y la nacionalidad de los jugadores de Liga 2 y Liga 3, y cómo ingerirla. Hoy solo Liga 1 tiene edad (`player_season.age`, 98,5 % de las filas), y Liga 2/3 no tienen ninguna de las dos.

**Por qué importa.** Las reglas 2027 de `web/lib/previewSeason.ts` se definen por **año de nacimiento**, no por edad: Liga 2 con 4 Sub-23 (2004 o después) y al menos 1 Sub-21 (2006+); Liga 3 con 5 Sub-20 (2007+) y al menos 1 Sub-17 (2010+); cupos de extranjeros de 4 inscritos y 3 en cancha en Liga 2 y 2 inscritos y 1 en cancha en Liga 3. Sin año de nacimiento y nacionalidad esas reglas no se pueden evaluar para ningún club de las dos ligas.

## Veredicto

**HECHO CON RESERVAS: no hay una fuente publicable que cubra Liga 2 y Liga 3; hay una sola candidata parcial, es.wikipedia (CC BY-SA 4.0), útil quizá para parte de Liga 2 y casi nada de Liga 3.**

1. **Wikidata (CC0) no sirve como fuente principal**: licencia perfecta pero cobertura de 6,5 % (Liga 2) y 9 % (Liga 3) en las dos plantillas medidas; en todo Wikidata hay solo 202 futbolistas nacidos desde 1995 con un club peruano y 28 nacidos desde 2003, frente a 1.614 jugadores distintos en Liga 2 y 3 en 2026. Sirve de contraste (cuando existe, su fecha coincidió siempre).
2. **es.wikipedia sí trae lo que hace falta donde existe la tabla**: cada jugador de «Plantilla 2026» lleva fecha de nacimiento completa (`{{edad|d|m|a}}`) y nacionalidad. En el único club de Liga 2 medido cubre al 77 % de los jugadores que jugaron en 2026 y acierta 92 % de la fecha exacta, 96 % del año y 100 % de la nacionalidad contra la muestra privada. Pero es una sola plantilla medida: en Liga 3 la filial B probada no tiene artículo (404), un club pequeño no tiene artículo (404) y en un club conocido el índice del artículo solo lista la plantilla de 2025, no la de 2026.
3. **No hay fuente oficial publicable**: ni la FPF ni la Liga 2 publican plantillas con fecha de nacimiento (la búsqueda no encontró ninguna lista de buena fe de Liga 2 con fechas); prensa, clubes y agregadores tienen derechos reservados o términos que prohíben extraer.
4. **Recomendación**: no ingerir todavía. Primero una medición barata de cobertura de las 55 plantillas de Wikipedia (T2); si Liga 2 alcanza el umbral propuesto, ingerir solo Liga 2 con año de nacimiento y nacionalidad. Para Liga 3 y los huecos de Liga 2: registrar el hueco y dejar «sin dato» en las reglas de 2027.
5. **Decisión de Alvaro pendiente**: enviar o no el borrador de permiso a Transfermarkt (`borrador-solicitud-permiso-transfermarkt.md`, sin enviar). Es la única vía que daría cobertura completa, y el permiso no está garantizado.

## Inventario local (sin red)

| Fuente local | Fecha de nacimiento | Nacionalidad | Posición | Evidencia |
|---|---|---|---|---|
| DeChalaca, fichas de Liga 2 y 3 (`gronestats/data/Liga {2,3} Peru/<año>/dechalaca/raw/fichas`; 372 archivos en `raw` de Liga 2 2026) | **no** | **no** | no (en la ficha revisada `posicion` viene nulo) | búsqueda de `nacim`, `edad`, `nacionalidad`, `birth`, `flag` en el HTML de una ficha: 0 coincidencias; el parser (`ficha_parser.py`) no tiene ningún campo de ese tipo; el JSON de staging solo trae equipo, jugador, dorsal, posición (nula), titular, minutos y nota |
| SofaScore, Liga 2 2026 (`.../sofascore`) | no | no | no | solo calendario (`events.parquet`, 195 partidos), incidentes (182 líneas, casi sin `player_id`) y registro de descargas; **no hay alineaciones** (memoria `sofascore-results-liga2-3`) |
| SofaScore, Liga 3 2026 | no | no | solo posición | `lineups.jsonl` tiene 3 líneas (3 partidos) con `player_id`, nombre, posición, dorsal y minutos; ni fecha ni país |
| Paquete de competiciones 1.6.0 (`web/current`) | no | no | no | tablas `lineups`, `goals`, `cards`, `coaches`: ninguna columna de ese tipo |
| Liga 1 (para referencia) | sí en local (`players_canonical.dateofbirth`, `age_jan_2026`; staging 2022 y 2025 `player_stats_raw` con `country` y `dateOfBirthTimestamp`) | sí en el staging de SofaScore (`country`), **sin extraer** a ninguna tabla (0 coincidencias de `nationality` en `gronestats/*.py`) | sí | solo `age` está publicada; ni fecha ni nacionalidad |

**Aviso sobre Liga 1.** El encargo suponía que Liga 1 ya tiene nacionalidad. En el código y en las tablas publicadas **no existe** (solo `age`, `height` y las estadísticas); el país vive únicamente en el staging de SofaScore. Hay que decidir aparte si se extrae.

**Cuánta cobertura hace falta** (jugadores distintos por `player_key` con minutos jugados, paquete 1.6.0, 52.323 filas de `lineups`):

| Liga | Temporada | Jugadores distintos | Jugador-club (un jugador en dos clubes cuenta 2) | Jugador-club con 450 min o más |
|---|---|---|---|---|
| Liga 2 | 2023 / 2024 / 2025 | 428 / 516 / 470 | 402 / 490 / 454 | — |
| Liga 2 | **2026** | **532** | 544 | 288 |
| Liga 3 | 2025 | 947 | 944 | — |
| Liga 3 | **2026** | **1.126** | 1.131 | 573 |
| Liga 2 + 3 | 2026 | **1.614** | 1.675 | 861 |
| Liga 2 + 3 | 2025-2026 | 2.287 | — | — |
| Liga 2 + 3 | todas (2023-2026) | 2.575 | — | — |

(Las cifras «jugadores distintos» cuentan por temporada; `player_key` es el nombre normalizado, así que dos homónimos se funden y un mismo jugador con grafías distintas cuenta dos veces: son órdenes de magnitud.) Para evaluar las reglas de 2027 el objetivo realista son los **1.614 de 2026**, con prioridad en los que tienen 450 minutos o más. Para las reglas de 2027 hace falta el **año de nacimiento**, no el día.

## Candidatas publicables

Criterio: licencia o términos que permitan mostrar el dato, método de acceso permitido, cobertura medida, esfuerzo y riesgo.

| Fuente | Licencia / términos | Cobertura de Liga 2/3 (evidencia) | Acceso | Decisión |
|---|---|---|---|---|
| **Wikidata** | «All structured data (i.e. the main, Property, Lexeme, and EntitySchema namespaces) is released into the public domain» (CC0; `wikidata.org/wiki/Wikidata:Licensing`) | **Baja.** Liga 2 (club de la muestra): 2 de 31 jugadores (6,5 %); Liga 3 (filial B): 3 de 33 (9 %); medido con búsqueda por nombre (cota inferior). Globales con consulta SPARQL: 1.953 futbolistas con ciudadanía peruana, 497 nacidos desde 1995, **202** nacidos desde 1995 con un club peruano (todas las ligas), **28** nacidos desde 2003. Los 26 clubes que declaran la Segunda División son en su mayoría antiguos (ADA, Cantolao y Pirata ni figuran; Comerciantes figura con 0 jugadores); la Tercera (Q133219933) tiene 0 clubes | API de MediaWiki y SPARQL (consultas pequeñas, sin pegar al servicio) | **No como fuente.** Sí como contraste de fechas: de las que coinciden con la muestra privada, 100 % igual (riesgo de homónimos: hay dos ítems con el mismo nombre y años distintos) |
| **es.wikipedia, tabla «Plantilla AAAA» del club** | CC BY-SA 4.0 (la licencia del texto de Wikipedia; mismo tratamiento que Copa Perú, `2026-12-19-copa-peru-datos.md`: atribuir con enlace, indicar cambios, publicar lo derivado con la misma licencia; se extraen hechos, no prosa) | **Parcial, medida en 1 club.** Liga 2: la tabla del club medido lista 28 jugadores con fecha completa (28 de 28); cubre 24-25 de los 31 jugadores de nuestras alineaciones 2026 (77-81 %); frente a la muestra privada: fecha exacta 92 % (23 de 25), año 96 %, nacionalidad 100 %. Una búsqueda de texto halló 15 artículos con «Plantilla 2026» y «Segunda División del Perú»; 6 de ellos son clubes de nuestra Liga 2 2026 (más el medido, que la búsqueda no listó): al menos 7 de 18 clubes (que traigan fecha completa solo se comprobó en el medido); 1 es de Liga 3. Liga 3: la filial B de la muestra no tiene artículo (404), un club pequeño no tiene artículo (404) y en un club conocido el índice del artículo solo lista «Plantilla y cuerpo técnico 2025» (no se leyó el artículo entero) | API de MediaWiki o `action=raw` con User-Agent propio y pausa; **el endpoint de búsqueda devolvió 429 tres veces** desde la herramienta de la sesión: el script debe respetar `Retry-After` | **Candidata parcial.** Liga 2: probable; Liga 3: casi seguro insuficiente; hay que medirlo (T2) |
| FPF / Liga 2 / Liga 3 (sitios oficiales) | No se pudo leer ningún término de uso: `fpf.org.pe/terminos-y-condiciones/` da 404; el `robots.txt` de la FPF solo bloquea `/wp-admin/` (permitir rastrear **no** es licencia de reutilización) | **Nula en lo buscado.** Una búsqueda de «lista de buena fe Liga 2 2026 fecha de nacimiento» no halló ninguna lista oficial de Liga 2; la de Liga 1 publicada por la prensa no trae fechas | — | Descartada por falta de dato; reabrir si Alvaro consigue de la FPF un registro (es la vía institucional) |
| Prensa peruana (futbolperuano.com, Líbero, Depor, Trome) | Derechos reservados; son notas de fichajes y rankings («los más jóvenes del torneo de ascenso»), no bases | Fragmentaria: solo jugadores destacados, sin fecha de nacimiento completa | no se copia | Descartada |
| Clubes (redes sociales, comunicados) | Derechos del club; los términos de las plataformas prohíben extraer | No medida | no | Descartada |
| FootyStats | Servicio comercial con descargas CSV de «Peru Liga 3» y «Segunda División» (visto solo en los resultados de la búsqueda; **no se abrió ni se leyó su licencia**) | No medida | no | Descartada hasta leer sus términos; no hay indicio de licencia abierta |
| **Transfermarkt** | Prohíbe bots, scraping y entrenamiento de IA y reserva la minería de datos (§11.1, según fuentes secundarias; ver el plan de la Fase 1) | **Completa** en las plantillas de la muestra privada: fecha de nacimiento y nacionalidad en 30 de 30, 30 de 30 y 28 de 28 | solo la muestra manual de Alvaro | **No publicable sin permiso escrito.** Se deja el borrador de solicitud |
| SofaScore | No se leyeron sus términos en esta sesión; el proyecto ya lo usa para Liga 1. Para Liga 2/3 **no hay alineaciones ni ids de jugador** (en local, 3 partidos con alineación de 372 en Liga 3 2026 y ninguno en Liga 2), así que no puede dar la lista de jugadores | Nula | — | Descartada: no hay jugadores que consultar |
| FotMob | Sus términos prohíben el scraping y no cubre Liga 2/3 (plan de la Fase 1) | Nula | — | Descartada |
| API-Football, TheSportsDB, FBref, Soccerway/Perform, BeSoccer | **No evaluadas** (tope de peticiones de esta sesión) | — | — | Pendientes: si se quiere ampliar, evaluar primero licencia y si cubren Liga 2/3 |

### Medición privada del acierto (contra las 3 plantillas de la muestra)

Solo con candidatas que tienen cobertura real de esos jugadores. Porcentajes agregados:

| Candidata | Plantilla de la muestra | Cobertura de esa plantilla | Fecha de nacimiento exacta | Año de nacimiento | Nacionalidad principal |
|---|---|---|---|---|---|
| es.wikipedia | Liga 2 | 25 de 28 filas emparejadas (89 %); 24-25 de 31 jugadores de nuestras alineaciones (77-81 %) | **92 %** (23/25) | **96 %** (24/25) | **100 %** (25/25) |
| es.wikipedia | Liga 3 | **no hay tabla** (artículo inexistente) | — | — | — |
| es.wikipedia | Liga 1 | no se midió (Liga 1 no es el objetivo) | — | — | — |
| Wikidata | Liga 2 | 2 de 31 (6,5 %) | 2/2 | — | — |
| Wikidata | Liga 3 | 3 de 33 (9 %), 1 emparejable | 1/1 | — | — |

La muestra de aciertos es **pequeña** (25 jugadores en una sola plantilla): 92 % no es un intervalo, es una señal de que los errores existen (editores de Wikipedia que copian fechas) y de que se necesita un contraste automático. Las dos diferencias de fecha eran del propio Wikipedia, no del parser. Para las reglas de 2027 el error del **año** (4 %) importa solo cuando cae a ambos lados de un corte (por ejemplo 2005 frente a 2006 en el corte de Sub-21).

## Qué se descarta y por qué

- **Extraer más datos de Transfermarkt para publicar**: sus términos lo prohíben; solo existe el camino del permiso.
- **Estimar la edad a partir de la ficha** (dorsal, orden, nota): no hay nada que la determine.
- **Calcular el año de nacimiento desde «edad» de prensa o de Wikipedia sin fecha**: una edad en años a una fecha deja dos años de nacimiento posibles; las reglas se definen por año.
- **Publicar fecha de nacimiento completa**: aunque Wikipedia la tenga, para las reglas 2027 basta el año, y en Liga 3 hay menores de edad (Sub-17 es una categoría de la regla): el dato completo de menores es un riesgo de privacidad sin beneficio (a validar con la Ley 29733, de protección de datos personales de Perú; no es asesoría legal). Se guarda y se muestra solo `birth_year` y nacionalidad.
- **SofaScore para Liga 2/3**: no trae alineaciones.
- **Cargar listas de fichajes de prensa**: derechos reservados y sin cobertura sistemática.

## Licencias y atribución (si se ingiere Wikipedia)

- **es.wikipedia, CC BY-SA 4.0**: atribuir con enlace a cada artículo, indicar que se modificó y publicar lo derivado con la misma licencia. Como en Copa Perú, la web mostrará un pie por liga y temporada («Edad y nacionalidad: es.wikipedia.org, CC BY-SA 4.0, consultado AAAA-MM-DD, con cambios») y la página «Fuentes y licencias» (T7 de Copa Perú) listará cada artículo con su **enlace permanente a la revisión** (`oldid`), que remite al historial de autores. Lo derivado es la tabla `player_bio` (año y nacionalidad): se declara CC BY-SA 4.0.
- **Wikidata (CC0)**: sin obligación; se cita igual por transparencia.
- La web sigue **sin nombrar a DeChalaca, SofaScore ni Transfermarkt** (guarda de `scripts/check_links.py`).

## Plan de ingesta (solo si T2 supera el umbral)

Diseño mínimo:

- **Tabla nueva `player_bio`** en `competitions_schema.py` (versión **1.7.0**, cambio compatible que solo añade; el código nuevo la exige, así que un release 1.6.0 ya no se abre: **reconstruir antes de reiniciar la API**, igual que 1.3.0-1.6.0). Clave `(club_key, player_key)`. Columnas: `club_key` (string), `player_key` (string), `birth_year` (Int64), `nationality` (string, nombre del país en español), `nationality_2` (string, nula si no hay), `source` (string, `es.wikipedia`), `source_url` (string, enlace permanente con `oldid`), `retrieved` (string ISO). No se guarda día ni mes.
- **Archivo de apoyo** `docs/recursos-dashboard/datos-de-apoyo/jugadores_bio.csv`, generado por un script propio a partir de la API de MediaWiki, y `clubes_wikipedia.csv` (`club_key`, título del artículo tras resolver redirecciones, `oldid`, `consultado`); alias de nombres en `jugadores_bio_alias.csv`.
- **Lector**: `mwparserfromhell` (dependencia ya propuesta en el plan de Copa Perú; confirmar con Alvaro). Hay que leer las variantes vistas en un solo artículo: `nat=` y `nac=`, `name=` y `nombre=`, país como código (`PER`) o nombre (`Perú`), números con cero (`02`), y filas sin `{{edad|…}}`. Pruebas con wikitexto real guardado como fixture.
- **Emparejamiento**: por club y nombre normalizado, con mínimo dos palabras comunes; lo no emparejado se lista (no se adivina). El que no se empareja queda «sin dato».
- **Validación** (`competitions_validate.py`): `(club_key, player_key)` único y presente en `lineups`; `birth_year` entre 1975 y 2012; nacionalidad no vacía; `source_url` con host `es.wikipedia.org` y `oldid`; contraste con Wikidata cuando existe (diferencia de año = aviso revisado a mano, no corrección silenciosa); informe de cobertura por club (jugadores con 450 min o más con y sin dato).
- **Atribución**: pie por temporada y página «Fuentes y licencias».

### Si el umbral no se alcanza (o para Liga 3)

- **`known_gaps`**: hoy es una tabla de **huecos de partidos** (parejas, hojas, errores de calidad; `scope` toma `pareja` o `partido`; la lista del front la muestra con `GapList.tsx`). Registrar el hueco como filas nuevas `kind = dato_faltante`, `category = edad_nacionalidad_sin_fuente`, `scope = competicion`, una por liga y temporada (Liga 2: 2023-2026; Liga 3: 2025-2026), con `reason = "La fuente de las fichas no trae fecha de nacimiento ni nacionalidad y no hay fuente con licencia para mostrarlas"` y `source = "Investigación 2026-12-22 (docs/superpowers/plans/2026-12-22-edad-nacionalidad-liga2-3.md)"`. **Antes**: revisar que el constructor (`build_known_gaps`, que hoy solo crea huecos de partido) y `GapList.tsx` aceptan un `scope` nuevo, y que `competitions_validate.py` (cuenta los `sin_explicar`) no lo confunde.
- **Reglas de 2027 (`web/lib/previewSeason.ts`)**: se mantienen como «sin dato» las evaluaciones por club de Sub-23/Sub-21/Sub-20/Sub-17 y de extranjeros inscritos en Liga 2 y 3 (la regla en sí es oficial y ya está confirmada; lo que falta es **medir** a cada club frente a ella). No se debe sugerir que un club cumple o incumple.
- **Tablas de jugadores**: la columna «Edad» sigue solo en Liga 1; en Liga 2/3 no se muestra (no se pone 0 ni «—»: se dice «sin dato en origen», como el resto del contrato).
- **Solicitud de permiso a Transfermarkt**: `docs/superpowers/plans/borrador-solicitud-permiso-transfermarkt.md`, **sin enviar**; lo decide Alvaro.

## Tareas (en este orden; cada una termina con sus pruebas y un commit)

- [x] **T1. Investigación** (este documento): inventario local, candidatas, medición privada, veredicto.
- [x] **T2. Medir la cobertura de las plantillas de Wikipedia** (hecho 2026-12-22: ver «Resultados de T2») de los 18 clubes de Liga 2 2026 y los 37 de Liga 3 2026: script de solo lectura (`scripts/medir_cobertura_plantillas_wikipedia.py`; MediaWiki con User-Agent propio y contacto, pausa de 4 s, `Retry-After` respetado, ≤ 60 páginas) que, por club, resuelva redirecciones, diga si hay «Plantilla 2026» con fecha completa y calcule el porcentaje de jugadores con 450 minutos o más cubiertos. Salida agregada en la consola y detalle en la carpeta ignorada. **Umbral propuesto (Alvaro decide)**: ingerir una liga solo si cubre al menos el 60 % de sus jugadores con 450 minutos o más. Pruebas con wikitexto real de fixture.
- [ ] **T3. Decisión de Alvaro**: seguir con Liga 2 (si T2 pasa), dejar Liga 3 como hueco, y enviar o no el borrador de permiso.
- [ ] **T4. Lector y `player_bio`** (solo si T3 dice seguir): lector de la plantilla de Wikipedia con fixtures reales, `clubes_wikipedia.csv`, `jugadores_bio.csv`, emparejamiento y su prueba de no-adivinar.
- [ ] **T5. Esquema 1.7.0, constructor y validación** con las pruebas de esquema; contraste con Wikidata; informe de cobertura por club.
- [ ] **T6. Atribución**: pie por temporada y «Fuentes y licencias» (compartida con Copa Perú T7).
- [ ] **T7. `known_gaps` y «sin dato» en 2027**: filas de hueco, revisión de `GapList.tsx` y de las reglas de `previewSeason.ts`.
- [ ] **T8. Crítico en frío** (un agente que no construyó): lector, emparejamiento y licencias, con esta rúbrica escrita antes de construir.

## Resultados de T2 (medidos el 2026-12-22)

Medido con `scripts/medir_cobertura_plantillas_wikipedia.py` (prueba: `tests/test_medir_cobertura_plantillas_wikipedia.py`, 47 casos con wikitexto inventado). **No se ingirió nada**: el paquete de competiciones solo se leyó. Solo se cuentan porcentajes agregados y clubes; los nombres de jugadores sin cruzar están en el informe privado `gronestats/data/wikipedia/informe/` (ignorado por git, igual que el wikitexto en caché con `revid` y fecha de cada página, `gronestats/data/wikipedia/plantillas/`; `.gitignore` +1 línea).

**Red.** 36 peticiones, todas a `es.wikipedia.org/w/api.php` con `urllib`, en serie, con pausa de 4 s y User-Agent propio sin datos personales: 7 de resolución de títulos (`redirects=1`, hasta 50 títulos por petición), 11 de wikitexto (`prop=revisions`, 8 artículos por petición) y 18 de búsqueda de texto solo para los clubes que no aparecieron por título (3 devolvieron «búsqueda ocupada»: la primera detuvo esa ejecución antes de añadir el reintento y las otras dos se reintentaron tras 10 s y respondieron; ningún 429, ningún fallo definitivo). El tope era 250.

**Criterio.** Jugadores de 2026 con 450 minutos o más por club (288 en Liga 2, 573 en Liga 3; los mismos del inventario). Cuenta como cubierto quien cruza con una fila de «Plantilla 2026» que trae año de nacimiento y nacionalidad. Dos cifras, siempre juntas: **estricta** (nombre idéntico o parecido de texto de al menos 0,88, el `FUZZY_MIN_RATIO` del proyecto; no se bajó) y **amplia** (además, el nombre más corto de 2 palabras o más contenido entero en el otro: «Luis Duque» dentro de «Luis Alejandro Duque», la regla de «dos palabras comunes» de T4; las 18 uniones por esta vía en Liga 2 se revisaron a mano y son plausibles). Nunca se cruza por dorsal. Un jugador con dos filas candidatas, o dos jugadores nuestros que reclaman la misma fila con la misma fuerza, quedan **sin cruzar** (homónimos dudosos). Si la plantilla de un artículo no cruza con al menos 3 de nuestros jugadores del club se toma por artículo de otro club y no suma nada.

| | Liga 2 2026 | Liga 3 2026 |
|---|---|---|
| Clubes | 18 | 37 |
| Con «Plantilla 2026» leída | **15** | **2** (ASA FC, Deportivo Coopsol) |
| Filas leídas de «Plantilla 2026» | 348, con año y nacionalidad 347 (99,7 %) | 57, con año y nacionalidad 57 (100 %) |
| Jugadores con 450 min o más | 288 | 573 |
| **Cobertura estricta** | **170 (59,0 %)** | **12 (2,1 %)** |
| Cobertura amplia | 188 (65,3 %) | 16 (2,8 %) |
| Sensibilidad: aceptando una plantilla con rótulo sin año (Pirata FC) | 63,5 % estricta / 69,8 % amplia | sin cambio |
| Techo (todos los jugadores de clubes con plantilla 2026 cruzados) | 82,3 % | 5,8 % |
| Clubes con cobertura de al menos 60 % | 12 (estricta) / 13 (amplia) de 18 | 0 (estricta) / 1 (amplia) de 37 |

**Veredicto en una frase.** Liga 2 queda **en el umbral del 60 %, sin margen**: 59,0 % con el criterio de nombres del proyecto (faltan 3 jugadores), 63,5 % si se acepta la plantilla de Pirata FC aunque su encabezado no diga el año (cruzan 19 de sus jugadores, es la plantilla actual) y 65,3 % con la regla amplia; Liga 3 **no pasa** (2,1 %; aun con todo lo que existe el techo es 5,8 %, porque 26 de 37 clubes no tienen tabla). Decide Alvaro en T3 si «59,0 % estricto» o «63,5 % con Pirata» es la cifra que cuenta.

**Clubes sin artículo o sin plantilla** (todos los de abajo suman 0 al numerador):

- Liga 2: **sin artículo propio** Sport Huancayo B (filial); **título de otro club**: Comerciantes FC (el artículo que resuelve es Comerciantes Unidos, de Liga 1; su plantilla no cruza con ninguno de nuestros jugadores; el club propio no se halló por título ni por búsqueda); **plantilla sin año en el encabezado**: Pirata FC. Además FC San Marcos tiene tabla (17 filas) pero ningún jugador con 450 min en 2026 (el club no completó la liga), así que no pesa en la cifra; su artículo se editó por última vez el 2026-05-12.
- Liga 3, **sin artículo** (todos filiales B; se probó solo el título, no se buscó por texto): ADT B, Alianza Lima B, Cienciano B, FBC Melgar B, Sport Boys B, Sporting Cristal B, Universidad César Vallejo B, Universitario B.
- Liga 3, **artículo sin tabla de plantilla** (26; la sección «Jugadores» solo trae el enlace a la categoría de futbolistas o no existe): AD Tahuishco, Amazon Callao, ANBA Perú, Carlos Stein, Centro Social Pariacoto, Corazón de León, Cultural Volante, Defensor Arguedas, Deportivo Lute, Deportivo Ucrania, Ecosem Pasco, Juventud Cautivo, Juventud Huracán, Juventud Santo Domingo, Juventus Huamachuco, Municipal de Pangoa, Nacional FBC, Nuevo San Cristóbal, Pacífico FC, Patriotas FC, Sporting Company, Ucayali FC, UDA (resuelve a Unión Deportivo Ascensión por la página de desambiguación «UDA»), Unión Huaral (la plantilla 2024 está comentada, invisible), Unión Santo Domingo, Valle Sagrado FC. En esos artículos la identidad del club no se pudo comprobar por plantilla (solo se comprobó que el texto habla de Perú); da igual para la cobertura, que es 0 de todos modos.
- Liga 3, **plantilla de otro año**: Juan Aurich (la tabla es «Plantilla y cuerpo técnico 2025»).
- Liga 3, **rótulo 2026 pero tabla probablemente vieja**: Deportivo Coopsol (30 filas; solo 3 de nuestros jugadores cruzan, 2 cubiertos de 15). El año del encabezado no garantiza que la tabla esté al día.

**Variantes de plantilla** (todas leídas; 0 sin reconocer al final). En las 55 plantillas solo aparece la familia `{{Jugador de fútbol|…}}` (también `{{jugador de fútbol|…}}` en minúscula y `{{Jugador de fútbol cedido|…}}`, con las mismas columnas más `cedido=`), cerrada por `{{Equipo de fútbol fin}}`. Los campos varían de club a club: número `num`/`no` (o ninguno), nacionalidad `nat`/`nac`, nombre `name`/`nombre` (se vieron 9 combinaciones), más `pos`, `procedencia`, `nota`, `internacional`, `formativo` y `contrato` (este último ignorado: no hace falta). La fecha es **siempre** `edad={{edad|día|mes|año}}` (día primero; el lector acepta también año primero, texto `dd/mm/aaaa`, «7 de marzo de 1998», solo el año, y marca `{{-}}` como «sin dato»); en 2026 hubo una sola fila con la fecha vacía. La nacionalidad es código de tres letras (92 %) o nombre del país (8 %). Durante la medición se vieron y se incorporaron 2 variantes que el lector no reconocía (la plantilla `cedido` y una tabla de goleadores históricos que se confundía con la plantilla): el aviso de «no reconocida» funcionó y no descarta nada en silencio. Ningún año de nacimiento queda fuera de 1975-2012.

**Comparabilidad de los años.** La tabla es una foto sin fecha propia: lo único datable es la última edición del artículo, que en los clubes de Liga 2 con tabla va del 2026-05-12 al 2026-12-21 y en Liga 3 del 2026-12-05 al 2026-12-14 (nuestros datos llegan al 2026-12-13/14). Quien salió del club antes de esa foto no está: en los clubes de Liga 2 con tabla, 49 de 237 jugadores de 450 min o más (20,7 %) no quedan cubiertos: 48 sin ninguna fila candidata (jugadores que ya no están en la plantilla o nombres que no coinciden; no se distinguen sin ver el historial) y 1 homónimo dudoso. Wikipedia solo guarda la tabla vigente (la de Juan Aurich sigue en 2025, la de Unión Huaral de 2024 está comentada): **las temporadas 2023-2025 de Liga 2 y 2025 de Liga 3 no se pueden medir con la revisión actual**; haría falta leer revisiones antiguas de cada artículo, que no se probó.

**Lo que T2 no midió.** La cobertura de 2023-2025 (revisiones antiguas); cuándo se editó la tabla (solo la fecha del artículo entero); la exactitud de las fechas de Wikipedia (T1 la midió en un club: 92 % fecha exacta, 96 % año); si un artículo con tabla vieja y rótulo 2026 existe en Liga 2 con coincidencias altas (los cruces por club son 14-25, no hay ninguno sospechoso); si los filiales B tienen artículo con otro título (no se buscaron por texto); la plantilla 2027.

## Qué no se sabe todavía

- La cobertura real de Wikipedia en las **otras 17 plantillas de Liga 2 y las 37 de Liga 3**: solo hay una medida de un club de Liga 2 y una prueba cualitativa en tres artículos de Liga 3 (T2).
- Si las plantillas de otros clubes usan la misma estructura con `{{edad|d|m|a}}` (en uno hubo tres variantes de nombres de campo).
- La cobertura histórica: la plantilla es una foto del 13 de septiembre de 2026; los jugadores que llegaron o se fueron después, o las temporadas 2023-2025, quedan sin dato (para esas temporadas habría que buscar versiones antiguas de cada artículo).
- Si Wikipedia publica la plantilla **2027** antes de que empiece la temporada (los clubes de Liga 2 2027 incluyen ascensos y filiales sin artículo).
- Si una base de datos propia de la FPF o de la Liga 2 permite pedir el registro por la vía institucional; no se probó.
- Las licencias de API-Football, TheSportsDB, FBref, BeSoccer y FootyStats (no leídas).
- La cobertura de nacionalidad de Liga 1 en SofaScore y si conviene extraerla (fuera del alcance).
- La precisión de la muestra: 25 jugadores en una plantilla; el 92 % tiene un error de muestreo alto.

## Fuentes consultadas

Peticiones de red: **27** (25 WebFetch y 2 WebSearch), de ellas 3 respondidas con 429 y 3 con 404; una petición se descartó por la herramienta antes de salir (URL demasiado larga) y una se repitió sobre una página en caché con otra pregunta.

- Wikidata, servicio de consultas SPARQL (`query.wikidata.org/sparql`): ligas peruanas, clubes de la Segunda División con jugadores, búsqueda por nombre (EntitySearch y etiqueta exacta) y recuentos globales (11 peticiones; dos de ellas, una por etiqueta de club y otra por etiqueta exacta, volvieron sin filas).
- Wikidata, licencias: `https://www.wikidata.org/wiki/Wikidata:Licensing`.
- es.wikipedia: `https://es.wikipedia.org/wiki/ADA_Jaén` (redirige a `Asociación_Deportiva_Agropecuaria`; `index.php?title=Asociación_Deportiva_Agropecuaria&action=raw`), `https://es.wikipedia.org/wiki/Juan_Aurich`, `Alianza_Lima_B` (404) y `Defensor_Arguedas` (404); búsqueda de texto por la API (`api.php?action=query&list=search`, una respuesta útil y tres 429).
- FPF: `https://fpf.org.pe/robots.txt` y `https://fpf.org.pe/terminos-y-condiciones/` (404).
- Búsquedas web: «lista de buena fe jugadores Liga 2 Perú 2026 fecha de nacimiento…» (resultados de futbolperuano.com, Caretas, Líbero, Depor) y «dataset jugadores fútbol peruano Liga 2 Liga 3 … licencia abierta» (resultado de `footystats.org/peru/liga-3/datasets`, no abierto).
- Del repositorio: `gronestats/web_bundle/competitions_schema.py`, `competitions_build.py`, `competitions_validate.py`, `web/lib/previewSeason.ts`, `web/lib/types.ts`, `web/components/competitions/GapList.tsx`, `gronestats/processing/canonical_warehouse.py`, `gronestats/data/competiciones/web/current/*.parquet`, `gronestats/data/Liga {2,3} Peru/2026/{dechalaca,sofascore}`; y los planes `2026-12-21-transfermarkt-referencia-privada.md` y `2026-12-19-copa-peru-datos.md`.
