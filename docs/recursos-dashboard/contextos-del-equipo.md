# Contextos del equipo: nivel del rival e importancia del partido

Sección «Según el rival y la importancia» de la página de cada equipo (`/equipos/{id}`), por torneo (Apertura, Clausura y «Acumulada»). API: el campo `contexts` de `GET /v1/teams/{id}/seasons/{temporada}/matches`. Cálculo: `gronestats/analysis/contexts.py` (módulo puro, el mismo `record` que usa el resumen por altitud).

## Qué se mide

Para cada grupo de partidos jugados (sin aplazados ni anulados): partidos, G-E-P, puntos, **porcentaje de puntos** (puntos ÷ 3 por partido, mitades hacia arriba como en las demás tablas) y goles a favor y en contra.

- **Nivel del rival.** Es el de `teams.level`: **fijo por club**, no por temporada (decisión del 2026-11-25, `DECISIONES.md`). Candidato, Competitivo, Promedio y Descenso, de más a menos exigente; salen los cuatro aunque alguno no tenga partidos. El nivel de un club hoy se aplica también a sus partidos de temporadas pasadas, y por eso no es «la fuerza real del rival ese año».
- **Importancia del partido para el equipo.** Es la banda de `match_importance` (ver `importancia-y-probabilidad.md`): cuántas derrotas aún podía permitirse el equipo para llegar al umbral de campeón. Baja (3 o más) · Media (2) · Alta (1) · Crítica (0) · Fuera de alcance (ya no llegaba ni a 37 puntos); Asegurado si ya había llegado. Solo se listan las bandas con partidos.
- Un partido sin nivel de rival o sin banda no entra en ningún grupo, y la página lo dice (`unknown_level`, `unknown_importance`).

## Límites

Es descriptivo, sin veredicto ni colores de «mejor/peor». Cada grupo es una submuestra de pocos partidos (un torneo tiene 17): con menos de 5 la fila se atenúa y dice «muestra chica». Y el contexto no se reparte al azar: los equipos de arriba juegan más partidos «críticos» y los de abajo, más «fuera de alcance»; los grandes se enfrentan a rivales de otro nivel que los chicos. Por eso la pantalla no habla de causas, solo de cómo le fue.

Los dos cortes se leen por separado: no hay una tabla cruzada nivel × importancia, porque con 17 partidos quedaría casi vacía.
