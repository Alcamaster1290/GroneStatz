# Estilo de juego del equipo por bloques de cinco partidos

Sección «Estilo de juego» de la página de cada equipo (`/equipos/{id}`), para el torneo elegido. API: `GET /v1/teams/{id}/seasons/{temporada}/style?tournament=` (`Apertura`, `Clausura` o `Acumulada`; por defecto `Clausura`). Cálculo: `gronestats/analysis/style.py` (módulo puro).

## Qué se mide

Los partidos jugados del torneo, por fecha, se agrupan en **bloques consecutivos de cinco** (el último puede quedar corto y la web lo marca «incompleto»). Cada bloque trae, por partido:

| Cifra | De dónde sale |
|---|---|
| Puntos por partido, goles a favor y en contra | Marcadores (cuentan todos los partidos del bloque) |
| xG a favor y en contra | `team_match_stats.xg`: el xG propio del modelo, el mismo que suma la página del equipo (comprobado con el Clausura 2026 de Sport Huancayo: 35,15 en 17 partidos de las dos formas) |
| Posesión, tiros a favor y en contra, faltas | `team_match_stats` del equipo y del rival |
| Pases | Precisos ÷ pases, sobre el **total** del bloque (no el promedio de los porcentajes de cada partido) |
| Figura | El jugador con mejor valoración media del bloque entre quienes jugaron **al menos dos partidos de 45 minutos o más**; desempata quien jugó más partidos y luego el menor id |

Las cifras de equipo se promedian solo entre los partidos que tienen estadísticas de equipo (`with_stats`); si faltan, la página dice de cuántos partidos salen, y si no hay ninguna muestra solo puntos y goles. No cuentan los partidos anulados ni los adjudicados por la federación.

Debajo de cada valor de puntos, posesión y pases va la **diferencia con el torneo entero**, sin colores de mejor o peor: con cinco partidos una cifra sube y baja por azar (un partido de 70 % de posesión mueve el bloque), así que la referencia está a la vista. La fila «Torneo» cierra la tabla.

## Límites

- Es una descripción de cómo jugó el equipo en cada tramo, no una medición de «estilo» (no distingue presión, juego directo ni posicional) ni una explicación de por qué cambió.
- En la «Acumulada» un bloque puede cruzar del Apertura al Clausura; se llama «Bloque n» porque las fechas reinician en cada torneo.
- El estilo **por director técnico** no está hecho: los técnicos que trae el maestro de la fuente principal no son fiables (casi todos los clubes aparecen con un solo técnico en las 34 fechas) y se contrastarán con otra fuente antes de publicar nada por técnico.
