# Detalle del partido

Hecho el **2026-11-28**. Código: `gronestats/web_bundle/build.py` (`build_match_momentum`, `build_average_positions`), `gronestats/api/queries.py` (`match_stats`, `match_momentum`, `match_positions`), `web/app/partidos/[id]/page.tsx`, `web/components/{MatchStats,MomentumChart,AveragePositions,KeeperSaves,PitchLines}.tsx`, `web/lib/{matchView,pitch}.ts`. Pruebas: `tests/test_web_bundle.py`, `tests/test_api_match_detail.py`, `web/lib/matchView.test.ts`, `web/lib/pitch.test.ts`.

## Qué trae la pantalla (`/partidos/[id]`)

En este orden, con un índice de anclas bajo las tarjetas de los equipos:

1. **En la transmisión** (capa simple): posesión, xG, tiros, tiros al arco, córners, atajadas, faltas y amarillas, con barras de dos lados (local azul a la izquierda, visita naranja a la derecha).
2. **Quién llevó el partido**: curva de impulso minuto a minuto de SofaScore, con la media móvil de 5 puntos y una frase que dice cuántos minutos dominó cada lado. Con marcas de goles, cambios y expulsiones, y debajo los **minutos en cancha** de cada jugador a la misma escala (ver abajo).
3. **Tiros y xG**: mapa de tiros de cada equipo (ya existía).
4. **Posiciones promedio**: los dos equipos sobre la cancha completa, con el número de camiseta.
5. **Todas las estadísticas**: las 51 de `analysis.team_metrics` por grupo (Resumen, Tiros, Ataque, Pases, Defensa, Duelos, Portería) que el partido trae.
6. **Arqueros**: quién jugó, minutos y atajadas.
7. **Jugadores** (ya existía) y **la fecha** con los demás partidos.

## Reglas

- **Estadísticas por grupo** (`GET /v1/matches/{id}/stats`, de `team_stat_values`): un dato que el partido no trae es un guion, nunca un 0. SofaScore omite el cero; se completa solo en partidos con estadísticas detalladas (las reglas de `analysis/team_metrics.py`). Los porcentajes «aciertos/intentos» muestran el porcentaje y debajo `aciertos/intentos` (6/22); la precisión de pases se deriva de pases precisos sobre pases. Un equipo sin tiros en un partido con mapa de tiros tiene 0 de xG. Los conteos de un solo partido son enteros: solo xG (2 decimales), valoración media (2) y distancia (1) llevan decimales; los dígitos del catálogo son para promedios. Si menos es mejor (faltas, tarjetas, tiros desviados) gana la barra más corta; un empate al redondear no tiene ganador.
- **Partido con solo lo básico** (`detailed` falso: no trae `passes`): solo hay córners, tarjetas, tiros y xG; la pantalla lo dice y no muestra atajadas, pases ni duelos.
- **Impulso** (`GET /v1/matches/{id}/momentum`, tabla `match_momentum`): valor positivo = domina el local, negativo = la visita (el signo coincide con `dominant_side` en las 5 temporadas). Un minuto negativo es inválido y no se publica (hay uno, en 2025); un minuto repetido se promedia, como en Streamlit. Los minutos 45,5 y 90,5 son los bloques de descuento y se dibujan como barras angostas junto al 45 y al 90. La escala del eje es el mayor impulso con mínimo 10 y margen 1,16, como en Streamlit.
- **Posiciones promedio** (`GET /v1/matches/{id}/positions`, tabla `average_positions`): como en Streamlit, se dibujan los titulares; si el origen marca menos de 8, los 11 con más minutos (y si no hay minutos, los 11 con más toques). La alineación se declara en el pie de la cancha. Es la posición media de **todos los toques con el balón**, no la formación.
- **Atajadas**: vienen de `player_match.saves` (arqueros con minutos). Un guion es que el partido no las trae: el 91-96 % de las actuaciones de arquero las tienen en cada temporada.

## Orientación de la cancha

Verificada con el código de Streamlit (`dashboard/views/pitch.py`: `VerticalPitch(pitch_type="opta")`; el local con las coordenadas crudas, la visita con `100 − x` y `100 − y`) y con mplsoccer (`xlim = (104, −4)` en la vertical: **`y` = 0 queda a la derecha** cuando el ataque va hacia arriba). La web dibuja la cancha horizontal, que es ese dibujo girado un cuarto de vuelta hacia la derecha **sin espejo**: el local ataca hacia la derecha y la visita hacia la izquierda, y `y` = 0 queda abajo (`averagePositionToPitch` en `web/lib/pitch.ts`). La prueba `pitch.test.ts` reconstruye el dibujo vertical de Streamlit y comprueba que el giro coincide punto a punto, en local y visita.

**Corrección del heatmap del jugador:** hasta hoy la web dibujaba `y` de arriba hacia abajo (`y` = 0 arriba), lo que espejaba el heatmap respecto de Streamlit (un lateral derecho se veía como izquierdo). Ahora `heatCell` pone la fila 0 abajo. El mapa de tiros no cambia: usa media cancha con el arco arriba y `y` = 0 a la izquierda, que es el dibujo de Streamlit girado media vuelta, sin espejo.

## Cobertura

Partidos del catálogo con cada dato (recorrido de los 1.623 partidos, sin errores en ningún endpoint):

| Temporada | Estadísticas | Impulso | Posiciones |
|---|---|---|---|
| 2026 | 306/306 | 305/306 | 306/306 |
| 2025 | 329/329 | 323/329 | 329/329 |
| 2024 | 306/306 | 305/306 | 306/306 |
| 2023 | 334/340 | 331/340 | 330/340 |
| 2022 | 342/342 | 304/342 | 300/342 |

«Estadísticas» cuenta partidos con alguna fila de equipo, incluido el xG propio; un partido sin «Team Stats» trae solo el xG y se rotula como básico. Un partido sin impulso o sin posiciones muestra su sección con el aviso, no desaparece. La cobertura exacta por tipo de dato y sus huecos clasificados están en `/estado`.

## Límites

- El impulso es el de SofaScore: mide empuje, no ocasiones; no es un modelo propio.
- No hay posición media de los suplentes en el dibujo (el dashboard de Streamlit tampoco los dibuja).
- Los incidentes (`/event/{id}/incidents`) ya están autorizados y descargados para 2026 (307 partidos) y 2025 (333); las demás temporadas se descargan una a una. Ver «Minutos y tarjetas con los incidentes de SofaScore» más abajo.

## Minutos en cancha: entradas y salidas de cada jugador (2026-12-02)

Cada jugador que jugó lleva sus minutos de entrada y salida, y la ficha los pone junto al impulso para leer el rendimiento del equipo con el XI a la vista. Código: `gronestats/analysis/stints.py` (reglas puras), `build_player_stints` en `gronestats/web_bundle/build.py` (tabla `player_stints`, esquema 1.9.0), `match_stints` en `gronestats/api/queries.py` (`GET /v1/matches/{id}/stints`), `web/components/StintsTimeline.tsx`, `MomentumChart.tsx` (marcas) y `web/lib/stints.ts`.

- **Fuente.** SofaScore no da los cambios con minuto (los incidentes no están autorizados): solo trae quién fue titular y los minutos de cada uno. DeChalaca sí: `min_entra`, `min_sale` y el minuto de cada tarjeta. Por eso el minuto es **exacto** (`source = dechalaca`) donde hay ficha y se empareja, y **estimado** (`source = estimado`, rotulado «≈») donde no.
- **Cruce.** El partido se une con `match_to_bundle` (club por `dechalaca_alias_equipos.csv`, fecha ±1 día) y el jugador, por **dorsal**; si el dorsal no empareja, por **nombre** con dos palabras en común, un único candidato y minutos que cuadren (con una sola palabra en común hay errores reales: «Oliva, Yamir» y «Edhu Oliva»). Lo que no cruza va a `stints_pendientes.csv`, junto al release, y se estima: **no se adivina**. Las fichas se cruzan por `match_uid`, no por el slug (no es único entre fases).
- **Estimar** es restar a 90: el titular que no completa el partido salió al cumplir sus minutos y el suplente entró `90 − minutos`. Acierta las salidas (94 % a menos de un minuto) pero peor las entradas (80 %), porque SofaScore cuenta distinto el tiempo añadido.
- **Expulsiones.** El `min_sale` de la ficha no las trae: la salida de un expulsado es el minuto de su roja (`exit_reason = expulsion`) y no cuenta como cambio.
- **Revisar.** `review` marca la fila cuya ficha contradice a SofaScore (otro titular, o un tiempo en cancha que no cuadra con sus minutos, con ±5 min y el tiempo añadido). Se muestra lo de la ficha, marcado; nunca se oculta.
- **Calidad (2022-2026, medida el 2026-12-02):** 94,7 % de las filas exactas, 5,3 % estimadas, 1 % a revisar y 193 pendientes (fichas sin club con alias o sin partido en el bundle, y jugadores sin pareja).
- **Pantalla.** Bajo el impulso, una barra por jugador con su tiempo en cancha **a la misma escala de minutos** (alineada con el gráfico); marcas sobre el impulso: ● gol, ◆ cambio y ■ roja, cada una con su texto. La tabla de jugadores gana la columna **Entró/Salió**. Los goles de las marcas salen de los tiros, que ya traen minuto.
- **Fuera de esta entrega:** impulso por tramo entre cambios e impulso con y sin cada jugador (descriptivo, no causal).

## Minutos y tarjetas con los incidentes de SofaScore (2026-12-03, esquema 1.12.0)

**Ahora manda SofaScore donde hay incidentes** (decisión de Alvaro). Código: `gronestats/analysis/incident_stints.py` (reglas puras, todo por `player_id`), `read_incidents`, `build_match_incidents` y `build_player_stints` en `gronestats/web_bundle/build.py`, tabla `match_incidents` (nueva) y valor `sofascore` de `player_stints.source`. Pruebas: `tests/test_incident_stints.py` (con fixtures reales recortadas en `tests/fixtures/incident_stints_real.json`), `test_web_bundle_incidents.py`, `test_api_incident_stints.py`.

- **Regla de precedencia (por equipo y partido).** 1) Si el partido tiene registro en `<temporada>/raw/incidents.jsonl` (si hay varias líneas del mismo partido, vale la última): minutos y tarjetas salen de los incidentes (`source = sofascore`, exacto). 2) Si no: la ficha de DeChalaca (`source = dechalaca`, exacto) con `reconcile`/`repair`, como antes. 3) Si no hay ni una ni otra: el estimado de restar a 90 (`source = estimado`, «≈»). La cobertura es parcial mientras se descargan las temporadas, y cada partido usa la mejor fuente que tiene.
- **Minutos.** El minuto efectivo es `minute + added_time` (45'+8 = 53'). Titular: entrada 0. Quien entra de cambio: el minuto del cambio; quien sale: el del cambio (`exit_reason = cambio`) o el de la roja (`expulsion`). Un cambio solo trae `player_in_id` y `player_out_id`, sin nombre. `review` cuando el tiempo en cancha no cuadra con `minutesplayed` (±5, aceptando que SofaScore a veces topa sus minutos en 90 aunque el jugador siguiera en el descuento) o cuando un jugador del cambio no tiene minutos. SofaScore repite a veces a una persona con dos ids (el cambio nombra uno y los minutos traen el otro): un cambio con un id sin minutos se empareja con el único jugador cuyos minutos cuadran (fila en `review`, nota en el reporte); si cuadran dos o ninguno, no se adivina. Quien jugó y ningún incidente explica (o cuya salida ningún incidente explica) se estima con sus minutos (`estimado`) y se anota en `stints_pendientes.csv` (`kind = incidente`), no se inventa.
- **Tarjetas.** `yellows` y `reds` (columnas de `player_stints`) cuentan las amarillas y las rojas del jugador por `player_id`. Una `yellowRed` (segunda amarilla) cuenta **una amarilla y una roja**. **Una tarjeta es del jugador aunque su minuto sea desconocido (−5) o ya hubiera salido en un cambio**: esa roja suma en `reds` pero no cambia cómo salió (`exit_reason` sigue siendo «cambio»). En filas de la ficha, `reds` = 1 si salió expulsado (0 con ficha y sin expulsión; nulo con pareja dudosa o sin ficha, como `yellows`). El perfil (`yellow_cards`, `red_cards`) suma `yellows` y `reds` de las filas con dato.
- **Qué tan bien cuadra con `team_cards`** (SofaScore por equipo; equipo-partido con incidentes, sin contar las tarjetas sin jugador, que `team_cards` no trae; medido el 2026-12-03 con las cinco temporadas). La cifra depende del nivel:

| Temporada | Equipo-partido | Incidente (amarillas / rojas) | Stints y perfil (amarillas / rojas / ambas) | Tarjetas de quien no jugó (amarillas / rojas) |
|---|---|---|---|---|
| 2022 | 692 | 98,0 % / 100 % | 85,5 % / 98,0 % / 85,0 % | 255 / 14 |
| 2023 | 670 | 99,4 % / 100 % | 96,4 % / 99,7 % / 96,4 % | 61 / 4 |
| 2024 | 612 | 100 % / 100 % | 98,0 % / 98,9 % / 96,9 % | 12 / 7 |
| 2025 | 666 | 99,1 % / 100 % | 94,1 % / 98,3 % / 92,8 % | 33 / 11 |
| 2026 | 614 | 99,8 % / 99,8 % | 98,9 % / 98,7 % / 97,7 % | 7 / 7 |

  La caída del nivel incidente al de stints viene casi entera de **jugadores que no jugaron** (suplentes sin entrar) y tienen tarjeta: no tienen fila en `player_stints` (no hay minutos), así que no entran en las cuentas de stints ni del perfil, pero **siguen en `match_incidents`** (ver la última columna). Con ellos descontados quedan sin explicar 13, 2, 0, 6 y 2 equipo-partido (2022 a 2026), de causa no investigada. El nivel «incidente» es la cifra de la tarjeta; el de «perfil» es lo que un jugador ve en su ficha.
- **Tarjetas sin jugador (`is_staff`).** Una tarjeta sin `player_id` es del DT o del cuerpo técnico de uno de los equipos (minuto −5, 50 en 2026). Se conserva en `match_incidents` con `player_id` nulo y `is_staff = true` (para mostrarla como «tarjeta al cuerpo técnico»); no se atribuye a ningún jugador, no cuenta en `yellow_cards`/`red_cards` ni en los tramos, y tampoco está en `team_cards` (por eso la comprobación de arriba las excluye).
- **Minuto −5 = «minuto desconocido».** 74 tarjetas de 2026 lo traen (50 sin jugador, 24 con jugador: 12 no jugaron y 12 sí). En `match_incidents`, `minute` conserva el valor crudo (−5) y `effective_minute` queda **nulo**. La tarjeta con jugador **se cuenta** (`yellows`/`reds`), pero un minuto negativo **nunca** es un minuto de salida: la roja de un jugador que jugó y que ningún cambio sacó estima su salida con sus minutos (`exit_reason = expulsion`) y la fila queda con `review`; si un cambio ya lo había sacado, su salida sigue siendo el cambio y la roja solo suma en `reds`; quien no jugó no tiene fila en `player_stints` pero su tarjeta queda en `match_incidents`.
- **Goles.** Penales (`penalty`), autogoles (`ownGoal`) y goles `regular` se guardan en `match_incidents` (con `assist_id` donde lo hay); no intervienen en los minutos.
- **Tabla `match_incidents`:** `season, match_id, seq, type, class, minute, added_time, effective_minute, is_home, team_id, player_id, player_in_id, player_out_id, assist_id, is_staff`. `team_id` sale de `is_home` con el local y el visitante de `matches`.
- **Medido (bundle temporal, 2026-12-03):** ver la sección 13 de `plan-datos-faltantes.md` (cobertura, diferencias frente a DeChalaca, máximo de jugadores en cancha).

## Heatmap y posiciones promedio: aspecto e interacción (2026-11-29)
La orientación no cambia (sigue `coordenadas-y-orientacion.md`); cambia cómo se dibuja y qué se puede hacer.

**Cancha** (`PitchLines.tsx`): franjas de corte del césped (`--pitch-stripe`, definido para tema claro y oscuro), medialunas de las áreas (`penaltyArc`), punto central y arcos de esquina.

**Heatmap del jugador** (`Heatmap.tsx`):
- Vista **suavizada** (mancha de calor con desenfoque gaussiano recortada a la cancha) o **por celdas** (la cuadrícula tal cual). Escala de transparente a verde azulado, amarillo, naranja y rojo (`heatColor`); la intensidad sigue la raíz de los puntos de la celda.
- Al pasar el cursor por una celda: zona (tercio y carril), parte de sus toques en esa celda y número de puntos.
- **Tercios** (defensivo, medio, ofensivo) y **carriles** (derecho, central, izquierdo): barras con su parte de los toques; al pasar el cursor o enfocarlas con el teclado, la franja se resalta en la cancha y el resto se atenúa. Las franjas siguen la cuadrícula (se asigna cada celda por su centro, `zoneOf` y `bandRange`), así lo resaltado es exactamente lo que se cuenta. El carril derecho es el del jugador que ataca hacia la derecha: `y` = 0, abajo del dibujo.

**Posiciones promedio** (`AveragePositions.tsx`):
- Selector **Los dos / local / visita**, casilla **Forma del equipo** (envolvente convexa de los jugadores de campo, sin el arquero: `convexHull`) y casilla **Apellidos**.
- Pasar el cursor, enfocar con el teclado o pulsar un jugador (en el dibujo o en la lista de abajo) lo destaca, atenúa al resto y muestra nombre, equipo, camiseta, posición, toques y minutos; pulsar lo fija y pulsarlo otra vez lo suelta.
- La lista de jugadores bajo el dibujo sirve para encontrar a quien queda tapado en el centro de la cancha.

## Mapa de tiros: aspecto e interacción (2026-11-29)
Mismo criterio que el heatmap y las posiciones promedio; el componente es `web/components/ShotMap.tsx` y la lógica pura está en `web/lib/shots.ts` (con pruebas). La orientación no cambia: media cancha ofensiva con el arco arriba, `x` es la distancia a la línea de fondo del arco que se ataca.
- **Cada resultado se dibuja distinto**, sin depender solo del color: gol lleno con borde oscuro, atajado medio lleno, palo con borde punteado, fuera hueco y bloqueado gris. El tamaño sigue siendo el xG.
- **Fichas de filtro** de resultado, parte del cuerpo y origen de la jugada (juego abierto, pelota parada, penal), con el conteo de cada valor. Solo aparece una fila si hay al menos dos valores distintos. Los tiros apagados se desvanecen, no desaparecen de golpe. «Mostrar todos» restablece.
- **Resumen en vivo:** tiros, goles, xG y goles menos xG de lo que se ve.
- **Detalle de un tiro** (cursor, teclado o pulsar para fijarlo): quién o contra quién, minuto, resultado, xG, parte del cuerpo, cómo empezó la jugada y la distancia aproximada al arco (`x` es el % de los 105 m y `y` el % de los 68 m; el punto penal da unos 12 m, igual que el 11,5 de Opta). Una línea punteada une el tiro con el arco.
- **Teclado:** una sola parada de tabulador; las flechas recorren los tiros visibles por minuto, Enter fija y Escape suelta.
- Cancha con franjas de césped y arcos de esquina, como las otras.

## Partidos de la fase final

Los partidos de las llaves de fin de año (semifinales y final; la fuente los llama «Grand Final» hasta 2025 y «Playoffs» en 2026, sin contar los de ascenso y descenso) viven en `final_matches` y **no** en `matches`: así no entran en las tablas de liga, el simulador de torneos, la ventaja de local ni las estadísticas de jugador. Para que tengan ficha:

- El bundle incluye sus filas en las tablas de detalle por partido (impulso, posiciones, estadísticas y tarjetas de equipo, minutos) con `with_final_matches`; los agregados siguen usando solo `matches`.
- La API resuelve el partido con `_match_source`: busca en `matches` y, si no está, en `final_matches`, con `tournament = «Fase final»` y `arbitro` nulo. Importancia y probabilidad de título salen vacías. Los penales, si los hubo, van en `match.penalties`.
- La ficha no muestra fecha, importancia ni probabilidad de título, y enlaza a las llaves finales en lugar de a la tabla o al simulador por fecha. Se llega desde la ida o la vuelta jugada en «Llaves finales» del simulador.

## Defensa que jugó de atacante (posiciones promedio)

La posición media de cada jugador (`average_x`: 0 arco propio, 100 arco rival) debe cuadrar con la que declara la alineación (G, D, M, F). Auditado en 3.158 equipos-partido de 2022 a 2026: la orientación es correcta (el arquero queda en x ≈ 9, correlación 0,86) y la posición declarada es idéntica en `average_positions` y `player_match`. El punto **más adelantado** de cada equipo (el más largo, `x` máximo entre los de campo) es delantero en el 64,6 %, medio en el 34,6 % y defensa en el 0,8 %.

`flag_ahead_of_role` (API, `match_positions`) marca con `ahead_of_role` al **defensa declarado que es el punto más adelantado de su equipo**: jugó de atacante como mínimo. Condiciones: al menos 20 toques y 30 minutos (el promedio de un tramo corto no dice dónde jugó), sin contar al arquero y con una ventaja de al menos 3 puntos de `x` sobre el siguiente jugador de campo (`AHEAD_MIN_GAP`; un empate o una ventaja de décimas no dice quién fue el más adelantado). Un medio o un delantero adelantado es lo normal y no se marca. Salen 6 de 3.164 equipos-partido (0,19 %; sin el margen eran 18): laterales que juegan de carrilero o extremo. La ficha los dibuja con un anillo punteado y ↑, en la lista y en la nota del cursor.

**El punto más ancho no sirve como criterio**: es un defensa en el 82 % de los equipos y el 100 % de ellos juega en la banda (`y` < 25 o > 75), porque los laterales son lo más ancho por naturaleza.

**Delantero por detrás de la línea de defensas.** `flag_behind_defense` marca con `behind_defense` al delantero declarado cuya posición media queda por detrás de la media de `x` de los defensas de su equipo (al menos dos), con los mismos 20 toques y 30 minutos; solo se juzga a los delanteros. En 5 años salen **13 casos de 5 jugadores** (Gino Roque, 2022, hace 7 de ellos; Dennis Perez 3; Josue Rodriguez, Kenji Barrios y Jose Anthony Gallardo, 1 cada uno), contados con la lógica exacta de la API. La lectura no es un falso 9 ni un mediocentro ofensivo: ninguno queda entre los defensas y los medios (ese es el sitio de un falso 9) y los 13 quedan 10 puntos o más por debajo de la media de los medios, así que lo más probable es una posición mal declarada o un equipo muy replegado. Por eso la ficha lo dice sin afirmar un rol: «falso 9, mediocentro ofensivo o posición declarada dudosa», con ↓.

## Iconos de la tabla de jugadores del partido

En «Jugadores» cada fila lleva sus eventos dibujados: **▲ verde** al entrar de cambio, **▼ rojo** al salir y **■ rojo** si lo expulsaron; una **pelota** por gol (con más de tres, una y «×n»); una **zapatilla** por asistencia (mismo tamaño que la pelota); y junto al nombre las **tarjetas** (una amarilla por cada una que vio, y la roja si lo expulsaron). Los goles y las asistencias salen de `player_match`; las entradas y salidas, de `player_stints`.

**Tarjetas por jugador: solo de la ficha de DeChalaca.** `player_match.yellowcards` y `redcards` vienen vacías en el 100 % de las filas y SofaScore no autoriza los incidentes, así que `player_stints.yellows` (esquema 1.10.0) cuenta las amarillas de la ficha y la roja es `exit_reason = "expulsion"`. Un jugador con ficha y sin tarjetas tiene 0; sin ficha, o con la pareja dudosa (el dorsal los junta pero los nombres no comparten una palabra), `yellows` es nulo y no se dibuja nada: no se inventa un cero. Una fila degradada a estimada pierde también sus tarjetas, porque su pareja no es de fiar.

Cobertura medida (2022-2026): el 94,7 % de las filas lleva dato de amarillas (los 69 partidos sin ficha quedan sin tarjetas). En los 2.772 equipo-partido con ficha completa las amarillas por jugador suman lo mismo que las del equipo en SofaScore el 92,8 % de las veces (169 con menos y 30 con más). De las 631 rojas que SofaScore cuenta por equipo, 534 tienen jugador y minuto.
