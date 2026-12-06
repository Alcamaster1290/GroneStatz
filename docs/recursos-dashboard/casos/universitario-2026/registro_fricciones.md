# Registro de fricciones: «¿Universitario jugó peor en 2026 que en 2023-2025?»

Bitácora honesta del proceso, para diseñar un sistema que responda este tipo de preguntas más rápido. Orden de magnitud total: unas 45 llamadas a herramientas, 11 scripts y ~90 GET a la API o a la web. El cálculo es barato; el coste estuvo en descubrir los esquemas y en los cruces.

## 1. Etapas y coste

| Etapa | Llamadas aprox. | Qué costó |
|---|---|---|
| Descubrir esquemas (27 parquets del release + 6 de fichas por año + documentación) | 6 | Ningún diccionario de columnas en un solo sitio; tuve que imprimir las columnas de todo |
| Definir «partido jugado» y la base | 3 | `status` y `tournament` nulos en 2024-2025, anulados, adjudicados y fase final en otra tabla (`final_matches`) |
| Resultados 2020-2026 (B) | 3 | 2020-2021 solo en fichas, con nombres de club en texto («Universitario», «Cristal», «Boys») y fases distintas por año |
| Subyacente (C) | 4 | Ensamblar `team_match_stats` + `team_stat_values` (pivot de 49 claves) + `team_cards` + rival en espejo; reconstruir el estado del marcador desde `match_incidents` |
| Contexto (D) | 2 | El Elo de `title_probability` no trae el valor previo al partido (hay que desplazar por `k`); altitud por nombre de estadio |
| Plantilla y entrenadores (E) | 3 | Entrenador solo en fichas; cruce por fecha ±1 día + condición + marcador; normalización manual de variantes |
| Web y API (F) | 8 | Rutas con mayúsculas, valores por defecto ocultos (`style` = Clausura), páginas que no permiten comparar entre temporadas |
| Prensa (G) | 3 | Búsquedas rápidas |
| Informe | 2 | — |

## 2. Lo que tuve que reconstruir a mano

1. **Filas equipo-partido en formato largo** (local y visita, puntos, portería a cero) y el **rival en espejo** de cada métrica. Lo repetí en cuatro scripts. Es la consulta más repetida.
2. **Rango y z de una métrica dentro de la liga de esa temporada.** `compare/clubs` lo hace para una temporada y dos clubes, pero no hay forma de pedir «U en 2022...2026, métrica X, puesto en la liga».
3. **Puntos esperados (xPts)** por partido a partir del xG. No existe en el release ni en la API.
4. **Estado del marcador** (minutos ganando, empatando y perdiendo; goles en cada estado) a partir de `match_incidents`.
5. **Entrenador por partido.** No está en el release; vive solo en las fichas por temporada, con variantes (Fossati/Fosatti/Fossatti, Compagnucci/Campagnucci, Ángel/Ángel David/Franco Comizzo, Gregorio Elso Pérez/Gregorio Pérez). Quedaron sin cruzar 1 partido en 2023, 7 en 2025 (faltan fichas: 28 de 35) y 1 en 2026 (U 3-0 Los Chankas, 23-08).
6. **Formación de U por partido:** cruce de `lineups` por (temporada, `match_id`, lado) con local y visita de `matches`.
7. **Arqueros:** posición por moda de `player_match.position`, minutos en `player_stints` y tiros al arco recibidos desde `shot_events`. No hay un «% de paradas por arquero» preparado.
8. **Altas y bajas entre temporadas** por minutos.
9. **Serie 2020-2021** completa desde las fichas, sin id de equipo (solo nombre).

## 3. Tablas o endpoints que faltaban o estaban mal

### Errores verificados
- **`lineups.team_id` no usa la numeración de `matches` en 2022-2025.** Solo coincide en el 15,5 %, 20,1 %, 32,4 % y 41,9 % de las filas; en 2026, en el 97,1 %. Hay 60 partidos con el mismo `team_id` en ambos lados y 73 filas con 2305 en partidos donde U no juega. Universitario aparece como 3227 en 2024-2025. Comprobación: `07_lineups_trap.py`.
  - **Efecto en la web:** `gronestats/api/queries.py:493` filtra `lineups` por `team_id`, así que `/v1/teams/2305/seasons/{s}/matches` y la página `/equipos/2305-universitario` muestran formación en solo 7/36 (2022), 8/36 (2023), 8/34 (2024) y 3/35 (2025) partidos. En cada año 2022-2024 una de ellas es la del rival. 2026 está bien (34/34). Cualquier otro club se ve igual de afectado. No lo corregí.
- **Puntos sin sanciones en el bloque «Probabilidad de campeonar»** de `/liga/{s}/Acumulada`, frente a la tabla de la misma página, que sí aplica `ajustes_tabla.csv`. En 2026: UTC 27 frente a 17, Sport Boys 47 frente a 43, ADT 33 frente a 32, FC Cajamarca 31 frente a 29. En 2022: Alianza 75 frente a 77, Sport Boys 39 frente a 32. En 2023: Mannucci 44 frente a 47, Grau 38 frente a 41. Comprobación: `53_pages_check.py`.
- **`/history` y la página del equipo clasifican al rival con la etiqueta fija actual** (`teams.level`) para todas las temporadas: en 2022, 18 de los 36 partidos de U figuran «contra Descenso». La tabla «Por temporada · nivel del rival» no compara años de verdad.
- **`/v1/teams/{id}/seasons/{s}/style` sin `tournament` devuelve el Clausura**, no la temporada. La página del equipo solo ofrece Apertura y Clausura y nunca muestra la temporada entera.
- **`/liga/{s}/acumulada` en minúsculas da 404**; solo funciona `Acumulada`. Es frágil para enlaces escritos a mano.
- En `title-odds`, «Acumulada 2023» termina con p=0 para U, que fue campeón (en la final). Semánticamente es «primero de la tabla», pero se presta a malinterpretar.
- Bloque «Fechas 11–14» con 5 partidos en el estilo del Clausura 2026 (la etiqueta por rondas no refleja el partido jugado fuera de orden).
- La ficha de la ida del play-off 2026 dice «árbitro: sin dato».
- Minutos distintos entre `/players` y `player_stints` en 2 casos (J. Villamarín 2022: 566 frente a 303; G. Costa 2024: 844 frente a 455). Probablemente son minutos con otro club en la misma temporada.

### Huecos de datos
- **`matches.status` y `tournament` nulos en 2024-2025.** Hay que inferir «jugado» por el marcador.
- **Sin entrenador ni minutos exactos por partido en el release.** `player_stints` existe y es bueno (fuente SofaScore; 38 filas estimadas), pero el entrenador falta.
- **No hay xG ni tiros en 2020-2021**, y 2022 tiene 44 partidos de la liga sin tiros.
- **No hay datos de Copa Libertadores 2025-2026 en disco** (solo 2022 clasificación y 2024 grupos, en xlsx). No se puede medir la carga de calendario.
- **No hay lesiones ni sanciones de jugadores** (para el «con/sin jugador» hay que adivinar por qué alguien no jugó).
- **No hay una dificultad de calendario ajustada** (Elo previo al partido) ni un Elo comparable entre temporadas: la media del Elo de los rivales deriva de un año a otro.

## 4. Cruces frágiles

- Fichas ↔ release: sin id común. Usé fecha ±1 día + local/visita + marcador. Falla si faltan fichas (2025) o si hay dos partidos con el mismo marcador en días seguidos (no ocurrió).
- Altitud por (estadio, ciudad) en texto: 3 partidos de U sin estadio (2022, 2023 y 2025); `venues` tiene duplicados con acentos distintos («Union Tarma» y «Unión Tarma»).
- Posición del jugador: `player_match.position` cambia (Andy Polo aparece como M hasta 2025 y como D en 2026). Clasificar «defensas» depende de esto.
- Goles por minuto: los incidentes no distinguen el añadido del primer tiempo (45+x) del 46' en los tramos.

## 5. Lo que habría ahorrado más trabajo

1. **Una «ficha comparativa de equipo por temporada»**, como tabla `team_season` y endpoint `/v1/teams/{id}/seasons?metrics=...`. Una fila por (equipo, temporada, torneo ∈ {Apertura, Clausura, Acumulada, Fase final}) con: PJ, pts, GF, GC, portería a cero, local/visita, xG/xGA (propio y del proveedor), xPts, tiros a favor y en contra, ocasiones claras, penales a favor y en contra, % de paradas, puesto y z en la liga para cada métrica, edad ponderada, % de minutos de continuidad y entrenadores (con PJ). Con eso, la pregunta se responde en una llamada; aquí costó 11 scripts.
2. **Comparador de un club consigo mismo entre temporadas** en la web (`/comparador/clubes?a=2305@2024&b=2305@2026`).
3. **`coach_matches` para la Liga 1** en el release (ya existe para Ligas 2 y 3 en `competiciones/web/current`), con nombres normalizados.
4. **Corregir `lineups.team_id`** (o derivarlo siempre de `side` + `matches`) y añadir una prueba que compruebe `team_id ∈ {home_id, away_id}`.
5. **Partidos por equipo en formato largo** (`team_match`), con rival en espejo y estado del marcador precalculado.
6. **xPts y descomposición GC − xGA** por partido en `team_match_stats`.
7. **Arqueros:** `player_season` con tiros al arco recibidos, goles recibidos y % de paradas por portero.
8. **Copa Libertadores 2025-2026** en el mismo formato, y días de descanso que incluyan copas.

## 6. Hipótesis del encargo: qué se confirmó y qué no

- Confirmado: pts/PJ 1,69/2,03/2,26/2,26/1,79; GC 0,81/0,61/0,50/0,71/1,26; xGA 0,92/0,72/0,71/0,66/1,12; xPts 1,63*/1,86/1,85/2,11/1,68 (*2022: 1,63, no 1,59); diferencia de GC +0,66 (IC95 +0,28 a +1,04); xGA de visita 1,55; 10 penales en contra (2/2/3); ~41 % de la brecha de xGA por penales; portería a cero 26 % frente a 46-59 %; caída de duelos de Riveros y Di Benedetto; 4 entrenadores en 2026 (Rabanal 10, Araujo 5, Cúper 11+1, Bustos 7).
- **Corregido:** «Corzo ya no está» es falso. Aldo Corzo sigue en el club, con 289 minutos de liga y titular en la ida del play-off (expulsado), aunque perdió la titularidad. Britos sí se fue.
- **Corregido:** «casi siempre 3 o 5 atrás en todos los años» es falso para 2022 (sobre todo 4-2-3-1). Es cierto para 2023-2026.
- **Matizado:** el % de paradas de Diego Romero me sale 73 % en partidos completos (79 paradas de 108 tiros al arco), no el 71 % de la hipótesis; no reproduje ese método. El equipo paró el 70 %.
- **Añadido:** 2026 está al nivel de 2020-2022. El tricampeonato fue el pico, no la norma.
