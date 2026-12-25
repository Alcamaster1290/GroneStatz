# Plan: responder en minutos «¿el equipo X jugó peor en la temporada A que en B?»

Escrito el 2026-12-05 a partir de un caso real: **«¿Universitario jugó peor en 2026 que en el tricampeonato 2023-2025?»**. El caso completo (informe y bitácora de fricciones) está en `docs/recursos-dashboard/casos/universitario-2026/`. Este plan fija qué construir, en qué orden y con qué criterio de aceptación. **Estado al 2026-12-05: E1-E6 y E8 construidos (§2b); E7 son datos y los lanza Alvaro.**

## 1. El problema, medido

Contestar esa pregunta a fondo costó **~45 llamadas a herramientas, 11 scripts y ~90 GET a la API**, repartidos así: el cálculo es barato; lo caro fue **descubrir esquemas, definir «partido jugado» y rehacer cruces a mano**. Lo que se reconstruyó cada vez:

| Reconstruido a mano | Veces repetido | Debería ser |
|---|---|---|
| Filas equipo-partido (local y visita, puntos, portería a cero) y el rival en espejo | 4 scripts | tabla `team_match` |
| Rango y z de una métrica dentro de la liga de la temporada | 3 | columnas de `team_season` |
| Puntos esperados (xPts) desde el xG | 2 | columna de `team_match` |
| Entrenador por partido (solo en las fichas, con variantes de nombre) | 2 | tabla `coach_matches` de Liga 1 |
| Penales a favor y en contra, y el % de paradas sin penales | 2 | columnas de `team_season` y `player_season` |
| Estado del marcador (minutos ganando/empatando/perdiendo) | 1 | columnas de `team_match` |
| Formación de cada partido (cruce frágil por `team_id`) | 2 | ya corregida (ver §2) |

Y dos errores de datos: `lineups.team_id` con otra numeración (la consulta de equipo mostraba formación en 3 de 35 partidos de 2025 y, según el agente, en algunos casos la del rival; mi primer análisis cayó en ese cruce) y los puntos del bloque «Probabilidad de campeonar» sin sanciones, que contradecían la tabla de la misma página.

## 2. Ya hecho (2026-12-05)

| Arreglo | Commit | Evidencia |
|---|---|---|
| La formación toma el equipo de su partido (`align_lineup_teams`); la fixture usa otra numeración para que la prueba lo detecte | `2054e41` | Formaciones de Universitario en la API: 7/8/8/3 de 36/36/34/35 → 36/36/34/35 completas; un partido comprobado a mano (Comerciantes–Universitario, 3-1-4-2 de visita) |
| `points` de la última fecha de un torneo terminado incluye la sanción | `957cda8` | Diferencias bloque contra tabla oficial: 2026, 2022 y 2023 (9 combinaciones) → ninguna |
| `/liga/{temporada}/acumulada` en minúsculas deja de dar 404 | `0a106c6` | 200 en minúsculas, 404 en un torneo inexistente; 419 tests de jest |

## 2b. Construido después del plan (esquema 1.13.0 → 1.15.0)

| Entrega | Qué quedó | Evidencia medida con el release real |
|---|---|---|
| E1 `team_match` | 3.236 filas equipo-partido (`analysis/team_tables.py`) | Universitario: GC 1,26, xGA 1,12, penales en contra 2/2/3/10, portería a cero 26 % en 2026; puntos por equipo = tabla sin sanciones |
| E2 `team_season` + `GET /v1/teams/{id}/seasons` | valor, puesto y z por liga y temporada (7.670 filas) | una llamada devuelve las cifras del caso |
| E3 `coach_matches` + `coaches` + `/seasons/{s}/coaches` | 3.140 de 3.246 equipo-partidos (96,7 %); huecos en `known_gaps` | Universitario 2026: Rabanal 10 (1,80 pts, xGA 1,08), Araujo 5, Cúper 11, Bustos 7 y 1 sin ficha: igual que el caso |
| E4 `goalkeeper_season` + `/seasons/{s}/goalkeepers` | paradas con y sin penales; 85 de 3.170 filas de arquero fuera (dos arqueros, sin tiros o menos de 90') | Romero 2026 solo liga: 79/108 = 73,2 % con penales y 77,5 % sin ellos |
| E5 club contra sí mismo | `a=2305@2024&b=2305@2026`; API con `season_a`/`season_b`, misma respuesta sin ellos | pruebas de API y de jest; **sin medir en navegador** (extensión no conectada) |
| E6 `team_level` | nivel por temporada (cortes 4/4/6/4 de la liga de 18, en proporción) y cabecera «Nivel X en {año}» | 2022: 8 partidos de Universitario «contra Descenso», no 18; 62 de 175 partidos cambian de etiqueta |
| E8 `analysis/season_compare.py` + `GET /v1/teams/{id}/compare-seasons` | receta fija con veredicto, tres partes de la brecha y informe en Markdown | Universitario 2026 vs 2023-25: «SÍ, peor», DG −0,67 (IC95 −1,35 a −0,03), partes 27/38/35 % |

Correcciones al criterio de aceptación: (1) el «73,9 % sin penales» de E4 mezclaba dos cifras: Romero no paró ningún penal, así que sin ellos su porcentaje sube (77,5 %); el 73,9 % es su cifra **con** penales incluyendo la final (82/111). (2) El `z` de `team_season` usa la desviación poblacional; el informe del caso usó la muestral (z de 2026: 1,10 contra 1,1 y similares): el signo y el orden no cambian. (3) Con IC95 pegado al cero (Sporting Cristal 2026 vs 2023-25) el veredicto depende de la semilla; la API lo marca `borderline`.

## 3. Qué construir, en orden

Cada entrega tiene su criterio de aceptación. El orden es por **trabajo ahorrado por pregunta** y por riesgo bajo.

### E1. Tabla `team_match` (una fila por equipo y partido)
- Columnas: temporada, torneo, fecha, rival, local/visita, GF, GC, puntos, portería a cero, xG, xGA (propio y del proveedor), tiros, tiros al arco, tiros en el área a favor y en contra, penales a favor y en contra, **xPts**, días de descanso, y los minutos ganando/empatando/perdiendo.
- Se calcula en el build (`web_bundle`), no en la consulta, y la API la sirve.
- Aceptación: para toda la liga, `sum(puntos)` coincide con `standings` (con sanciones aparte) y `sum(GF)` con `matches`; prueba con la fixture.

### E2. Tabla `team_season` y endpoint `GET /v1/teams/{id}/seasons?metrics=...`
- Una fila por (equipo, temporada, torneo ∈ Apertura, Clausura, Acumulada). Cada métrica con **valor, puesto y z dentro de la liga de esa temporada** (corrige el sesgo de comparar años con 18 y 19 equipos).
- Incluye: pts/PJ, GF, GC, DG, xG, xGA, **xG y paradas sin penales**, penales, portería a cero, local/visita, xPts, edad ponderada, % de minutos de continuidad respecto de la temporada anterior y entrenadores con sus partidos.
- Aceptación: la pregunta del caso se contesta con **una llamada**; cada cifra coincide al céntimo con `10_resultados.py` y `20_subyacente.py` del caso de referencia.

### E3. `coach_matches` de Liga 1 en el release
- Ya existe para Liga 2 y 3 (`competiciones/web/current`). Hay que normalizar variantes de nombre (Fossati/Fosatti/Fossatti, Compagnucci/Campagnucci) con una tabla de alias, como la de jugadores.
- Aceptación: los 178 partidos de Universitario 2022-2026 con entrenador; los que falten (7 de 2025 por fichas ausentes, 1 de 2026) quedan declarados en `known_gaps`.

### E4. Arqueros
- `player_season`: tiros al arco recibidos, goles recibidos, % de paradas **con y sin penales**.
- Aceptación: Diego Romero 2026 = 73 % en partidos completos (79 de 108), y la cifra sin penales sale en la misma fila.

### E5. Comparar un club consigo mismo entre temporadas
- Comparador de clubes: `a=2305@2024&b=2305@2026`. Hoy no permite el mismo club dos veces.
- Aceptación: medida en el navegador a 390, 768 y 1280 px; sin desbordes.

### E6. Nivel del rival por temporada
- `/history` y la página de equipo etiquetan al rival con `teams.level` (el actual) para todos los años: en 2022, 18 de 36 partidos de Universitario aparecen «contra Descenso». Calcular el nivel por temporada (p. ej. tercio de la tabla final de esa temporada) y no la etiqueta fija.
- Aceptación: una tabla de nivel por (equipo, temporada) y prueba de que cambia entre años.

### E7. Datos que faltan (no son código)
- Copa Libertadores 2025-2026 y Sudamericana en el mismo formato (hoy solo hay 2022 y 2024 en xlsx) para medir carga de calendario.
- Lesiones y sanciones de jugadores.
- Elo **previo** al partido (hoy hay que desplazar `title_probability` por `k`) y comparable entre temporadas.
- xG y tiros de 2020-2021 (solo existen resultados, goles, tarjetas y alineaciones en las fichas).

### E8. Receta estándar para esta pregunta
Un módulo `gronestats/analysis/season_compare.py` (o una skill) que aplique **siempre** el mismo método, para que dos analistas den la misma respuesta:
1. Base: fase regular, por partido; fase final aparte.
2. Partido jugado = marcador no nulo y estado fuera de anulado, cancelado y aplazado (no `status`, que viene nulo en 2024-2025).
3. Comparar contra la media de las temporadas de referencia **y** contra la liga de cada año (z).
4. Intervalos: bootstrap del 95 % y prueba de permutación; decir cuándo la diferencia no se distingue del azar.
5. **Descomponer la brecha de goles en contra en tres partes**: penales, xGA sin penales y definición/portería sin penales. Nunca dar un reparto de dos partes que mezcle penales.
6. Medir el azar: puntos reales menos xPts de cada temporada.
7. Veredicto con regla fija (ver §4).

## 4. Regla de veredicto (para no contradecirse entre analistas)

«Jugar peor **como equipo**» se mide en este orden:
1. **Diferencia de gol por partido** (la medida natural de equipo). Si el IC95 de la diferencia no cruza el cero → **SÍ** (o **NO**, según el signo).
2. Si cruza el cero, mirar **xG diferencia** (rendimiento subyacente). Si tampoco decide → **EN PARTE**, diciendo en qué componente (ataque o defensa) hay diferencia significativa.
3. Los **puntos** solos no deciden: con 34-36 partidos son ruidosos. Se dan siempre, con su IC, pero no son el criterio.

Aplicado al caso: DG 2026 contra 2023-25 = −0,67 por partido (IC95 −1,34 a −0,02), significativo → **SÍ, peor como equipo**, por la defensa; el ataque es igual; los puntos por sí solos (−0,39; IC −0,87 a +0,09) no son concluyentes.

## 5. Correcciones de la revisión en frío (a aplicar al informe del caso)

Un segundo agente rehízo las cifras desde cero y **coinciden todas**. Corrigió la lectura, no los números:
1. El reparto «65-75 % ocasiones / 25-35 % definición» lo inflan los penales. La brecha de GC (+0,656) es: penales +0,178 (27 %), xGA sin penales +0,249 (38 %), definición y portería sin penales +0,228 (35 %). Sin penales, el reparto es ~50/50.
2. Los 10 penales de 2026 están cerca de la media de la liga (7,06 por equipo; P(≥10) ≈ 18 %). Lo atípico fueron los 2-3 del tricampeonato (P(≤2) ≈ 3 %). **Parte de la brecha es regresión a la media, no una falla nueva.**
3. El «percentil 98» del salto de xGA depende de los penales: sin ellos es el percentil 90. Y U fue 2.º de la liga en xGA sin penales (0,893): sigue siendo una defensa de élite relativa.
4. El % de paradas incluye penales. Sin ellos: 73,9 % (7.º de la liga) contra 78,8-84,5 % antes.
5. 2020-2021 no son homogéneos (burbuja de pandemia, casi todo en Lima). «2026 vuelve al nivel de 2020-2022» solo se sostiene en puntos y en la z de la diferencia de gol; en defensa, 2026 está peor que 2022 (GC 1,26 contra 0,81).
6. Puesto en goles en contra de 2026: «5.º» solo con desempate (empata a 43 con otro equipo).
7. Dos hipótesis de mi primer análisis eran falsas y están corregidas: Aldo Corzo **sigue en el club** (289 minutos de liga); y el esquema de 3 o 5 atrás vale para 2023-2026, **no para 2022** (sobre todo 4-2-3-1).

## 6. Pendiente sin arreglar (sin esconderlo)

| Pendiente | Gravedad | Por qué no se hizo |
|---|---|---|
| Página del equipo sin opción «Acumulada» en el estilo de juego | Baja | Es función nueva, no un fallo: la API ya la admite y el valor por defecto es explícito |
| `/history` con etiqueta fija de nivel | Media | Necesita E6 (dato nuevo) |
| Comparador no admite el mismo club dos veces | Baja | Función nueva: E5 |
| 4 filas de `lineups` huérfanas (2 partidos de 2022, Alianza Universidad–Garcilaso, que no están en `matches`) | Baja | Su id ya es correcto; falta decidir si ese partido es de un play-off que debe entrar |
| Minutos de `/players` distintos de `player_stints` en 2 casos (J. Villamarín 2022, G. Costa 2024) | Baja | Sin verificar: probablemente minutos con otro club |
| `title-odds` de la acumulada 2023 termina con p=0 para el campeón (definió en la final) | Baja | Semántica: «primero de la tabla», sin cambio de dato |

## 7. Triaje de este plan

- E1-E2: **grande** (contrato entre build y API, esquema nuevo del release): reparto en agentes (build, API, pruebas), crítico en frío, suite completa y reconstrucción del release.
- E3-E4: **mediano** cada una.
- E5-E6: **mediano**; E5 con medición en navegador.
- E7: datos; las descargas de DeChalaca y SofaScore las lanza Alvaro.
- E8: **mediano**; depende de E1-E2 para tener sentido.

**Orden sugerido:** E1 → E2 → E8 (con ellas, la pregunta ya sale en una llamada y con método fijo) → E3 → E4 → E5 → E6. Medida de éxito: repetir la pregunta de Universitario en **menos de 10 llamadas y sin scripts propios**, con las mismas cifras del caso de referencia.
