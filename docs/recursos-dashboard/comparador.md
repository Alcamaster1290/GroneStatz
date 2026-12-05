# Comparador de clubes y de jugadores: definiciones y límites

Hecho el **2026-11-28**. Código: `gronestats/analysis/team_metrics.py` (catálogo de 51 estadísticas de equipo), `gronestats/web_bundle/build.py` (`build_team_stat_values`), `gronestats/api/queries.py` (`compare_clubs` y `compare_players`). Pruebas: `tests/test_web_bundle.py`, `tests/test_api_compare.py` y `web/lib/compare.test.ts`. Web: `/comparador/clubes` y `/comparador/jugadores`.

## Clubes

Dos clubes frente a frente con las estadísticas de equipo de «Team Stats» de SofaScore (periodo ALL) y el xG propio, en 7 grupos: Resumen, Tiros, Ataque, Pases, Defensa, Duelos y Portería. Cada fila muestra el valor de cada club, una barra de dos lados como en una transmisión, su **puesto entre los clubes de la liga** (#1 es el mejor) y el **promedio de la liga**.

Filtros: temporada, torneo (toda la temporada, Apertura o Clausura), condición (general, de local, de visita) y qué se mide: **lo que hace** el club o **lo que le hacen** sus rivales (tiros que recibe, posesión que cede…). En «lo que le hacen» se invierte qué es mejor: conceder menos tiros es mejor, y en lo negativo (faltas o tarjetas del rival) es al revés.

### Cómo se calcula

- **Datos.** La tabla `team_stat_values` del bundle (esquema 1.4.0): una fila por (partido, equipo, clave) con el valor y, si la estadística es «aciertos/intentos», los intentos. Se excluyen los partidos anulados.
- **Promedios y porcentajes.** Un conteo es el promedio por partido. Los porcentajes con aciertos e intentos (pases largos, centros, duelos terrestres y aéreos, regates, entradas ganadas, pases en el último tercio) se **suman**: aciertos totales sobre intentos totales, no el promedio de porcentajes. La posesión y los duelos ganados (que SofaScore da como porcentaje) se promedian. La precisión de pases es `pases precisos ÷ pases`, sumados.
- **Ceros omitidos.** SofaScore omite las estadísticas de evento en cero. Hay partidos con detalle (traen `passes`) y partidos con lo básico (córners, tarjetas, tiros). En un partido **con detalle**, una clave de evento que la temporada registra y que falta vale 0; en un partido **sin detalle** es un dato ausente y no entra en el promedio. Las rojas se omiten siempre que no hubo ninguna, así que valen 0 en cualquier partido con estadísticas.
- **Qué temporada registra una clave.** Si al menos el 15 % de los partidos con detalle la trae. Un evento raro (penal atajado, error que termina en gol) basta que aparezca una vez; sin esa regla su promedio sería solo el de los partidos donde ocurrió (se vio con los penales atajados: 0,5 en lugar de 0,03). Las medidas de seguimiento (distancia, sprints, valoración media, xG de SofaScore) ausentes nunca valen 0.
- **n.** Una cifra con menos partidos que los del club (por ejemplo, la distancia recorrida de 2026, que trae 12 de 34) muestra su n y vale solo para esos partidos.
- **xG propio.** Suma de los tiros del equipo en el partido; existe en todos los partidos con mapa de tiros, también en los que no traen estadísticas de equipo.

### Qué hay en cada temporada

| Temporada | Estadísticas con dato (de 51) | Faltan |
|---|---|---|
| 2026 | 51 | — |
| 2024 y 2025 | 48 | valoración media, distancia recorrida, sprints |
| 2023 | 41 | lo anterior y toques en el área rival, pases en el último tercio, errores que terminan en tiro o gol, centros atrapados, despejes de puños, atajadas espectaculares |
| 2022 | 38 | lo anterior y xG de SofaScore, recuperaciones, penales atajados |

La pantalla lista, bajo las barras, lo que SofaScore no registró con los filtros elegidos.

## Jugadores

De **dos a cuatro jugadores de la misma posición** y temporada, lado a lado: por cada métrica del perfil de su posición, la cifra por 90 (o porcentaje) y el percentil frente a su grupo, con el mejor de la fila resaltado. Se piden de la misma posición porque el percentil se calcula contra ella (`scouting-jugadores.md`); la API responde 422 con ese mensaje si se mezclan.

- **El mejor de la fila** se decide por percentil, y solo si al menos dos jugadores lo tienen. Quien no llega a los 450 minutos se muestra con su cifra y sin percentil; si solo uno tiene percentil, no se resalta a nadie (no se mezclan un percentil y una cifra sin comparar). Un empate no resalta.
- **Cómo se llega.** Desde la ficha de un jugador («Comparar con otro jugador»), desde la lista corta («Comparar N jugadores»), desde el buscador de la propia pantalla (busca dentro de la posición del primero) o con la lista corta del navegador. La URL lleva los jugadores (`?ids=`), así que se comparte.

### Radar de ejes (jugadores)

Hecho el **2026-12-05**. Sobre la tabla, un radar con un polígono relleno por jugador (color del club, o de respaldo si se confunden), los valores 0-100 junto a cada eje y un polígono punteado gris con el «Promedio de <posición>» (delanteros, mediocampistas…). La tabla sigue debajo como «Comparación completa». Código: `gronestats/analysis/player_axes.py` (módulo puro, pruebas en `tests/test_player_axes.py` y `tests/test_api_compare.py`), `_players_radar` en `gronestats/api/queries.py`, `web/components/RadarChart.tsx` y `radarSeries` en `web/lib/compare.ts`. La API añade el campo opcional `radar` a `compare/players` (`axes`, `players[].values`, `average_label`); las respuestas anteriores no lo traen y el front lo tolera.

**Cómo se calcula cada eje (0 a 100, más alto siempre es mejor).** Cada eje es el **promedio simple de los percentiles** de sus métricas, los que ya se calculan frente a los jugadores de la misma posición y temporada con al menos 450 minutos. Cuentan solo las métricas que el perfil de la posición incluye y que la temporada registró. Cada métrica cuenta en un solo eje.

| Eje | Métricas |
|---|---|
| Tiro | goles, xG sin penales, tiros por 90, % de tiros al arco |
| Pase | asistencias, xA, pases clave, pases por 90, precisión de pases, precisión de pases largos |
| Regate | regates ganados (por 90 y %), conducciones progresivas, veces despojado (invertido), faltas recibidas |
| Defensa | entradas, intercepciones, entradas + intercepciones, despejes, bloqueos, faltas cometidas (invertido) |
| Intensidad | recuperaciones, % de duelos ganados, duelos aéreos ganados (por 90 y %) |
| Resistencia | **carga de minutos**: promedio del percentil de minutos totales y del percentil de minutos por partido jugado, dentro del mismo grupo |

- **Qué NO es Resistencia ni Intensidad.** No hay distancia recorrida, sprints ni presión **por jugador** (la distancia y los sprints existen solo por equipo, y presión no se registra). Por eso Resistencia mide cuántos minutos acumula y cuánto aguanta cuando juega (alguien que casi siempre juega 90 puntúa alto), no condición física; y Intensidad es actividad en recuperaciones y duelos. Se dice así en la nota de la pantalla.
- **Promedio de la posición.** Es la media del valor del eje de todos los jugadores del grupo (los que alcanzan los 450 minutos), con la misma definición. Se calcula, no se fija en 50; sale entre 49 y 50 porque cada percentil promedia 50.
- **Ejes sin datos.** Un eje sin ninguna métrica para la posición no vale 0: no se dibuja y la pantalla avisa «Sin datos para esta posición». Hoy: delanteros, mediocampistas y defensas tienen los seis ejes (el perfil de cada posición incluye métricas de todos); el arquero no tiene Tiro ni Regate y su radar tiene cuatro ejes (Pase, Defensa, Intensidad, Resistencia: despejes, recuperaciones y duelos aéreos); con menos de tres ejes no habría radar.
- **Quién no se dibuja.** Quien no llega a los 450 minutos no tiene percentil y no sale en el radar (se avisa bajo el gráfico); tampoco quien no tenga valor en alguno de los ejes visibles: nunca se rellena con 0.
- **Accesibilidad.** El SVG es `role="img"` con un `aria-label` que lista los valores y hay una tabla oculta a la vista (solo para lectores de pantalla) con los mismos números.

## Límites

- Es por temporada completa; no hay una comparación de un mismo jugador entre temporadas ni el historial de partidos entre los dos clubes (la siguiente mejora natural).
- Los puestos son entre los clubes que tienen dato con esos filtros; con «de local» o «de visita» a mitad de torneo hay pocos partidos por club.
- Dos clubes con colores parecidos no se confunden: la comparación usa dos colores fijos (azul y naranja) y no los colores del club.
- El promedio de la liga es el promedio simple de los clubes.
