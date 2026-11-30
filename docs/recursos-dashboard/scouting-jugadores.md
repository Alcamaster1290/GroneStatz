# Jugadores y scouting: definiciones y límites

Hecho el **2026-11-28**. Código: `gronestats/analysis/player_metrics.py` (catálogo de métricas y constantes), `gronestats/analysis/player_scouting.py` (cálculo) y `gronestats/web_bundle/build.py` (`build_player_scouting`). Pruebas: `tests/test_player_scouting.py`, `tests/test_web_bundle.py` y `tests/test_api_players.py`.

## Qué se publica (esquema 1.3.0 del bundle)

| Tabla | Clave | Contenido |
|---|---|---|
| `player_season` | temporada, jugador | totales de la temporada: partidos, titularidades, minutos, nota media, edad, estatura, rol y 41 estadísticas (goles, asistencias, xG propio, tiros, pases clave, pases, regates, entradas, intercepciones, duelos, atajadas…) |
| `player_percentiles` | temporada, jugador, métrica | valor por 90 (o porcentaje) y percentil frente a su rol |
| `player_similarity` | temporada, jugador, lugar (1 a 5) | los cinco jugadores más cercanos y su índice de similitud |

API: `GET /v1/seasons/{temporada}/players` (índice con filtros), `GET /v1/seasons/{temporada}/player-leaders` (listas de televisión) y `GET /v1/players/{id}/scouting`. Web: `/jugadores`, `/jugadores/lista` y el bloque «Perfil de scouting» de la ficha.

## Líderes de la temporada

`GET /v1/seasons/{temporada}/player-leaders` devuelve las listas de la pantalla «Jugadores» en dos grupos. **Ataque y juego**: goles, asistencias, goles + asistencias, xG, tiros al arco, pases clave y valoración media (900 minutos o más). **Defensa y portería**: quites, despejes, atajadas y vallas invictas. Cada lista trae sus primeros `limit` jugadores y su campo `group` («ataque» o «defensa»).

| Lista | Qué cuenta |
|---|---|
| Quites | Entradas totales de la temporada (`tackles`, la estadística `totalTackle` de la fuente), todos los jugadores |
| Despejes | Despejes totales (`clearances`), todos los jugadores |
| Atajadas | Atajadas totales (`saves`), solo arqueros |
| Vallas invictas | Partidos en que el arquero jugó 60 minutos o más como arquero (`position = G`) y su equipo no recibió gol; solo arqueros. Se calcula desde las alineaciones y el marcador (módulo `gronestats/analysis/clean_sheets.py`) porque la fuente no la trae por jugador. No cuentan los partidos anulados ni los adjudicados por la federación |

Una lista cuya estadística la temporada no registró sale vacía, no con ceros. Comprobado en 2026 contra las listas de la transmisión (Apertura y Clausura): las atajadas (122, 121, 121, 116, 111) y las vallas invictas (14, 13, 12, 10, 9) coinciden, los despejes coinciden salvo uno (233 contra 232 de Agustín Gómez) y los quites difieren en 1 o 2 (96, 86, 86, 79, 73 contra 96, 87, 85, 78, 75): la fuente suma por temporada de otra forma que nuestro detalle por partido. Las vallas invictas dan el mismo ranking con cualquier mínimo de minutos entre 1 y 90.

## Vallas invictas por jugador (2026-11-30)

`GET /v1/players/{id}/clean-sheets?season=` (sin `season`, toda la carrera) y la sección «Vallas invictas» de la ficha, que se muestra solo a arqueros, defensas y mediocampistas (rol de la temporada que se mira; un delantero no la defiende). La cuenta es la de la lista de líderes (módulo `gronestats/analysis/clean_sheets.py`) pero para cualquier puesto: partido jugado y no anulado ni adjudicado, con **60 minutos o más** del jugador en la cancha y el equipo sin gol en contra.

La ficha muestra cuatro cifras y el detalle partido a partido:

- **Vallas invictas** (x de n partidos con 60+ minutos) y **goles recibidos con él** por partido.
- **Sin él**: lo mismo para los partidos del equipo en que no jugó. Solo cuentan los partidos entre su primer y su último partido con ese equipo en la temporada (no es «sin él» lo anterior a su llegada ni lo posterior a su salida). Los partidos con menos de 60 minutos no son ni con ni sin él y se cuentan aparte. Si el equipo no jugó sin él, no hay comparación y la ficha lo dice.
- La tabla «Por temporada» suma la columna «Vallas».

Límites: la valla es del equipo, no del jugador (pesan el rival, la sede y el resto de la defensa), y un titular fijo casi no tiene partidos «sin él»: con menos de 5 la cifra se atenúa y se marca «muestra chica». Es una comparación descriptiva, sin veredicto. Con 60 minutos o con otro mínimo entre 1 y 90 el ranking de arqueros de 2026 es el mismo; para los demás puestos no se probó otro mínimo.

## Reglas del cálculo

- **Fuente.** `Player Stats` de SofaScore (capa staging, 64 estadísticas por jugador y partido) y los tiros con xG propio. Los minutos salen de `player_match` (curated): en 2025 SofaScore no trae los minutos de 1 106 filas con estadísticas completas y esa capa los completa. Con esa corrección, los goles y asistencias suman lo mismo que `player_match` en las cinco temporadas (2026: 845 goles y 571 asistencias).
- **Ceros omitidos.** SofaScore omite las estadísticas en cero. Goles y asistencias nulos de quien jugó son 0. Las demás son 0 solo en partidos con detalle (hay `touches`); en un partido sin detalle son un dato ausente y esos minutos no entran en el por 90.
- **Estadística no registrada.** Una estadística existe en una temporada solo si al menos el 15 % de las filas de quien jugó la trae (las de arquero se miden entre arqueros, el resto entre jugadores de campo). Si no, el total es nulo y la métrica no aparece. No hay ceros inventados.
- **Goles sin minutos.** En 2022 hay 98 goles y 58 asistencias en filas sin minutos registrados (en 2023, 9 y 10). Cuentan en el total, igual que en el resto de la web, y no en el por 90 (que usa `goals_timed` y `assists_timed` con sus minutos).
- **Tiros y xG.** Salen de los tiros con xG propio, sin autogoles ni tandas de penales; «al arco» es gol o atajada; el xG sin penales quita los penales (constante). En 2022 faltan los tiros de 44 de 342 partidos: sus minutos no cuentan en el por 90 de tiros y xG, y la web avisa que los totales de esa temporada están incompletos.
- **Edad.** Al 1 de julio de la temporada, desde la fecha de nacimiento de SofaScore.
- **Rol.** La posición (G, D, M o F) que SofaScore declara con más minutos en la temporada; no hay una posición más fina en todas las temporadas. Es la posición *en los partidos*, que puede no coincidir con la que figura en su perfil (por ejemplo, un extremo que aparece como mediocampista).
- **Percentil.** Se compara con los jugadores del mismo rol y temporada que jugaron al menos 450 minutos (unos cinco partidos completos) y con datos de esa métrica; con menos de 4 jugadores no se calcula. Es `(menores + ½ iguales) / n`, de modo que nunca da 0 ni 100 (la web muestra de 1 a 99). Más alto siempre es mejor: en las métricas donde menos es mejor (veces despojado, faltas cometidas, goles recibidos) el percentil se invierte, pero el valor mostrado no. Quien no llega a los 450 minutos ve sus cifras sin percentil.
- **Jugadores parecidos.** Entre los elegibles de su rol y temporada: distancia euclidiana entre las métricas del rol estandarizadas (z) dentro del grupo; un dato ausente cuenta como el promedio del grupo; hacen falta al menos tres métricas. El índice de similitud es `100 × (1 − dif / 2)`, con `dif` la diferencia media por métrica en desviaciones estándar (100 = perfil idéntico, 0 desde 2). Es un índice para ordenar, no una probabilidad. No se busca entre temporadas.

## Perfil por rol

| Rol | Métricas |
|---|---|
| Delantero (12) | goles, xG sin penales, tiros, tiros al arco %, asistencias, xA, pases clave, regates ganados y %, veces despojado, duelos aéreos ganados, faltas recibidas |
| Mediocampista (13) | xG sin penales, tiros, asistencias, xA, pases clave, pases, precisión de pases, conducciones progresivas, regates ganados, entradas + intercepciones, recuperaciones, duelos ganados %, veces despojado |
| Defensa (12) | entradas, intercepciones, despejes, bloqueos, recuperaciones, duelos aéreos ganados y %, duelos ganados %, precisión de pases, pases largos precisos %, conducciones progresivas, faltas cometidas |
| Arquero (7) | atajadas, porcentaje de atajadas, goles recibidos, centros atrapados, salidas del arquero, precisión de pases, pases largos precisos % |

## Qué métricas existen en cada temporada

Todas las del perfil, solo en **2026**. Antes faltan:

| Temporada | Faltan (SofaScore no las registró) |
|---|---|
| 2022 y 2023 | xA (delanteros y mediocampistas), conducciones progresivas (mediocampistas y defensas), recuperaciones (mediocampistas y defensas), porcentaje de atajadas y goles recibidos (arqueros) |
| 2024 | lo anterior, más bloqueos (defensas) y salidas del arquero |
| 2025 | xA, conducciones progresivas, bloqueos, porcentaje de atajadas y goles recibidos |

Jugadores con al menos 450 minutos por temporada (los grupos de comparación): 2026 tiene 26 arqueros, 127 defensas, 147 mediocampistas y 65 delanteros; las otras temporadas son del mismo orden.

## Límites y deudas

- Es por temporada completa (Apertura y Clausura juntos). No hay percentiles por torneo ni por rango de fechas.
- Las cifras se comparan dentro de una temporada: lo que SofaScore registra cambió entre años (más detalle en 2026), así que no se comparan percentiles ni totales de métricas de detalle entre temporadas.
- El rol de cuatro grupos mezcla perfiles distintos (extremos y puntas, pivotes y volantes ofensivos). Refinarlo con `average_positions` o los heatmaps es el siguiente paso natural.
- Las tarjetas por jugador siguen sin existir (no vienen en `Player Stats`; ver `plan-datos-faltantes.md`, sección 12).
- El cálculo vive hoy en el constructor del bundle y lee la capa staging; debe pasar a la fase `build-analytics` del pipeline y a una tabla curated de estadísticas de jugador por partido.
- La lista corta vive en el navegador (`localStorage`) y viaja en la URL; no hay cuentas.

## Posiciones en la cancha (2026-11-29)
En el perfil del jugador, una cancha pequeña de referencia (ataque hacia arriba) con las posiciones estándar en las que jugó, contadas **por partido**: «14 partidos como MCO · 13 como DC · 4 como MI». El tamaño del punto es la parte de sus partidos, el borde grueso marca la principal, y se puede ver la temporada o toda su carrera. Endpoint `GET /v1/players/{id}/positions?season=` (sin `season`, toda la carrera); componente `web/components/PositionPitch.tsx`; helpers en `web/lib/positions.ts`.

**Es una estimación.** La fuente solo dice la letra del puesto en cada partido (G, D, M o F); los códigos finos salen de la posición media del jugador en ese partido (`average_positions`) con `gronestats/analysis/positions.py` (pruebas en `tests/test_positions.py` y `tests/test_api_player_positions.py`). Códigos: POR, LD, DFC, LI, MCD, MC, MCO, MD, MI, ED, EI, DC.
- Se cuentan los partidos con **20 minutos o más** y posición media; el resto queda fuera y la pantalla dice cuántos son («58 de 60 partidos»).
- **Defensas:** un titular es lateral si es de los dos defensas titulares más abiertos de su línea en ese partido (con una línea de tres, todos son centrales); así un central que juega abierto no pasa por lateral. Un suplente no tiene línea con la que compararse y es lateral solo si juega muy abierto (carril fuera del 26 %).
- **Medios y delanteros:** el carril (fuera del 32 % por cada banda) los hace interiores (MD, MI) o extremos (ED, EI); por dentro, el mediocampista se separa por la profundidad (MCD bajo 48, MCO desde 60) y el delantero es DC.
- **Orientación:** `y` = 0 es la derecha del que ataca, la convención verificada con el código de Streamlit (`coordenadas-y-orientacion.md`); el interruptor es `RIGHT_IS_LOW_Y`. Comprobación con jugadores conocidos: Luis Advíncula (lateral derecho) sale LD en 28 de 32 partidos de 2026, y centrales abiertos como Miguel Araujo o Carlos Zambrano salen DFC.
- **Límite:** no hay un dato de posición fina en la fuente, así que un volante mixto o un extremo que baja mucho puede caer en la posición vecina. El umbral de profundidad del mediocentro es el mismo para todos los equipos, aunque un equipo que juega muy atrás desplaza a sus volantes.
- **Partidos de cada posición:** al pulsar una posición (en la lista o en la cancha; con teclado, Enter o Espacio) se despliegan los partidos que jugó ahí, del más reciente al más antiguo: fecha, rival (vs = local, en = visita), torneo y fecha, resultado y marcador desde el punto de vista del jugador, minutos y si fue titular. Cada fila enlaza a `/partidos/{id}`. Solo hay una posición abierta a la vez y cambiar entre temporada y carrera la cierra. Los partidos vienen en `positions[].games` del mismo endpoint.

## Con quién juega y frente a sus parecidos (2026-11-29)
Dos secciones nuevas del perfil del jugador (plan y decisiones en `docs/superpowers/plans/2026-11-29-jugador-companeros-y-parecidos.md`).

**Con quién juega** (`/v1/players/{id}/teammates?season=`, sin `season` toda la carrera; componente `Teammates.tsx`): una cancha con la posición media del jugador y de sus compañeros (línea más gruesa = más minutos juntos; color = si al equipo le fue mejor o peor cuando coincidieron) y la lista completa, que al pulsar cada compañero muestra el detalle. Se calcula al construir el bundle (`gronestats/analysis/teammates.py`, tabla `player_pairs`, esquema 1.8.0; `season` 0 es la carrera):
- **Minutos juntos:** estimados. Un titular ocupa de 0 a sus minutos; un suplente, de (duración − sus minutos) al final; no hay minuto de los cambios.
- **Sinergia:** puntos por partido sobre los que el Elo esperaba, «juntos» (los dos con 20 minutos o más) menos «uno solo» (solo uno de los dos), contando los partidos del equipo mientras los dos estaban en el club. Se encoge hacia cero con `n / (n + 6)` (n = media armónica de los dos grupos) y lleva un intervalo del 95 %. Solo se dice «mejor» o «peor» con intervalo que no cruza el cero, 5 o más partidos juntos y 3 o más de uno solo.
- **Zona:** distancia entre las posiciones medias en los partidos compartidos y coseno entre los heatmaps de la temporada (o de las temporadas juntas, en la carrera).
- **Límite:** es una asociación de resultados, no química de pases: la fuente de datos no trae pases entre jugadores. Los dos suelen coincidir porque el entrenador los pone juntos. Con los datos de 2026 de Eryc Castillo, 12 de cada 100 parejas con 5 partidos o más tienen el intervalo fuera del cero.

**Frente a sus parecidos** (`/v1/players/{id}/peers?season=&vs=`; componente `PeerCompare.tsx`): los 5 parecidos de `player_similarity` aparecen primero como sugeridos (se quitan y se vuelven a poner), y se puede agregar a otros jugadores de la **misma posición** (hasta 5 a la vez) desde un **buscador general** o desde la **lista corta** del navegador (que vive en `localStorage`: el botón pone sus ids en la URL como `lista=`). La elección vive en la URL (`vs=`, `buscar=`, `lista=`, `alcance=`; `vs=-` es comparar con nadie), así que funciona sin JavaScript y se comparte. Muestra los heatmaps lado a lado con cuánto se parece la zona (coseno de las rejillas de 20×20), un mapa de diferencia (la parte de los toques del jugador en cada celda menos el promedio de la de los demás) y la tabla de estadísticas por 90 con percentiles del comparador (`PlayerCompareTable`).

