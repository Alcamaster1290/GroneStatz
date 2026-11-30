# Partidos en altura: filtro y página «Altura»

Fecha: 2026-11-30 · Rama: `feat/web-v1` · Estado: diseño aprobado por Alvaro, pendiente de plan.

## Objetivo

Ver el rendimiento de los equipos según la altitud del estadio donde se juega. Parte de un ranking publicado sobre la Liga 1 2026: «clubes de altura con más porcentaje de puntos obtenidos en el llano». Se entrega como un filtro en las pantallas que ya existen más una página de rankings.

## Definiciones

- **Altitud del partido**: la de la sede donde se jugó (`venues.altitud_msnm`, unida por `estadio` y `ciudad`, como hacen `team_matches` y `match_detail`).
- **Llano**: sede de menos de 1.500 m. **Altura**: sede de 2.000 m o más. En 2026 ninguna sede cae entre 1.500 y 2.000 m. Los dos cortes son constantes con nombre en `queries.py`.
- **Club de altura**: su sede habitual (mediana de la altitud de sus partidos de local en la temporada, igual que `base_altitude_m`) es de 2.000 m o más. En 2026 son 10 clubes: Garcilaso, Cusco FC, Cienciano, Sport Huancayo, ADT, Los Chankas, UTC, FC Cajamarca, Comerciantes Unidos y Melgar.
- **Club de llano**: su sede habitual es de menos de 1.500 m.
- **Partido sin altitud**: la sede no está en `venues` (2 partidos de 2026, ambos de Moquegua). No entra en «llano» ni en «altura»; sí cuenta en «todas». La pantalla lo avisa.
- Solo cuentan los partidos jugados y no anulados, como en `league_table`.

## Filtro «Altura de la sede»: todas · llano · altura

- Parámetro `altura` (`todas` por defecto) en `GET /v1/seasons/{season}/league-table` y en `GET /v1/seasons/{season}/matches`.
- **Tabla de liga**: se combina con torneo, fecha, condición y valores. Con `altura` distinto de `todas` los resultados se calculan desde `matches`, sin sanciones de puntos (igual que local/visita), y la nota al pie lo dice. Las estadísticas de equipo se agregan solo sobre esos partidos.
- **Partidos**: filtra por la altitud de la sede. Con un equipo elegido, el resumen ya muestra G-E-D y puntos de ese conjunto.
- Web: píldoras «Altura de la sede» junto a «Condición» (liga) y en `MatchFilters` (partidos). El valor va en la URL (`altura=`) y se conserva al cambiar temporada o torneo.

## Página «Altura» (`/altura?season=&torneo=`)

Endpoint nuevo `GET /v1/seasons/{season}/altitude?tournament=` con tres bloques:

1. **Clubes de altura en el llano** (el ranking de origen): por club, partidos, G-E-D, puntos, % de puntos (puntos / 3 × partidos) y «efecto altura» = % de puntos de local menos % en el llano. Ordenado por % de puntos, de mayor a menor.
2. **Clubes de llano en la altura**: las mismas columnas, con el efecto = % de puntos de local menos % en la altura.
3. **Detalle por club**: al pulsar una fila se despliegan sus partidos de ese contexto, con rival, marcador, sede y enlace al partido (patrón de las barras de posición del jugador).

Reglas de presentación:

- Siempre se muestra el número de partidos y no se colorea ningún veredicto: con 8 partidos las diferencias entre clubes pueden ser ruido. El texto lo dice.
- Un club sin partidos en el contexto no aparece en el ranking.
- «De local» en el efecto altura son los partidos en que el club figura como local y la sede es del mismo tipo que su sede habitual (altura para un club de altura, llano para uno de llano). Así los partidos de un «local» de llano jugados en altura no se cuentan como de local.
- El % de puntos se redondea a entero con mitades hacia arriba (12,5 → 13).
- Enlace desde la página de liga («Partidos en altura»). Funciona sin JavaScript salvo el despliegue del detalle.

## Diferencias con el ranking de origen (a documentar)

El ranking publicado cuenta a cada club de altura como visitante frente a clubes de llano, sin mirar el estadio. Reproduce exacto con los datos de 2026 (los 10 clubes coinciden). Con la altitud real de la sede, 7 de los 10 clubes cambian. Melgar (42 %, 2G-4E-2D), Cienciano (25 %) y ADT (13 %) no cambian. La mayor diferencia es FC Cajamarca: de 8 % a 20 % (1G-3E-6D en 10 partidos).

La causa son 11 partidos de 2026 donde el «local» del fixture no juega en su sede: 9 en que Moquegua (4) o Juan Pablo II (5) figuran como locales pero la sede es el estadio del rival de altura (por ejemplo Moquegua «local» en Cusco, a 3.361 m), y 2 en que FC Cajamarca figura de local pero la sede es el estadio del rival de llano (Alianza Atlético en Sullana y Alianza Lima en Lima; en los dos cruces ambos partidos se jugaron en el estadio del rival). No está confirmado si son sedes cedidas o un error de orden local/visita en la fuente. Aquí se respeta la sede de los datos: cada partido cuenta según donde se jugó, y esos 11 no cuentan como «de local» en el efecto altura. La documentación lo explica y deja la lista de esos partidos a la vista.

## Fuera de alcance

- Resumen «en altura / en llano» en la página de cada equipo.
- Corregir el orden local/visita de esos 11 partidos.
- Cortes de altitud elegibles desde la interfaz (son constantes de la API).

## Datos

No hay tabla nueva ni cambio de esquema: el bundle sigue en 1.8.0. La fuente de datos se nombra solo en documentación y comentarios del repositorio, nunca en páginas públicas.

## Pruebas y verificación

- Python: clasificación llano/altura/sin dato con los cortes (incluidos los bordes 1.499, 1.500, 1.999 y 2.000 m); club de altura y de llano por sede habitual; `league_table` y `matches_catalog` con `altura` combinado con condición, torneo y fecha; el endpoint `altitude` (G-E-D, % de puntos, efecto altura, orden, clubes sin partidos, partidos sin altitud) con el bundle de pruebas.
- Web (Jest): lectura y armado de parámetros `altura`, redondeo del %, textos del efecto.
- `scripts/smoke_web.py` con la página nueva, `scripts/check_links.py`, `tsc`, capturas con Edge.
- Chequeo cruzado: las cifras del endpoint contra la consulta directa a los datos reales (Melgar 2G-4E-2D, 42 %).

## Orden de trabajo (commits uno a uno, probando cada uno)

1. API: clasificación de altitud y parámetro `altura` en `league_table` y `matches_catalog`.
2. API: endpoint `/v1/seasons/{season}/altitude`.
3. Web: filtro en tabla de liga y en Partidos.
4. Web: página `/altura` y enlace desde la liga.
5. Documentación (`docs/recursos-dashboard/`) y pruebas de humo.
