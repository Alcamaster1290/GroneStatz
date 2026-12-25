# Score Perú: un puntaje de 1 a 80 para los jugadores de Liga 1, 2 y 3 — plan

> Para quien lo ejecute: usar `superpowers:subagent-driven-development` o `superpowers:executing-plans`. Los pasos llevan casillas (`- [ ]`). **Es un plan para aprobar: no se ha tocado código ni el paquete.** El prototipo de factibilidad vive fuera del repo (`C:\Users\Alvaro\AppData\Local\Temp\claude\C--Users-Alvaro\12e9d728-0ea5-4f61-82a3-3a4507dac863\scratchpad\score_peru\`: `l1_score.py`, `dch_bridge.py`). Todo se calculó sin red, leyendo el release actual de Liga 1 (esquema 1.27.0), el de competiciones (1.6.0) y las fichas curadas de Liga 1. La regla de móvil sigue vigente: nada de verificación móvil hasta la fase final (desplegado en Vercel y con usuarios activos). Los textos públicos no nombran fuentes; aquí sí, porque es un documento interno. Transfermarkt no se usa ni se cita en el método.

**Pedido de Alvaro (literal).** «Planifica un método de "score Perú" para poder puntuar a los jugadores de las ligas 1, 2 y 3 según la data disponible, del 1 al máximo de 80, donde el jugador más cercano a 80 debería ser Paolo Guerrero (por su trayectoria / ELO) o Eryc Castillo (por la cantidad de goles + asistencias en la temporada).»

**Objetivo.** Un número por jugador y temporada (y otro de trayectoria 2022-2026) que resuma su rendimiento comparado con los de su mismo puesto. La escala es monótona y exigente: 40 es un titular mediano de Liga 1 y 80 no se alcanza. Muestra un rango, o «dato insuficiente» cuando faltan minutos. Liga 2 y 3 entran con lo que tienen, con un descuento de nivel **medido** con los jugadores que cambian de liga, no supuesto.

**Resumen de lo que se encontró.**
1. **Eryc Castillo sí queda arriba con una fórmula honesta:** en 2026 es el 1.º (73,4) con el componente de volumen de goles + asistencias que el propio pedido menciona, y el 2.º (72,4, a 0,6 de Renzo Garcés) sin él. Lidera G+A de 2026 en los datos (23 + 7 = 30).
2. **Paolo Guerrero no queda arriba, y no se puede arreglar sin trucar.** En los datos solo están sus temporadas de 2024 a 2026 en Alianza Lima, con 40 a 42 años: 2025 fue muy buena (15.º-10.º, ≈66), 2026 no (puesto 113-122, ≈46-47) y su trayectoria 2022-2026 queda 62.ª-81.ª de 829 (≈52-54). Su carrera de antes (fuera de Liga 1 y la selección) **no está en ningún dato del repo**. Lo único que lo subiría es un índice de trayectoria externa curado y con fuente pública, que se propone como pieza aparte y no dentro del score (D6).
3. **Máximo honesto: 76,3** (Santiago González 2024), por la regla de cola fijada antes de mirar nombres. En cinco temporadas solo 19 de 1.872 temporadas de jugador superan 70.
4. **El puente entre ligas se puede medir:** 118 jugadores bajaron de Liga 1 a Liga 2 y 67 subieron (con ≥450' en ambas). Corregida la regresión a la media, Liga 2 queda ≈0,7 desviaciones por debajo de Liga 1 en la nota de la ficha y Liga 3 ≈0,5 por debajo de Liga 2. Los goles por 90 se reducen a la mitad al subir un escalón.

---

## 1. Inventario (cifras reales)

### 1.1 Liga 1 (paquete `gronestats/data/Liga 1 Peru/web/current/`)

`player_season` (2.656 filas, 55 columnas; incluye la fase final, ver memoria `jugadores-incluyen-fase-final`): `role` (G/D/M/F, el puesto más frecuente de la temporada), `age`, `matches`, `starts`, `minutes`, `rating`, `goals`, `assists`, `xg`, `npxg`, `xa`, `key_passes`, `big_chances_created`, pases, duelos, entradas, intercepciones, despejes, bloqueos, atajadas, etc. `goalkeeper_season` (205) trae `save_pct` y tiros al arco en contra. `player_match` (63.383) trae nota, minutos, goles y asistencias por partido.

| Temporada | Jugadores | Con ≥450' | Con <450' | xG | xA | rating | edad |
|---|---|---|---|---|---|---|---|
| 2022 | 546 | 366 | 180 | 99,6 % | **0 %** | 97,6 % | 98,4 % |
| 2023 | 538 | 391 | 147 | 100 % | **0 %** | 99,6 % | 99,1 % |
| 2024 | 516 | 356 | 160 | 100 % | **0 %** | 98,6 % | 97,7 % |
| 2025 | 546 | 391 | 155 | 100 % | **0 %** | 99,3 % | 97,8 % |
| 2026 | 510 | 366 | 144 | 100 % | 99,8 % | 99,2 % | 99,8 % |

**xA solo existe en 2026**: para comparar temporadas la creación se mide con `key_passes` (las cinco temporadas), no con xA. Roles: M 1.069, D 847, F 522, G 203 filas.

Además, **las fichas de DeChalaca de Liga 1** (`gronestats/data/Liga 1 Peru/{2020..2026}/dechalaca/curated/lineups.parquet` y `goals.parquet`) traen la misma nota de 1 a 20, los minutos de entrada y salida y los goles que Liga 2 y 3. Son la **moneda común** entre las tres ligas: la nota de la ficha y el `rating` de SofaScore del mismo jugador y temporada tienen r = 0,72 (n = 1.624, ≥450', cruce por nombre exacto normalizado). Minutos r = 0,98 y goles r = 1,00.

### 1.2 Liga 2 y 3 (paquete `gronestats/data/competiciones/web/current/`)

`lineups` (52.323): `player_key` (nombre normalizado), `club_key`, `starter`, `played`, `minute_in/out`, `minutes`, **`rating` (la nota 1-20 de la ficha, media 12,5, desviación 1,6)** y `seq` (orden en la ficha; `seq = 0` es el arquero titular en el 99,9 %). `goals` (3.928, con `own_goal`), `cards` (7.457), `matches`. **Ojo: Liga 2 solo está desde 2023 en el paquete, no desde 2020.**

| Liga y temporada | Jugadores (club) | Con ≥450' | Con nota |
|---|---|---|---|
| Liga 2 2023 / 2024 / 2025 / 2026 | 402 / 490 / 454 / 544 | 271 / 286 / 266 / 288 | 97-99 % |
| Liga 3 2025 / 2026 | 944 / 1.131 | 577 / 573 | 99 % / 91 % |

**Se puede puntuar:** participación (minutos, partidos, cuota de los minutos del club), goles y goles por 90, la nota de la ficha (que reúne todo lo demás), tarjetas y la separación de arquero/jugador de campo (`seq = 0`). **No se puede puntuar:** asistencias, tiros, xG, posición (hay un XI estimado con ~10 m de error, ver `liga2-3-sin-posiciones-ni-formacion`; sirve para el arquero, no para separar medios de delanteros), edad, nacionalidad. La identidad es `(player_key, club)` por nombre: dos jugadores homónimos se confunden (en Liga 1 hay dos «Jesús Castillo» en 2026), y no hay cruce con el `player_id` de Liga 1 salvo por nombre.

### 1.3 Paolo Guerrero y Eryc Castillo en los datos

| | id | Temporada | Club | Rol | Min | G | A | xG | rating | Edad |
|---|---|---|---|---|---|---|---|---|---|---|
| Guerrero | 338 | 2024 | Alianza Lima | F | 933 | 7 | 2 | 5,7 | 7,19 | 40,5 |
| | | 2025 | Alianza Lima | F | 1.576 | 15 | 3 | 10,4 | 7,34 | 41,5 |
| | | 2026 | Alianza Lima | F | 1.340 | 6 | 2 | 6,5 | 6,73 | 42,5 |
| Castillo | 338957 | 2025 | Alianza Lima | M | 2.107 | 6 | 5 | 6,9 | 7,02 | 30,4 |
| | | 2026 | Alianza Lima | M | 2.825 | **23** | **7** | 16,3 | 7,33 | 31,4 |

Castillo figura como M en `player_season` (2026: 19 partidos de M y 16 de F) y como F en `players`. Ninguno de los dos aparece en Liga 2 ni en Liga 3.

**Quién lidera G+A por temporada:** 2022 Luis Benites 25; 2023 Santiago Giordana 24; 2024 Martín Cauteruccio y Santiago González 37; 2025 Facundo Callejo 29; **2026 Eryc Castillo 30** (le siguen Carlos Garcés 23 y Álex Valera 22). **Acumulado 2022-2026:** Hernán Barcos 95, Álex Valera 88, Bernardo Cuesta 85… Guerrero suma 28 + 7 = 35 en tres temporadas. **Conclusión:** el lugar esperado de Castillo se sostiene con los datos. El de Guerrero solo se sostiene por una trayectoria que no está en los datos.

---

## 2. Diseño del método

### 2.1 Alternativas

| | Idea | A favor | En contra | Veredicto |
|---|---|---|---|---|
| **A** | **Índice compuesto por rol** con nota, producción por 90, creación o defensa, participación, contexto Elo y volumen de G+A; z dentro de temporada y rol; encogido por minutos; escala con anclas fijas | Compara arqueros, defensas, medios y delanteros con lo suyo. Es más estable que la nota sola dentro de cada rol (§3.3) | Los pesos son una decisión, no un ajuste | **Recomendada** |
| B | Producción pura (G+A totales y por 90) | Simple; Castillo 1.º por construcción | Deja a defensas y arqueros en el fondo y premia el puesto, no el rendimiento | Queda como tabla de «Estadísticas de Torneo» (ya existe), no como score |
| C | «Elo de jugador» (más/menos: cuánto cambia el Elo del club con él en cancha, con los minutos de entrada y salida de la ficha) | Es lo que más se parece a «ELO» del pedido | Muy ruidoso con 30-35 partidos y confundido con los compañeros. **No se midió** | Extensión opcional (T10) si su estabilidad supera a la de la nota |
| D | Trayectoria externa (selección, ligas extranjeras) | Es lo único que sube a Guerrero | No hay datos en el repo; habría que curar una tabla con fuente pública (por ejemplo, Wikipedia por la API de MediaWiki, CC BY-SA, como en Copa Perú) | Índice aparte, nunca mezclado en el score (D6) |

### 2.2 Componentes de A (pesos fijados antes de mirar nombres)

Cada métrica se convierte en z dentro de `(temporada, rol)`, sobre los jugadores con ≥450'. El compuesto de rendimiento se vuelve a estandarizar dentro de `(temporada, rol)`, así que cada puesto tiene la misma escala.

| Rol | rating | G+A/90 | npxG/90 | pases clave/90 | defensa/90 (entradas ganadas + intercepciones + despejes + bloqueos) | % de atajadas (encogido con 20 tiros) | participación (minutos / minutos del club) |
|---|---|---|---|---|---|---|---|
| F | .35 | .30 | .15 | .05 | | | .15 |
| M | .40 | .20 | .05 | .15 | | | .20 |
| D | .55 | .05 | | | .15 | | .25 |
| G | .50 | | | | | .25 | .25 |

Encima del compuesto se suman dos términos comunes a todos los roles:
- **Contexto:** 0,15 × z del Elo medio del club antes de cada partido de la temporada (`title_race.Elo` con `parametros_elo.json`, liga más fase final). Medido: con 0, 0,15 o 0,3 el orden de arriba no cambia.
- **Volumen:** 0,15 × z de los goles + asistencias **totales** de la temporada, sobre todos los roles. Es el criterio del pedido («cantidad de goles + asistencias»). Premia decidir partidos y jugar mucho a la vez, pero no los minutos solos.

### 2.3 Puestos

Liga 1 usa `player_season.role`. **Liga 2 y 3 no tienen puesto.** Solo se separa el arquero (`seq = 0` en más de la mitad de sus titularidades): en los arqueros, nota .75 y participación .25; en el resto, una sola bolsa de jugadores de campo con nota .60, goles/90 .25 y participación .15. **Consecuencia que se dice en la web:** en Liga 2 y 3 los defensas quedan algo por debajo de los delanteros con la misma nota. La alternativa es usar la línea del XI estimado (`xi_estimate`), pero su error (~10 m, línea dudosa en medios y delanteros) no lo justifica en la primera entrega.

### 2.4 Comparar las tres ligas sin inventar

1. **Moneda común:** la ficha (nota de 1 a 20 y goles) existe en las tres ligas. En Liga 1 vale como sustituto del rating de SofaScore (r = 0,72).
2. **Puente con jugadores que cambian de liga** (mismo `player_key`, ≥450' en las dos temporadas consecutivas, sin homónimos en la misma liga y temporada; `dch_bridge.py`). La nota es relativa a cada liga (la media es ~12 en todas), así que el salto se mide en z de nota, corregido por la regresión a la media de quien se queda en su liga (r de z de nota de un año al siguiente: Liga 1 0,44, Liga 2 0,27, Liga 3 0,39):

| Cambio | n | z de nota antes → después | Esperado sin salto de nivel | Salto |
|---|---|---|---|---|
| Liga 1 → Liga 2 | 118 | −0,67 → +0,22 | −0,29 | **+0,51** |
| Liga 2 → Liga 1 | 67 | +0,82 → −0,61 | +0,22 | **−0,83** |
| Liga 2 → Liga 3 | 46 | −0,39 → +0,42 | −0,11 | +0,53 |
| Liga 3 → Liga 2 | 33 | +0,45 → −0,32 | +0,18 | −0,50 |
| Liga 3 → Liga 1 | 9 | +0,53 → −0,70 | +0,21 | −0,91 (n mínimo) |

**Estimación:** Liga 2 está ≈0,67 desviaciones por debajo de Liga 1, y Liga 3 ≈0,5 por debajo de Liga 2 (≈1,2 por debajo de Liga 1, coherente con los 9 que saltaron dos escalones). Los goles/90 confirman el orden: 0,07 → 0,13 al bajar y 0,19 → 0,09 al subir. **Límites:** quien cambia de liga no es una muestra al azar (sube con su club o baja porque juega poco), la identidad es solo por nombre y la cadena Liga 1-Liga 3 descansa en n = 13. Por eso Liga 2 y 3 llevan insignia y un rango más ancho (D5). La versión final ajusta el descuento con todos los pares a la vez (un modelo de efectos de liga y de jugador) y con intervalos por remuestreo de jugadores.

### 2.5 Encogimiento

- **Temporada:** z_final = z × min / (min + 900). Equivale a sumar 10 partidos completos en la media del rol. Con <450' no hay score («dato insuficiente»: 144 jugadores en 2026). Entre 450' y 899' se muestra como «provisional».
- **Trayectoria 2022-2026:** 0,7 × media ponderada (minutos × 0,7^(2026 − temporada)) + 0,3 × la mejor temporada con ≥900', y todo × min_totales / (min_totales + 2.700). Una sola temporada buena no basta para estar arriba: Juan Freytes, con una temporada, es 10.º sin el término de volumen y sale del top 15 con él.

### 2.6 Escala de 1 a 80

Las anclas se fijan **una vez** con todas las temporadas de jugador de Liga 1 2022-2026 con ≥450' (n = 1.872) y se guardan versionadas (`escala_v1`). No se recalculan en cada build, para que la escala no se mueva sola:
- de z mínimo a p50 → 1 a 40, lineal; p50 a p90 → 40 a 60; p90 a p99 → 60 a 70;
- por encima de p99: 70 + 10 × (1 − e^(−(z − p99)/τ)), con τ = z_máx − p99. **80 es una asíntota: nadie llega.** El máximo histórico cae, por construcción, en 70 + 10 × (1 − e⁻¹) = 76,3.

**Qué significa cada cifra:** 40 = titular mediano de Liga 1 en su puesto; 60 = el 10 % mejor de su puesto; 70 = el 1 % mejor (unas 4 temporadas de jugador por año); 75 o más = temporada histórica (2 en cinco años). Si se quiere que lo excepcional se acerque más a 80, la regla general es τ = (z_máx − p99)/2: el máximo histórico sube a 78,6 y Castillo 2026 a 75,7. **El orden no cambia.** No se calibra con ningún jugador concreto.

### 2.7 Incertidumbre

Rango p10-p90 por remuestreo de los partidos del jugador (bootstrap de `player_match` y, para xG, de `shot_events`; 200 réplicas), recalculando con las anclas fijas. Se muestra «73 (70-75)». **No se prototipó**: es la tarea T4. Liga 2 y 3 suman además la incertidumbre del descuento de liga.

### 2.8 Qué no hacer

- No premiar solo minutos (la participación pesa .15 a .25 y el encogimiento ya exige minutos).
- No usar ni mezclar el valor de mercado ni nada de Transfermarkt.
- No poner a mano a nadie arriba ni calibrar la escala con un jugador.
- No mezclar la trayectoria externa en el score de rendimiento.
- No usar xA en temporadas sin xA (rellenarla con cero castigaría 2022-2025).
- No comparar las notas de la ficha entre ligas sin el descuento.
- No sumar las copas (cuando existan) sin decidirlo: el plan continental deja `player_season` como liga más fase final.

---

## 3. Prototipo de factibilidad (resultados)

### 3.1 Top 15 de 2026 (A con volumen; `l1_score.py 0.15 0.15`)

1. Eryc Castillo (Alianza Lima, M) **73,4** · 2. Renzo Garcés (Alianza Lima, D) 71,3 · 3. Yoshimar Yotún (Sporting Cristal) 71,2 · 4. Nicolás Quagliata (Melgar) 69,7 · 5. Javier Sanguinetti (Sport Huancayo) 69,2 · 6. Jairo Concha (Universitario) 68,8 · 7. Carlos Garcés (Cienciano, F) 68,5 · 8. Alejandro Hohberg (Cienciano) 68,1 · 9. Álex Valera (Universitario) 67,5 · 10. Bernardo Cuesta (Melgar) 67,5 · 11. Jairo Vélez 66,2 · 12. Facundo Callejo 65,9 · 13. Marcos Lliuya 65,9 · 14. Franco Torres 65,1 · 15. Fernando Gaibor 64,6.
**Sin el término de volumen:** Renzo Garcés 73,0 y Castillo 72,4. El resto, casi igual.

### 3.2 Top 15 de la trayectoria 2022-2026

Iván Colman 69,1 · Santiago González 66,9 · Jairo Concha 65,9 · Álex Valera 64,7 · Renzo Garcés 64,6 · Alejandro Hohberg 64,4 · **Eryc Castillo 64,3 (7.º, solo dos temporadas)** · Marcos Lliuya 63,7 · Ignácio 63,7 · Martín Cauteruccio 63,4 · Kevin Sandoval 62,9 · Bernardo Cuesta 62,8 · Facundo Callejo 62,7 · Yoshimar Yotún 62,6 · Williams Riveros 62,5. **Paolo Guerrero: 53,6 (62.º de 829).** Hernán Barcos, el máximo en G+A acumulados, queda 27.º (59,7): mucha producción, pero con una nota por debajo de los mejores de su puesto.

**Máximo por temporada:** 2022 73,9 (Kevin Sandoval) · 2023 73,0 · 2024 **76,3** (Santiago González 14 + 23) · 2025 75,0 (Iván Colman) · 2026 73,4.

### 3.3 Estabilidad (la misma persona, ≥900' en s y s+1, n = 679)

Score r = 0,59 (Spearman 0,58). **Dentro de cada rol**, el score es más estable que el rating solo: D 0,54 frente a 0,44, F 0,49 frente a 0,39, M 0,73 frente a 0,66 y G 0,23 frente a 0,13. **Los arqueros son poco estables** (D3). Lección de `estadisticas-de-torneo-lineas`: un puntaje con muchas variables no siempre supera a una sola métrica. Aquí sí la supera en los cuatro roles, pero hay que volver a comprobarlo fuera de muestra (T3). Ficha de Liga 2/3 (versión mínima): r = 0,41 en Liga 2 y 0,48 en Liga 3 (Liga 1 con la ficha: 0,48).

### 3.4 Sensatez (criterio de conocedor)

El top 10 de 2026 es verosímil: el goleador-asistidor del año, los mejores creadores (Yotún, Quagliata, Concha, Sanguinetti, Hohberg), los goleadores con buena nota (los Garcés, Valera, Cuesta) y un central de Alianza (Renzo Garcés) que la nota de SofaScore premia mucho. **Dudas que la revisión en frío debe mirar:** (1) que un central sea 1.º sin el volumen depende casi solo del rating; (2) Barcos, 27.º en trayectoria, puede chocar con la intuición; (3) el top 5 de Liga 2 y 3 (Breidy Goluz 18 goles en Unión Comercio; Jorge Jiménez 16 en Unión Santo Domingo) es coherente con los goleadores, porque la nota y los goles pesan casi todo.

### 3.5 Guerrero, con honestidad

Su único dato que alcanza la élite es 2025: 15 goles en 1.576' (0,86 por 90), rating 7,34, entre 10.º y 15.º. En 2026 bajó a 6 goles y rating 6,73 (puesto 113-122). Ningún peso razonable de Elo lo sube (con Elo 0,3: 2026 puesto 94; trayectoria 70.ª). **Lo que cambiaría su lugar es un componente de trayectoria externa** (temporadas, goles y partidos fuera de Liga 1 y con la selección), que no existe en los datos. Si Alvaro lo quiere, va como índice aparte, con fuente pública y su propia insignia (D6).

---

## 4. Decisiones que necesita Alvaro

| # | Decisión | Opciones | Recomendación y consecuencia |
|---|---|---|---|
| D1 | Unidad | (a) por temporada (principal) y de trayectoria; (b) solo temporada; (c) solo trayectoria | **(a)**: la temporada responde «quién es el mejor ahora» y la trayectoria premia la continuidad (Castillo 1.º en 2026, 7.º en trayectoria) |
| D2 | Volumen de G+A (0,15) y contexto Elo (0,15) | (a) los dos; (b) solo Elo; (c) ninguno | **(a)**: el volumen es el criterio del pedido y pone a Castillo 1.º sin tocar a nadie más. Sin él, 1.º es un central por 0,6 |
| D3 | Arqueros | (a) misma escala, fórmula propia y rango más ancho; (b) escala aparte; (c) fuera de la primera entrega | **(a)**, con la nota «estimación menos estable» (estabilidad 0,23) |
| D4 | Peso de la trayectoria | decaimiento 0,5 / **0,7** / 0,85 por año; media/pico 70/30; encogimiento 2.700' | **0,7 y 70/30**. Con 0,85 pesa más el pasado (favorece a Barcos y Guerrero 2025) |
| D5 | Liga 2 y 3 | (a) misma escala con descuento medido (§2.4) e insignia «Liga 2/3, estimado con menos datos»; (b) escala propia por liga, no comparable; (c) solo Liga 1 en la primera entrega | **(c) y después (a)**: Liga 1 primero (tiene posición y xG); Liga 2/3 en una segunda fase con el descuento ajustado y su rango |
| D6 | Trayectoria externa (lo que subiría a Guerrero) | (a) índice aparte «Trayectoria» con tabla curada y fuente pública; (b) mezclarla en el score; (c) no hacerla | **(c) por ahora, (a) si lo pide**. Nunca (b): mezclaría rendimiento medido con fama |
| D7 | Nombre y lugar | «Score Perú» / «Índice GroneStatz» / «Nota GS»; ficha del jugador (cifra con rango), tabla en «Estadísticas de Torneo», plantilla del club | Nombre a elección de Alvaro. Primero en la ficha y en una tabla «Mejores por puesto». El texto público explica la escala sin nombrar fuentes |
| D8 | Cuándo se recalcula | (a) en cada build del paquete (tras cada fecha), con anclas fijas; recalibrar solo al cerrar la temporada y con aviso; (b) recalibrar en cada build | **(a)**: el número de un jugador solo cambia porque jugó. Si se recalibra, sube `scale_version` |

---

## 5. Riesgos y supuestos

- **Rating de SofaScore**: es el componente más pesado y es una caja negra; favorece a centrales de equipos dominantes. Mitigan el z por rol y el resto de los componentes.
- **El rol es el puesto más frecuente**: los híbridos como Castillo (M/F) se miden como medios. La alternativa, mezclar por minutos en cada puesto, queda pendiente (T1, opcional).
- **Homónimos en Liga 2/3**: el `player_key` es un nombre. El puente excluye a los repetidos, pero la ficha pública podría juntar a dos personas.
- **Liga 2 desde 2023**: la trayectoria de Liga 2 cubre cuatro años; la de Liga 3, dos.
- **Esquema:** el plan continental también reserva 1.28.0. Quien construya primero toma el siguiente libre (1.28.0 o 1.29.0) y anota la nota en `schema.py`.

---

## 6. Tareas (en este orden; cada una con pruebas y commit)

- [ ] **T0. Decisiones D1-D8 (Alvaro).**
- [ ] **T1. `gronestats/analysis/player_score.py` (puro; Claude; mediano).** Componentes (§2.2), z por `(temporada, rol)`, encogimiento (§2.5), mapa de escala con anclas leídas de `docs/recursos-dashboard/datos-de-apoyo/score-peru/escala_v1.json` y trayectoria. *Pruebas* (`tests/test_player_score.py`): mapa monótono, 1 ≤ score < 80 siempre; <450' da nulo con motivo; menos minutos acercan a 40; cambiar el rol cambia la bolsa; xA ausente no penaliza; mismo resultado con filas desordenadas; **ningún `player_id` en el código** (prueba que busca ids literales).
- [ ] **T2. `scripts/fit_score_peru.py` (Claude; pequeño).** Calcula y escribe las anclas (`p50`, `p90`, `p99`, `z_max`, `τ`, `n`, fecha, temporadas) y un informe con el top 15 por temporada y por rol para revisarlo. Las anclas solo se reescriben con `--recalibrar`.
- [ ] **T3. Retroprueba (Claude; mediano). Es lo que hace honesto el método.** (1) Estabilidad dentro de cada rol, de s a s+1, frente al rating solo y G+A/90 solo: el score debe igualar o superar al rating en D, M y F; si no, se simplifica a menos componentes. (2) Validez predictiva: el score de s predice la nota y la producción de s+1 mejor que el rating de s (Spearman, por rol). (3) Revisión en frío por un agente distinto, solo con la lista de los top 20 por temporada y una rúbrica escrita antes (§3.4). Criterio: sin la retroprueba aprobada no se publica.
- [ ] **T4. Incertidumbre (Claude; mediano).** Bootstrap de partidos (200 réplicas, semilla fija) → `lo`, `hi`; estado `ok` / `provisional` (450-899') / `insuficiente` (<450'). *Prueba:* el rango se estrecha con más minutos; el puntaje cae dentro de su rango.
- [ ] **T5. Tablas en el paquete de Liga 1 (Claude; mediano).** Grupo opcional `score` con `player_score` (`season, player_id, team_id, role, minutes, score, lo, hi, status, z_perf, z_elo, z_vol, scale_version`; clave `season, player_id`) y `player_score_career` (`player_id, score, lo, hi, seasons, minutes, last_season, scale_version`). Esquema **1.28.0 o el siguiente libre**. *Validación* (falla cerrado): 1 ≤ score < 80; lo ≤ score ≤ hi; nulo si y solo si `status = insuficiente`; claves únicas; una sola `scale_version` por release. **Orden de despliegue: reconstruir (`py -3.11 -m gronestats.web_bundle.build`) ANTES de reiniciar la API.**
- [ ] **T6. API (Claude; pequeño).** `GET /v1/seasons/{season}/score?role=&limit=` y un bloque `score` (temporada y trayectoria, con rango y estado) en `GET /v1/players/{player_id}`. *Pruebas:* con release sin la tabla, 404 limpio y la ficha sigue funcionando; orden y filtros por rol.
- [ ] **T7. Web (Claude; mediano).** Cifra con rango en la ficha del jugador (`web/app/jugadores/[slug]`) y la tabla «Mejores por puesto» en «Estadísticas de Torneo». Texto que explica 40/60/70 y que 80 no se alcanza, sin nombrar fuentes. Medido solo en escritorio (1280 px, tema claro y oscuro); **el móvil queda para la fase final**.
- [ ] **T8. Fase 2: Liga 2 y 3 (Claude; mediano-grande).** `scripts/fit_league_bridge.py` (efectos de liga con todos los pares y su intervalo por remuestreo de jugadores), `player_score` en el paquete de competiciones (esquema 1.7.0), insignia y rango más ancho. *Pruebas:* el descuento sale del ajuste, no de una constante; un homónimo en la misma liga y temporada queda fuera del puente.
- [ ] **T9. Recalibración de cierre de temporada (Claude; pequeño).** `--recalibrar` al cerrar 2027, nueva `scale_version` y nota en `release_log`.
- [ ] **T10. (Opcional) Elo de jugador (más/menos con la ficha).** Primero solo medir su estabilidad; entra como componente si supera a la nota.
- [ ] **T11. (Opcional, D6) Índice de trayectoria externa.** Tabla curada con fuente pública, aparte del score.

---

## Qué no se sabe todavía

- El rango real por bootstrap (§2.7, no prototipado) y si el top 10 cambia dentro de esos rangos (Castillo y Renzo Garcés están a menos de 2 puntos).
- El descuento de Liga 3 a Liga 1 se apoya en n = 13 directos. No se separó el efecto de quien baja con su club del de quien cambia de club.
- Si los pesos de §2.2 sobreviven la retroprueba fuera de muestra (T3): se fijaron a criterio, no se ajustaron.
- Si el «ELO» del pedido se refiere al Elo del club (incluido como contexto) o a una trayectoria tipo ranking. Si es lo segundo, no hay datos (D6).
- Cómo se ve en la web: no hay nada que medir todavía.

## Fuentes consultadas

Paquete de Liga 1 (`player_season`, `player_match`, `players`, `goalkeeper_season`, `matches`, `final_matches`, `teams`), fichas curadas de Liga 1 2022-2026, paquete de competiciones (`lineups`, `goals`, `matches`), `gronestats/analysis/title_race.py` (`Elo`, `EloParams`), `preseason.py` (`run_elo`, `liga2_frame`), `docs/recursos-dashboard/datos-de-apoyo/title-race/parametros_elo.json`, `gronestats/web_bundle/schema.py` (1.27.0), plan `2026-12-22-torneos-continentales-peru.md` (reserva 1.28.0) y las memorias `jugadores-incluyen-fase-final`, `liga2-3-sin-posiciones-ni-formacion`, `nacionalidad-extranjeros-liga1`, `tablas-jugadores-y-simulacion-2027` y `comparar-temporadas-e1-e8`.
