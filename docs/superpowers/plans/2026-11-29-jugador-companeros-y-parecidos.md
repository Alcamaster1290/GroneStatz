# Perfil del jugador: compañeros (asociación, resultados, química) y comparación con parecidos

> Plan, sin implementar. Para ejecutarlo: `superpowers:executing-plans` o `superpowers:subagent-driven-development`; un commit por tarea, probando cada una (regla del proyecto).

**Objetivo:** que la pestaña de Jugador (`/jugadores/[slug]`) muestre (1) con quién comparte cancha y cómo le va al equipo cuando juegan juntos y (2) cómo se compara con los jugadores parecidos, en posición (heatmaps) y en estadísticas.

**Arquitectura en una línea:** una tabla nueva del bundle con las métricas por pareja de compañeros (calculadas al construir, no en la petición), dos endpoints de lectura (`/teammates`, `/peers`) y tres secciones nuevas en la página que reemplazan al bloque «Próximamente».

**Tecnología:** la misma de siempre: parquet + DuckDB, FastAPI, Next.js SSR con componentes de cliente solo donde hay interacción.

---

## 1. Qué hay y qué no hay en los datos (medido, bundle 1.7.0, temporada 2026)

| Dato | Estado |
| --- | --- |
| Minutos, goles, asistencias, rating por jugador y partido (`player_match`) | Sí, 9.482 apariciones con minutos |
| Titular o suplente y posición media por partido (`average_positions`) | Sí, 9.456 de 9.482 (99,7 %) |
| Heatmap por jugador y partido (`heatmap_points`) | Sí, misma cobertura |
| Marcador, local/visita, tiros con xG por equipo y partido | Sí |
| Parecidos del jugador (`player_similarity`, 5 por jugador) y percentiles (`player_percentiles`) | Sí, 365 jugadores en 2026 |
| Compañeros de equipo | mediana de 24 por jugador; 3.497 parejas con 5 partidos juntos o más |
| **Pases entre dos jugadores, quién asistió a quién** | **No existe.** `shot_events` dice que un tiro fue «asistido» pero no por quién |
| **Minuto de entrada y salida de los cambios** | **No existe.** Solo `minutesplayed` y si fue titular |

Consecuencia que hay que decir en pantalla: la «química» en sentido estricto (cuánto se pasan el balón) no se puede medir con lo que tenemos. Lo que sí se puede medir son **tres señales distintas**, que se muestran por separado y no se funden en un número inventado:

1. **Asociación:** cuánto coinciden en la cancha y si ocupan la misma zona o se complementan.
2. **Resultados:** cómo le va al equipo cuando juegan juntos frente a cuando no.
3. **Sinergia estimada:** esa diferencia de resultados, corregida por la fuerza del rival y encogida hacia cero cuando hay pocos partidos.

Si más adelante se quiere la red de pases real, requiere un dato nuevo de la fuente. Eso no entra en este plan y habría que decidirlo aparte.

## 2. Supuestos que tomo salvo que digas otra cosa

1. **Alcance de «compañeros»:** los de su equipo en la temporada elegida (como todo el perfil), con al menos 5 partidos juntos de 20 minutos o más. Debajo de eso se muestran atenuados con su n, no ocultos.
2. **Minutos juntos:** estimados, porque no hay minuto de cambio. Un titular ocupa de 0 a sus minutos; un suplente, de (duración del partido − sus minutos) al final. Un suplente que luego sale queda aproximado. La pantalla lo dice.
3. **«Con y sin»:** se compara a nivel de partido (los dos jugaron 20 minutos o más, uno sin el otro, ninguno de los dos), porque no hay datos por minuto. Es una asociación, no una causa, y se escribe así.
4. **Corrección por rival:** los puntos y la diferencia de gol se miden sobre lo esperado por el Elo del propio partido (el mismo Elo con altitud del simulador). Así jugar contra los mejores no castiga a nadie.
5. **Parecidos:** los 5 de `player_similarity` (misma posición y temporada, perfil por 90 más cercano). No se toca el algoritmo de similitud.

## 3. Métricas

**Por pareja (jugadores A y B del mismo equipo y temporada), calculadas al construir el bundle:**

- `matches_together`, `minutes_together_est`, `share_of_a`, `share_of_b` (fracción de los minutos de cada uno que fueron con el otro).
- `starts_together`: partidos en que los dos fueron titulares (la señal más limpia de «juegan juntos»).
- Espacial: `avg_distance` entre sus posiciones medias en los partidos compartidos (unidades de la cancha, 0 a 100), `lane_gap` (diferencia de carril) y `heat_overlap` (similitud coseno entre sus dos heatmaps de la temporada, 0 a 1). Distancia corta y solapamiento alto = ocupan la misma zona; distancia larga con carriles distintos = se reparten el ancho.
- Resultados con y sin, cada grupo con su n: puntos por partido, diferencia de gol por partido, xG a favor y en contra por partido, y esos mismos puntos y goles **sobre lo esperado por el Elo**.
- `synergy`: (diferencia de goles sobre lo esperado juntos − sin ellos) encogida con `n / (n + 6)`, más un intervalo (bootstrap de partidos). Si el intervalo cruza el cero, la pantalla no dice «mejor» ni «peor».

**Por jugador y parecido:**

- Heatmap de la temporada de cada uno en la misma rejilla (10×10 que ya usa el perfil) y su similitud coseno con el del jugador.
- Mapa de diferencia: heatmap del jugador menos el promedio de sus parecidos, normalizados a 100 % cada uno.
- Estadísticas: por 90 y percentil del jugador, de cada parecido y el promedio de los parecidos (los percentiles ya existen en `player_percentiles`).

## 4. Datos y API

**Esquema 1.8.0 (solo añade tablas):**

- `player_pairs(season, team_id, player_id, mate_id, matches_together, starts_together, minutes_together_est, share_of_player, share_of_mate, avg_distance, lane_gap, heat_overlap, n_with, n_without_player, n_without_mate, pts_with, pts_without_player, pts_without_mate, gd_with, ..., synergy, synergy_low, synergy_high)`. Una fila por jugador y compañero (las dos direcciones), unas 7.000 por temporada: es pequeña, por eso se precalcula.
- `player_heat_grid` **no hace falta**: la rejilla se saca de `heatmap_points` como hace `player_heatmap`.

**Endpoints (en `gronestats/api/queries.py` y `app.py`):**

- `GET /v1/players/{id}/teammates?season=&min_matches=5` → compañeros ordenados por minutos juntos, con las métricas de arriba y sus fotos/escudos; `missing_reason` si no hay posición media o heatmap.
- `GET /v1/players/{id}/peers?season=` → el jugador y sus parecidos, cada uno con su rejilla de heatmap, su similitud de heatmap y sus percentiles por 90; más el promedio de los parecidos y el mapa de diferencia.

**Reglas que respetan la convención de ejes ya verificada:** `average_x` es profundidad (0 propio arco, 100 rival) y `average_y = 0` es la derecha del que ataca; el heatmap y los mapas de posiciones se dibujan con la misma función de orientación que `PositionPitch` y `Heatmap`, para que nada quede espejado.

## 5. Pantalla (`web/app/jugadores/[slug]/page.tsx`)

Las secciones nuevas van después de «Perfil de scouting», en este orden, y reemplazan al bloque «Próximamente»:

1. **«Con quién juega»** (`TeammatesNetwork.tsx`, cliente): cancha vertical con las posiciones medias de la temporada del equipo; el jugador resaltado, y una línea a cada compañero con grosor = minutos juntos y color = sinergia (verde, gris, rojo; gris si el intervalo cruza el cero). Al pulsar un compañero se despliega su ficha (misma mecánica de despliegue de «Posiciones en la cancha») y al lado una tabla ordenable.
2. **«Resultados juntos»**: por compañero, barras «juntos / sin él / sin el jugador» con puntos por partido y puntos sobre lo esperado, con su n visible y la frase de cautela («asociación, no causa»).
3. **«Frente a sus parecidos»** (`PeerHeatmaps.tsx` y `PeerStats.tsx`): fila de heatmaps pequeños (el jugador y sus 5 parecidos, con el % de similitud), el mapa de diferencia, y una tabla/barras de percentiles del jugador frente a cada parecido y el promedio. Enlace al comparador existente con los parecidos ya elegidos.

Accesibilidad y móvil: igual que las secciones actuales (lista con los mismos datos que el dibujo, foco de teclado, ancho mínimo por tarjeta).

## 6. Tareas (un commit cada una)

| # | Tarea | Archivos | Cómo se prueba |
| --- | --- | --- | --- |
| 1 | Minutos juntos estimados y cohortes con/sin | `gronestats/analysis/teammates.py`, `tests/test_teammates.py` | casos a mano: titulares, suplente que entra, suplente que sale, un jugador que nunca coincide |
| 2 | Puntos y goles sobre lo esperado por el Elo y sinergia con encogimiento e intervalo | mismo módulo, reutiliza `title_race` | Elo parejo da 0; ganar al favorito vale más que al débil; n chico encoge a 0 |
| 3 | Métricas espaciales (distancia, carril, solapamiento de heatmaps) | `gronestats/analysis/teammates.py` | dos jugadores con el mismo heatmap dan 1; heatmaps disjuntos dan 0 |
| 4 | Tabla `player_pairs` en el bundle (1.8.0) | `web_bundle/schema.py`, `build.py`, `tests/test_player_pairs_bundle.py` | tamaño, claves únicas, simetría de las dos direcciones, datos reales de 2026 |
| 5 | Endpoint `/teammates` | `api/queries.py`, `api/app.py`, `tests/test_api_player_teammates.py` | fixture sintético + comprobación con Eryc Castillo y sus compañeros reales |
| 6 | Endpoint `/peers` (rejillas, similitud, percentiles, diferencia) | idem, `tests/test_api_player_peers.py` | rejillas suman 1, el promedio excluye al jugador, un jugador sin parecidos responde con `missing_reason` |
| 7 | Tipos y helpers del front | `web/lib/types.ts`, `web/lib/teammates.ts` y sus `.test.ts` | Jest: orden, colores por intervalo, textos con n |
| 8 | Sección «Con quién juega» y «Resultados juntos» | `TeammatesNetwork.tsx`, `TeammateResults.tsx`, página | Chrome con datos reales (despliegue, orden, estados vacíos); `tsc`; humo |
| 9 | Sección «Frente a sus parecidos» | `PeerHeatmaps.tsx`, `PeerStats.tsx`, página | Chrome: orientación igual a la del heatmap del jugador |
| 10 | Documentación y humo | `docs/recursos-dashboard/scouting-jugadores.md`, `scripts/smoke_web.py`, `check_links.py` | suites completas, humo y enlaces |

Orden de dependencias: 1→2→3→4→5 y 4→6 en paralelo a 5; 7 espera a 5 y 6; 8 y 9 esperan a 7.

## 7. Riesgos y cómo se tratan

- **Confusión entre asociación y causa:** el texto de la sección lo dice y el color solo aparece cuando el intervalo no cruza el cero.
- **Muestras chicas** (suplentes, jugadores con pocos partidos): n siempre visible, atenuación y encogimiento; nunca un ranking de «mejor socio» con menos de 5 partidos.
- **Minutos estimados:** si un suplente luego sale, el solapamiento es aproximado; se declara y no se usa para decidir color, solo para ordenar.
- **Cobertura de posición media y heatmap:** el 0,3 % que falta se trata como «sin dato», no como cero.
- **Peso de la tabla y del tiempo de construcción:** unas 7.000 filas por temporada y un solo recorrido por temporada; no cambia el tiempo del build de forma apreciable.
- **Lo que no se puede prometer:** la red de pases. Queda dicho en la pantalla y en la documentación.

## 8. Decisiones tomadas (2026-11-29)

1. **Química = sinergia estimada según los resultados**, junto con la zona que comparten. No mide pases y la pantalla lo dice.
2. **Compañeros de toda la carrera**, con la temporada elegida como alternativa (mismo interruptor que «Posiciones en la cancha»). La tabla `player_pairs` lleva filas por temporada y una fila de carrera (`season = 0`).
3. **Parecidos:** los 5 de `player_similarity` se muestran primero como **sugeridos**; además se puede elegir a otros jugadores **de la lista corta** o con un **buscador general**. Como el comparador, solo de la misma posición (sus percentiles se calculan frente a su propia posición) y hasta 5 a la vez. El estado va en la URL (`vs=`, `buscar=`, `lista=`), igual que el resto de la web, así funciona sin JavaScript y se puede compartir.
