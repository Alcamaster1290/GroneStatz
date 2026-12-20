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

### Ajuste del 2026-12-19: «Estadísticas de Torneo» (puntaje compuesto, mínimo 3, sin etiquetas)
Alvaro pidió una sola pestaña «Estadísticas de Torneo» (en las 3 ligas; en Liga 1 muestra las líneas), con más variables que el goles a favor o en contra, conclusiones con pocos datos, **sin** anotaciones de «falta evidencia» y un puntaje que combine variables con pesos ajustados. Decisiones: regresión ridge que predice los puntos del equipo, entrenada con 4 temporadas y evaluada en la quinta, con los pesos publicados; orden por el puntaje encogido hacia el promedio y una probabilidad de «mejora a su equipo»; una sola nota metodológica al pie; **mínimo 3 partidos juntos** (antes 8).

Qué se construyó (`gronestats/analysis/line_score.py`, el docstring tiene cada fórmula):
- **Variables nuevas por combinación** con los mismos minutos exactos y el mismo on/off de `line_minutes.py`: tiros a favor y en contra por 90 (on, off y diferencia); porterías imbatidas (partidos juntos sin recibir gol, su proporción y la del equipo sin ellos); goles, asistencias, tiros y xG de los integrantes mientras están juntos (por 90 y como proporción de lo que hizo el equipo en ese tiempo, junto a `fair_share` = integrantes / 10). Los **pases clave** por jugador no existen en el paquete (`bigChanceCreated` es del equipo por partido y los tiros no traen pasador): las oportunidades creadas son los tiros y el xG del equipo con la combinación en cancha, y las asistencias son el aporte individual.
- **Relativas a las demás agrupaciones**: `z_<variable>` (ponderado por partidos, orientado: más es mejor) y `pct_<variable>` dentro de la línea y el alcance.
- **Puntaje**: Σ peso × z, en puntos por partido sobre el promedio del alcance. Para no caer en la tautología (ajustar contra el resultado de los mismos partidos), las variables de una mitad de los partidos de cada combinación predicen los puntos de la otra mitad. Ridge con pesos no negativos (las variables vienen orientadas) y penalización hacia una línea base (la métrica actual o la xGD por 90, la que mejor valide); penalización y línea base se eligen dejando una temporada fuera **dentro** de las de entrenamiento, y el conjunto se evalúa dejando fuera cada una de las cinco temporadas. `line_weights` publica pesos, penalización, k y validación.
- **Encogimiento** `n / (n + k)` con k empírico por línea (ruido entre mitades / varianza verdadera) y **`p_improves`** por bayes empírico normal sobre el contraste on − off del puntaje (bootstrap por partido); con pocos partidos queda cerca de 0,5.
- `rank` pasa a ordenar por `score_shrunk`; el puesto viejo queda en `rank_metric`. `sample` y `distinguishable` siguen como columnas por compatibilidad, pero la API no las usa. Esquema 1.24.0.

Lo que dijeron los datos (2022-2026, validación dejando una temporada fuera; correlación de rangos de la predicción con los puntos de la otra mitad, media de los cinco pliegues): **ninguna combinación de variables predijo mejor que una sola métrica.** Las diferencias de error entre modelos son de décimas de punto porcentual. La validación eligió goles recibidos por partido en centrales (ρ 0,15 la métrica actual; la elección dentro de cada pliegue dio 0,12), xGD por 90 en medios (0,18 contra 0,13 de los puntos por partido) y en delanteros (0,24 contra 0,15 de los goles a favor). En tríos no hay señal fuera de muestra: ninguna variable predice los puntos de la otra mitad mejor que el promedio, y el puntaje conserva la dirección de los puntos por partido con un peso mínimo. Con tan pocos partidos por mitad (2 a 10) el resultado de un equipo es casi todo ruido; el puntaje publicado es el mejor justificado, no uno que prediga mucho. Las variables nuevas se muestran igual, como contexto relativo.

### Revisión en frío del 2026-12-20 (lo que cambió)
- **«% de mejora» sobreconfiado.** Con 3 victorias de 3 la varianza bootstrap del lado «con» era cero y salían p = 0,999 con 3-5 partidos (106 filas con p > 0,9). Ahora el error sale del ruido por partido de la línea (σ·√(1/e_con + 1/e_sin)) y la dispersión real τd² se estima con mitades disjuntas por fecha (partidos con y sin). Resultado medido: τd² es **negativo en las cuatro líneas** (z de −0,12 a −2,90): la diferencia con y sin de una mitad no anticipa la de la otra. Por eso `p_improves` queda **nula en todas las filas** y la API trae un aviso público por línea (`notice`). Si con más temporadas aparece señal, se publica sola (umbral: τd² mayor que 1,645 errores estándar, con al menos 10 combinaciones con mitades).
- **Encogimiento con partidos efectivos.** n cuenta minutos exactos juntos / 91 cuando el puntaje se mide por minutos (xGD por 90 en medios y delanteros); k se estima en las mismas unidades.
- **Sin datos, sin puntaje.** Una combinación sin minutos exactos en una línea medida por minutos tiene puntaje nulo (antes recibía el promedio).
- **Empates.** `rank` comparte puesto en empates de puntaje (en centrales, por los goles recibidos por partido, son muchos); `order` es la posición única, desempatada por el promedio de los z de las demás variables de la línea.
- **`line_weights` sin ambigüedades.** Fuera `model_beats_baseline`; ahora `beats_current_metric`, `beats_null`, `single_variable`, `signal_score`, `signal_improves`, `signal`, `alpha_infinite`, `prior_weight`, `is_current_metric`; `is_baseline` marca la variable que lleva el peso y `baseline_weight` es el peso de la métrica actual sola. En tríos el puntaje no supera al promedio fuera de muestra (`signal_score` falso) y la API lo dice.
- **API.** Ya no envía `sample`, `distinguishable`, `distinguishable_min` ni `p_better` (siguen en el paquete). Ordena por `order`.
- **Pruebas.** Cada garantía central tiene una prueba que falla si se rompe (tautología, encogimiento del puntaje y de la probabilidad, selección interna sin fuga, pesos no negativos, «off» con partidos sin, contraste con partidos sin, probabilidad nula sin señal), más una calibración sintética y otra con el release real que se omite si falta.

### Segunda revisión del 2026-12-20: mitades equilibradas por localía
La liga alterna local y visita casi fecha a fecha: partir los partidos en 1.º, 3.º... contra 2.º, 4.º... dejaba casi todos los de local en una mitad. Como el «con» y el «sin» se parten por separado, las dos mitades del contraste llevaban la ventaja de local con signo opuesto y el producto dA·dB salía negativo aunque hubiera señal (es el resultado «sin señal en ninguna línea» de la primera revisión, que se retira). Ahora toda partición en mitades (las del ajuste del puntaje y las del «% de mejora») alterna dentro de los partidos de local y dentro de los de visita, y el error de τd² sale de un bootstrap por equipo-temporada (las duplas de un equipo comparten partidos). La corrección se aplicó por ser un defecto de diseño, antes de mirar el resultado.

Antes y después (2022-2026; Spearman medio de los 5 pliegues, RMSE de puntos por partido; z del «% de mejora» con error por equipo-temporada):

| Línea | Variables con peso (después) | Spearman modelo antes → después | Métrica actual antes → después | RMSE modelo / nulo después | k antes → después | τd² z antes → después | «% de mejora» |
|---|---|---|---|---|---|---|---|
| centrales | 5 (goles a favor por 90, xG en contra, goles recibidos, imbatidas, xGD) | 0,118 → 0,226 | 0,150 → 0,219 | 0,6215 / 0,6456 | 14,1 → 5,2 | −0,12 → 2,37 | se publica |
| medios | xGD por 90 (casi todo el peso) | 0,177 → 0,266 | 0,132 → 0,191 | 0,6950 / 0,7316 | 7,3 → 3,4 | −1,24 → 2,26 | se publica |
| tríos | xGD por 90 (casi todo el peso) | −0,040 → 0,175 | −0,050 → 0,152 | 0,7945 / 0,7658 (peor que el promedio) | 200 → 14,8 | −2,90 → 0,82 | nulo |
| delanteros | xGD por 90 | 0,236 → 0,278 | 0,147 → 0,087 | 0,7238 / 0,7517 | 6,1 → 3,4 | −0,18 → 0,87 | nulo |

Con k más chico, combinaciones de 3 o 4 partidos entran más arriba que antes (p. ej. el n.º 1 de centrales de la carrera tiene 3 partidos, 2,5 efectivos): el encogimiento es el que dicen los datos, no uno fijado a mano.

### Tercera revisión del 2026-12-20: todo fuera de muestra y variables propias de cada línea
- **k y τd² fuera de muestra.** Se calculaban con los pesos finales, ajustados sobre las mismas mitades: el puntaje parecía más estable de lo que es (k bajo, combinaciones de 3 partidos arriba) y la señal del «% de mejora» salía de la selección. Ahora las mitades de cada temporada se puntúan con los pesos del pliegue que la dejó fuera. No hizo falta piso para k: en el top 5 de la carrera de cada línea hay a lo sumo una combinación de menos de 5 partidos efectivos.
- **Umbral del «% de mejora»** 2,24 errores estándar (Bonferroni por las 4 líneas, error por equipo-temporada) y tope publicado en [0,10; 0,90] con `p_improves_capped`.
- **Variables propias de cada línea.** Centrales: goles recibidos por partido, xG, tiros y goles en contra por 90, imbatidas. Medios y tríos: tiros y xG a favor por 90, asistencias de los integrantes, puntos por partido, xGD por 90. Delanteros: goles, tiros y xG de los dos por 90, goles por partido, goles y xG a favor por 90, xGD por 90.
- **Regla del error estándar.** «Mejor que la métrica anterior» solo si el Spearman medio por temporada la supera en más de 1 error estándar de las diferencias (y con menor RMSE); si no, «equivalente», que se publica igual con un aviso de equivalencia.
- **Pesos por debajo del 2 % del principal a 0.**

| Línea | Variables con peso (antes → después) | Spearman modelo / anterior (después) | Diferencia ± error estándar | RMSE modelo / anterior / nulo | Resultado | k antes → después | z de τd² antes → después | «% de mejora» |
|---|---|---|---|---|---|---|---|---|
| centrales | 5 con goles a favor por 90 al frente → xG en contra por 90 0,118, imbatidas 0,027, goles recibidos 0,014 y por 90 0,011 | 0,187 / 0,219 | −0,032 ± 0,033 | 0,6347 / 0,6319 / 0,6456 | equivalente | 5,2 → 19,1 | 2,37 → 1,31 | nulo |
| medios | xGD por 90 y 4 pesos diminutos → xGD por 90 0,217, puntos por partido 0,011 | 0,268 / 0,191 | +0,076 ± 0,025 | 0,6945 / 0,7170 / 0,7316 | mejor | 3,4 → 3,8 | 2,26 → 2,09 | nulo |
| tríos | xGD por 90 y pesos diminutos → xGD por 90 0,142, xG a favor 0,008, tiros 0,007 | 0,191 / 0,152 | +0,039 ± 0,048 | 0,7943 / 0,7828 / 0,7658 | equivalente, peor que el promedio | 14,8 → 200 | 0,82 → −0,40 | nulo |
| delanteros | xGD por 90 → xGD por 90 0,131, tiros de los dos por 90 0,056 | 0,288 / 0,087 | +0,201 ± 0,041 | 0,7236 / 0,7517 / 0,7517 | mejor | 3,4 → 4,2 | 0,87 → 0,43 | nulo |

Con todo medido fuera de muestra, el «% de mejora» no tiene señal suficiente en ninguna línea (medios queda en 2,09 frente a 2,24): no se publica. La API lo dice con una frase corta en la nota y un aviso por línea.

