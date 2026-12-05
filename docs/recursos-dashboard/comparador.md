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

## Límites

- Es por temporada completa; no hay una comparación de un mismo jugador entre temporadas ni el historial de partidos entre los dos clubes (la siguiente mejora natural).
- Los puestos son entre los clubes que tienen dato con esos filtros; con «de local» o «de visita» a mitad de torneo hay pocos partidos por club.
- Dos clubes con colores parecidos no se confunden: la comparación usa dos colores fijos (azul y naranja) y no los colores del club.
- El promedio de la liga es el promedio simple de los clubes.
