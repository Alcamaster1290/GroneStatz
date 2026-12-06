# Plan: mejores duplas de centrales, tríos de mediocampistas y duplas de delanteros

Escrito el 2026-12-05. Pide Alvaro, con una infografía de referencia («Mejores parejas de centrales»: 1.º-10.º por goles recibidos por partido, con PJ juntos, % sin recibir gol y % de victorias, mínimo 30 partidos juntos). Este documento fija qué se puede medir con honestidad con los datos que hay, qué construir y en qué orden. No ejecuta nada.

## 1. Qué dicen los datos (medido en el release, titulares 2022-2026)

Se cuenta cuántas combinaciones de titulares de un mismo equipo comparten al menos N partidos de inicio. La posición sale de `player_match.position` (D, M, F); la de defensa incluye laterales, así que el recuento de duplas de «centrales» está **sobrestimado** hasta separar a los centrales (ver §3).

| Línea | ≥30 partidos juntos | ≥20 | ≥15 | ≥10 |
|---|---|---|---|---|
| Duplas de defensas (D, D) | 80 | 256 | 407 | 685 |
| Tríos de medios (M, M, M) | 26 | 105 | 216 | 548 |
| Duplas de delanteros (F, F) | **4** | 16 | 30 | 61 |
| Tríos de delanteros (F, F, F) | **0** | 0 | 2 | 3 |

Consecuencias, sin maquillar:
- **Centrales:** la infografía de referencia es viable con mínimo 30 partidos (un campeonato de 34 fechas más playoffs); la liga mexicana de la imagen usa 11 años de datos y aquí hay 5.
- **Mediocampistas:** viable con 30 en una lista corta (26) o con 20 en una más útil (105). Se propone 20 y mostrar los PJ de cada trío.
- **Delanteros:** el trío no es viable (ninguno llega a 15 partidos). La **dupla** solo con 15 (30 combinaciones). Se propone dupla de delanteros con mínimo 15 y **no publicar tríos de delanteros**; si más adelante hay más temporadas, se reabre.

## 2. Qué se mide en cada línea

Una infografía de ranking necesita **una** métrica ordenadora y otras de contexto, siempre con el mismo método y el tamaño de la muestra a la vista.

| Línea | Métrica que ordena | Contexto que se muestra |
|---|---|---|
| Centrales (dupla) | goles recibidos por partido (menos es mejor) | PJ juntos, % sin recibir gol, % de victorias, xGA por partido |
| Mediocampistas (trío) | puntos por partido (más es mejor) | PJ juntos, diferencia de gol y xGD por partido, % de victorias |
| Delanteros (dupla) | goles a favor por partido del equipo con ambos | PJ juntos, xG por partido, % de victorias |

Solo se cuenta el partido en que **todos los integrantes empezaron juntos** (titulares) y jugaron al menos la primera parte; el resultado es el del equipo en ese partido (fase regular, como `team_match`). Es la misma convención de la infografía («pareja que inició junta»).

### Lo que estas cifras NO son
Un equipo con buen arco y buenos laterales hace buenos a sus centrales. Un ranking de duplas por goles recibidos mide **al equipo con esa dupla**, no a la dupla. Tres salvaguardas, fijas desde el diseño:
1. **Contraste con el propio equipo:** junto a cada dupla se muestra el mismo indicador del equipo en los partidos **sin** esa dupla (la comparación con y sin ya existe en `analysis/teammates.py`: reutilizarla). Si la dupla no mejora al equipo, se ve.
2. **Intervalo y encogimiento:** goles recibidos por partido con su IC95 (bootstrap por partido) y ordenar por el valor encogido hacia la media de la liga, como `shrunk_difference` (`n/(n+SHRINK)`); con 30 partidos el orden de los puestos 3 a 8 casi nunca es distinguible, y la infografía lo debe decir.
3. **Rótulo:** «asociación, no causa», igual que en el resto de la web.

## 3. Cómo reconocer a los centrales

`position == D` mezcla centrales y laterales. Opciones, de más a menos fiable:
- **A (recomendada):** de los defensas titulares de cada equipo-partido, tomar como centrales a los 2 (o 3 si la formación es de 3 atrás, de `lineups.formation`) con menor distancia al eje central del campo según `average_positions.average_y`. Es medible y reproducible; se valida contra una muestra de 30 partidos.
- B: usar la formación (4-x: 2 centrales; 3-x y 5-x: 3) y un ranking por posición declarada. Más simple, pero cuando hay un lateral que juega de central no lo ve.
- C: etiqueta manual por jugador. No escala.

Con 3 centrales (3-5-2, 5-3-2) la unidad es la **dupla central de dos de los tres**, o la tripleta: decisión a tomar antes de construir (ver §6). Mientras no se decida, solo se publican partidos con 4 atrás.

## 4. Qué construir (en orden)

| Entrega | Qué | Tamaño |
|---|---|---|
| L1 | Módulo puro `gronestats/analysis/lines.py`: titulares de cada equipo-partido por línea (centrales con la regla A, medios, delanteros), combinaciones, PJ juntos, métricas de §2 con IC95 y encogimiento, y el contraste con el equipo sin ellos. Pruebas con partidos sintéticos de resultado conocido. | mediano |
| L2 | Tabla `line_combos` del release (temporada o toda la carrera, línea, ids ordenados, equipo, PJ, las métricas y sus extremos, `n_without`, métricas del equipo sin la combinación). Esquema 1.17. | mediano |
| L3 | `GET /v1/lines?line=centrales\|medios\|delanteros&season=&min_matches=` con el tope de §1 por defecto y `limit`. Estado «sin muestra suficiente» cuando no se cumple el mínimo. | pequeño |
| L4 | Web `/lineas`: una tabla por línea al estilo de la infografía (puesto, fotos, nombres, equipo, PJ, la métrica que ordena, el contexto), filtro de temporada («todas» = la carrera 2022-2026) y mínimo de partidos; cada fila enlaza a los jugadores. Medida en navegador a 390, 768 y 1280 px, claro y oscuro. | grande |
| L5 | Infografía exportable (imagen) con la tabla de cada línea: **solo si** L1-L4 están cerradas y con la nota de muestra visible. | opcional |

Orden y reparto: L1 solo (es la regla de negocio), L2 y L3 en un agente, L4 en otro con la API ya fijada, crítico en frío al final.

## 5. Criterios de aceptación

- Una dupla conocida se reproduce a mano: Di Benedetto y Riveros (93 partidos de titulares juntos, medido) con sus goles recibidos por partido calculados desde `team_match`.
- Ninguna fila con menos del mínimo; las de muestra justa llevan marca visible.
- Suma de `PJ juntos` ≤ partidos del equipo; ningún jugador aparece en una dupla con un equipo en el que no jugó esa temporada.
- Toda la lista se explica con el contraste «con y sin»: si el equipo recibe lo mismo sin la dupla, la dupla no figura como «la mejor» sin esa advertencia.

## 6. Decisiones (confirmadas por Alvaro el 2026-12-05: se aceptaron las recomendaciones)

1. **Defensa de 3:** la primera versión publica solo duplas de centrales con 4 atrás, y dice cuántos partidos quedan fuera.
2. **Mínimos:** 30 partidos juntos para centrales, 20 para tríos de medios, 15 para duplas de delanteros.
3. **Delanteros:** dupla con mínimo 15 y **sin tríos** (ninguno llega a 15 partidos); se reabre si hay más temporadas.
4. **Alcance temporal:** ambos, por temporada y por toda la carrera 2022-2026, con la carrera por defecto porque es la única que alcanza los mínimos.

Estado (2026-12-06): **L1 a L4 construidos** (L5, la infografía exportable, sigue pendiente). Lo que ya existe y se reutiliza: `team_match` para el resultado del equipo, `player_stints` para los titulares, `analysis/stretches.on_off` para el contraste con y sin, y `average_positions` para reconocer a los centrales (regla A del §3).

Nota de la fase 5 (2026-12-05): el con y sin jugador resultó poco más que azar (41 de 624 jugadores con dirección frente a ~30 esperables sin efecto). Por eso este ranking de líneas debe llevar siempre el contraste con el equipo sin la combinación, el intervalo y la nota de muestra, y no presentarse como «los mejores» sin esa advertencia.

### Ajuste del 2026-12-06 (formaciones)
Alvaro pidió mostrar los **tríos solo en 4-2-3-1 y 4-3-3** (`LINE_FORMATIONS` en `analysis/lines.py`) y limitar los cuartetos a 4-4-2 y 4-1-4-1; con esa restricción solo quedó 1 cuarteto con 5 partidos juntos y Alvaro pidió **borrar la línea de cuartetos** (API, web, tabla y pruebas; la API responde 422 a `line=cuartetos`). Los equipos-partido con otra formación quedan fuera y se cuentan en la cobertura como «formación fuera de…». Las duplas de medios, centrales y delanteros no cambian.

### Ajuste del 2026-12-05 (después de ver los datos)
Alvaro pidió que desde 5 u 8 partidos ya se note una tendencia y que 20 o más partidos no sea «muestra justa». Se cambió así: el **mínimo publicado es 8** en las dos líneas (antes 20 y 15) y la etiqueta **«corta»** (antes «justa») solo aparece con **menos de 15 partidos juntos**, sin depender del mínimo. La página ofrece subir el mínimo (15, 20 o 30).

Lo que dicen los datos con ese mínimo, para no engañarse: hay 79 duplas de centrales y 46 de delanteros en la carrera, pero solo **4 de 79 y 4 de 46 se distinguen de su equipo sin ellas** (≈5-9 %, cerca de lo que saldría por azar). Con mínimo 20, 15 duplas y 1 se distingue. Bajar el mínimo agranda la lista, no la señal. Por eso el aviso «asociación, no causa» y el conteo de cuántas se distinguen siguen siempre visibles.
