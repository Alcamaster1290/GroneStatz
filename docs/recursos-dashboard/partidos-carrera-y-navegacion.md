# Carrera de puntos, buscador de partidos y navegación entre pantallas

Hecho el **2026-11-28**. Código: `gronestats/api/queries.py` (`points_race`, `matches_catalog`), `web/components/PointsRace.tsx`, `web/lib/race.ts`, `web/lib/matches.ts`, `web/app/partidos/`, `web/components/Breadcrumb.tsx` y `scripts/check_links.py`. Pruebas: `tests/test_api_race.py`, `tests/test_api_matches.py`, `web/lib/race.test.ts`, `web/lib/matches.test.ts` y el recorrido de enlaces.

## Carrera de puntos (animación sobre la tabla de la liga)

En `/liga/[temporada]/[torneo]`, **debajo de la tabla y junto al gráfico de probabilidad de campeonar, en una sola fila** (así ordenar la tabla no mueve lo que se está mirando): barras horizontales con los puntos de cada equipo que suben y bajan de puesto jornada a jornada. ▶ reproduce desde la primera jornada, ❚❚ pausa, ⏮ vuelve al inicio, la velocidad va de 0,5× a 4× y la barra deslizante recorre las jornadas. Un clic en un equipo lo sigue: la frase de abajo cuenta su partido de esa jornada (rival, marcador, puntos, puesto) con enlaces al partido y al equipo. Cada barra muestra los puntos de la jornada (+3, +1, 0), la sanción si cae en ese partido y cuántos puestos subió o bajó. Empieza detenida en la tabla final (así se lee sin JavaScript) y respeta «reducir movimiento».

Qué cuenta como jornada (`GET /v1/seasons/{temporada}/points-race`):

- **La jornada k es el k-ésimo partido de cada equipo**, en el orden del fixture (torneo y fecha). Un partido aplazado cuenta en su fecha, como en las tablas. Así todos los equipos llevan los mismos partidos en cada cuadro, también en los años de 19 equipos con fecha libre (36 jornadas en 2022 y 2023).
- **«Toda la temporada»** continúa del Apertura al Clausura (34 o 36 jornadas); la leyenda dice a qué torneo pertenece cada partido.
- **Sanciones de puntos.** Se aplican en el último partido de cada torneo (y lo que falte para la acumulada oficial, en el último del año), de modo que el último cuadro es la tabla oficial. Comprobado con las 15 tablas de 2022 a 2026: puntos y posición del último cuadro coinciden con la oficial.
- **Desempate.** Puntos, diferencia de gol, goles a favor y nombre; el último cuadro usa el puesto oficial. En un torneo en curso, quien aún no jugó su partido k conserva sus puntos. Los partidos anulados no cuentan.

### El Excel de referencia

`scripts/liga1_2025_puntosxjornada.xlsx` sirvió de referencia de formato (equipos, color del club y puntos acumulados por jornada), no de dato. No coincide con las tablas verificadas del bundle: al cierre le faltan entre 0 y 6 puntos por equipo (Universitario 78 contra 79, Cusco FC 64 contra 70, Alianza Lima 62 contra 68), y el archivo tiene fecha del 5 de noviembre de 2025 mientras el último partido de esa temporada fue el 23 de noviembre. Además ordena las jornadas distinto en varios equipos (por ejemplo Deportivo Binacional empieza con una derrota en el Excel y con una victoria en el bundle). Los colores de esa hoja son los mismos de nuestra tabla de equipos.

## Buscador de partidos (`/partidos`)

Catálogo de los partidos de una temporada (`GET /v1/seasons/{temporada}/matches`) con marcador, xG propio, posesión y tiros de cada equipo. Filtros: torneo, fecha, equipo y, **desde el lado de ese equipo**, su rival, la condición (local o visita) y el resultado (ganó, empató, perdió); jugados o pendientes; texto (equipos, estadio, ciudad y árbitro, sin tildes) y rango de fechas. Ordena por fecha, goles o xG. Un resumen del conjunto filtrado: partidos, goles por partido, local, empate y visita, xG; con un equipo, su balance (ganó, empató, perdió, goles, puntos).

- El marcador lleva al detalle del partido. Los aplazados no tienen marcador y se muestran en su fecha; los anulados se atenúan y no cuentan en el resumen; los adjudicados se rotulan.
- La condición, el resultado y el rival solo valen con un equipo elegido (la API responde 422 si no, y la web los descarta). Un valor inválido en la URL vuelve al valor por defecto.
- La posesión y los tiros vienen de «Team Stats»: un guion es un partido que no las trae (en 2022 faltan los de unos 40 partidos). El xG sale de los tiros y existe en todos los partidos con mapa de tiros.

**El detalle del partido** (estadísticas por grupo, impulso, posiciones promedio y atajadas) se completó el 2026-11-28: ver [`detalle-del-partido.md`](detalle-del-partido.md).

## Navegación entre pantallas

Toda pantalla lleva el encabezado con **Liga, Partidos, Jugadores, Comparador, Simulador, Lista corta y Estado de los datos**; «Liga» va directo a la tabla del torneo más reciente. Además, cada pantalla enlaza en su contenido a las que le corresponden:

| Desde | Lleva a |
|---|---|
| Liga | cada equipo, los partidos del torneo (o de la fecha elegida), los jugadores de la temporada, el comparador (los dos primeros); la animación enlaza al partido y al equipo seguido, y el simulador de lo que queda del torneo |
| Equipo | ruta (liga › torneo › equipo), todos sus partidos, sus jugadores, comparar con otro club, simular el torneo, cada rival, cada partido y cada jugador del plantel |
| Jugador | ruta (jugadores › equipo › jugador), el equipo de **esa** temporada, comparar, los partidos y compañeros del equipo, la tabla, los jugadores parecidos |
| Jugadores | cada jugador y equipo, comparar, tabla, partidos, lista corta |
| Lista corta | cada jugador y equipo, todos los jugadores, comparar |
| Comparador de clubes | cada equipo, la tabla, **los partidos entre ambos**, jugadores, comparador de jugadores |
| Comparador de jugadores | cada jugador y equipo, todos los jugadores, lista corta, tabla, comparador de clubes |
| Partidos | cada partido y equipo, la tabla, jugadores del equipo, comparar clubes |
| Partido | ruta (liga › torneo › fecha), los partidos entre ambos, todos los de cada equipo, comparar los dos clubes, **los demás partidos de la fecha**, **simular el torneo desde antes de ese partido**, cada jugador |
| Simulador | ruta (liga › simulador), la tabla del torneo, cada equipo, los partidos de la fecha siguiente |
| Estado | liga, partidos, jugadores |

`py -3.11 scripts/check_links.py` lo comprueba con datos reales: recorre la web desde las pantallas principales y verifica que ningún enlace interno esté roto, que todas las pantallas tengan el encabezado completo y que cada tipo de pantalla enlace a las que le corresponden en su contenido.

## Encabezado: sección activa y temporada que se mira
El menú (`web/components/HeaderNav.tsx`, lógica en `web/lib/nav.ts`) hace dos cosas desde la revisión de navegación del 2026-11-28:
- **Marca la sección donde estás** (`aria-current="page"`, texto en negrita y subrayado de acento). Los equipos cuelgan de Liga y las fichas de jugador de Jugadores.
- **Lleva la temporada que miras**, no siempre la última: estando en la liga 2024, «Partidos», «Jugadores», «Comparador», «Simulador» y «Lista corta» abren 2024, y «Liga» conserva el torneo que mirabas. La temporada sale de la ruta (`/liga/2024/…`) o de `?season=`. Una limitación conocida: la pantalla de un partido no lleva la temporada en su ruta, así que su menú usa la última.

Otros ajustes de esa revisión: «Todavía no marcaste a nadie» (lista corta) enlaza a la tabla de jugadores de la misma temporada, y una `?fecha=` mal escrita en la liga se ignora en vez de dar 404.

`check_links.py` ahora también falla si una pantalla no marca su sección activa o si, mirando una temporada anterior, el menú te devuelve a la última.
