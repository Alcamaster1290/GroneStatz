> **Correcciones de la revisión en frío (2026-12-05).** Las cifras de este informe se reprodujeron desde cero y coinciden. Se corrige la lectura: (1) el reparto «65-75 % ocasiones / 25-35 % definición» lo inflan los penales; con tres partes la brecha de goles en contra es penales 27 %, xGA sin penales 38 %, definición y portería sin penales 35 %; (2) los 10 penales de 2026 están cerca de la media de la liga (7,06), lo atípico fueron los 2-3 de 2023-25: parte es regresión a la media; (3) sin penales el salto de xGA es percentil 90, no 98, y el % de paradas es 73,9 % (7.º), no 70 %; (4) el veredicto correcto por diferencia de gol (−0,67, IC95 −1,34 a −0,02) es **SÍ, peor como equipo, por la defensa**, no «en parte»; (5) 2020-2021 no son homogéneos (burbuja); (6) «Corzo ya no está» es falso. Detalle en `docs/plan-respuesta-rapida-comparar-temporadas.md` §5.

# ¿Universitario jugó peor en 2026 que en el tricampeonato 2023-2025?

Datos al 29-11-2026 (release `20261205_013619` en disco; la API sirve `20261205_001904`, mismas cifras). Base: **fase regular (Apertura + Clausura)**, por partido. La fase final (play-offs y finales: 2023 U–Alianza, 2026 Huancayo–U 0-0 del 29-11) queda **fuera**; con dos o tres partidos no cambia ningún promedio y en 2026 la llave sigue abierta. En 2020-2021 la fuente son las fichas curadas por temporada (solo resultados, goles con minuto, tarjetas, alineaciones y entrenador). No hay xG ni tiros para esos años.

## Resumen ejecutivo

- **Sí, en parte.** En 2026 Universitario fue **claramente peor en defensa** y **no peor en ataque**. Los puntos bajaron (1,79 por partido frente a 2,18 en 2023-25), pero esa caída sola no se distingue del azar (IC95 −0,86 a +0,08; p≈0,06).
- La defensa sí empeoró de forma real: concedió 1,26 goles por partido frente a 0,61 (+0,66; IC95 +0,28 a +1,04; p≈0,0004). También concedió más ocasiones: 1,12 de xGA frente a 0,69, y 12,2 tiros recibidos frente a 9,2. Además dejó la portería a cero en el 26 % de los partidos (antes, 46-59 %).
- Unos dos tercios del aumento de goles en contra vienen de ocasiones concedidas (xGA); el tercio restante es definición rival y portería (paradas: 70 %, puesto 9.º, frente a 77-83 %, puestos 1.º-2.º). Los penales en contra (10 frente a 2-3) explican ~41 % del aumento de xGA.
- El salto del xGA (+0,46 por partido respecto de 2025) está en el percentil 98 de los cambios interanuales de la liga. No es ruido normal: hay un cambio estructural.
- **Contexto histórico:** 2026 se parece a 2020-2022, la Universitario anterior al tricampeonato (1,69-1,93 pts por partido; diferencia de gol en z de +0,9 a +1,1). El tricampeonato (z de +1,6 a +2,0) fue lo excepcional, y 2026 vuelve a ese nivel base. Aun así, U terminó **2.º en la acumulada**, 3.º en xPts y 2.º en xGA de la liga.
- Las dos fuentes (parquets propios y API/web) coinciden al céntimo en todas las cifras de equipo. Las fichas curadas cuadran exactas en 2022-2024 y explican sus diferencias en 2025-2026 (fichas faltantes).

## Tabla comparativa 2020-2026 (fase regular, por partido; entre paréntesis, puesto en la liga)

| Año | Fuente | PJ | Equipos | Pts/PJ | GF/PJ | GC/PJ | DG/PJ (z en la liga) | % victorias | % portería a cero | xG a favor | xGA | xPts/PJ |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2020 | fichas | 28 | 20 | 1,93 (2.º) | 1,79 (2.º) | 1,25 (10.º) | +0,54 (+1,1) | 57 % | 32 % | — | — | — |
| 2021 | fichas | 26 | 18 | 1,81 (3.º) | 1,65 (3.º) | 1,15 (5.º) | +0,50 (+0,9) | 50 % | 31 % | — | — | — |
| 2022 | release | 36 | 19 | 1,69 (6.º) | 1,39 (8.º) | 0,81 (2.º) | +0,58 (+0,9) | 47 % | 42 % | 1,36 (8.º) | 0,92 (3.º) | 1,63 (6.º) |
| **2023** | release | 36 | 19 | 2,03 (2.º) | 1,58 (2.º) | 0,61 (2.º) | +0,97 (+1,6) | 61 % | 56 % | 1,49 (3.º) | 0,72 (1.º) | 1,86 (1.º) |
| **2024** | release | 34 | 18 | 2,26 (1.º) | 1,85 (3.º) | 0,50 (1.º) | +1,35 (+1,7) | 68 % | 59 % | 1,47 (4.º) | 0,71 (2.º) | 1,85 (3.º) |
| **2025** | release | 35 | 19 | 2,26 (1.º) | 1,91 (1.º) | 0,71 (1.º) | +1,20 (+2,0) | 69 % | 46 % | 1,90 (1.º) | 0,66 (1.º) | 2,11 (1.º) |
| **2026** | release | 34 | 18 | 1,79 (2.º) | 1,76 (2.º) | 1,26 (5.º) | +0,50 (+1,1) | 50 % | 26 % | 1,62 (4.º) | 1,12 (2.º) | 1,68 (3.º) |

Puesto en la tabla acumulada oficial: 2022 5.º, 2023 2.º (campeón en la final), 2024 1.º, 2025 1.º, 2026 2.º (61 pts; Alianza Lima 72). Por torneo en 2026: 4.º en el Apertura (29 pts) y 4.º en el Clausura (32 pts). Fuentes: `10_resultados.py`, `20_subyacente.py` y `out_tabla1.csv`.

Nota sobre 2020-2021: formatos distintos (2020: fase 1 de 19 partidos + fase 2 de 9; 2021: fase 1 de 9 + fase 2 de 17). Los rangos se calculan contra los equipos de esas mismas fases.

## B. Resultados

**Diferencias 2026 menos referencia** (bootstrap de 10.000 remuestreos, IC95):

| Referencia | Pts/PJ | GF/PJ | GC/PJ | % portería a cero |
|---|---|---|---|---|
| 2023-25 juntos | −0,39 (−0,86 a +0,08) ruido | −0,02 (−0,50 a +0,47) ruido | **+0,66 (+0,28 a +1,04)** | **−27 pp (−43 a −8)** |
| 2023 | −0,23 ruido | +0,18 ruido | **+0,65 (+0,22 a +1,11)** | **−29 pp** |
| 2024 | −0,47 (−1,03 a +0,09) ruido | −0,09 ruido | **+0,76 (+0,35 a +1,18)** | **−32 pp** |
| 2025 | −0,46 (−1,01 a +0,11) ruido | −0,15 ruido | **+0,55 (+0,11 a +1,01)** | −19 pp (ruido) |
| 2022 | +0,10 ruido | +0,38 ruido | +0,46 (−0,00 a +0,93) límite | ruido |
| 2020 / 2021 | −0,13 / −0,01 ruido | ≈0 | +0,01 / +0,11 ruido | ruido |

Pruebas de permutación contra 2023-25: GC p=0,0004; puntos p=0,063; GF p=0,52.

- **Local / visita.** Como local, U concedió 0,94 goles por partido (0,28-0,59 en 2023-25) y sumó 2,06 pts (2,47-3,00). De visita concedió 1,59 goles (0,71-0,94) y dejó la portería a cero solo en el 18 % de los partidos. De visita los puntos no cayeron frente a 2023-2024 (1,53 frente a 1,33/1,53); sí frente a 2025 (2,06).
- **Por torneo.** El Apertura 2026 tuvo 1,71 pts y 0,88 GC; el Clausura, 1,88 pts y **1,65 GC**. El hundimiento de los goles en contra se concentra en el Clausura (+0,76 frente al Apertura; IC95 +0,12 a +1,47). En cambio, el xGA ya era alto en el Apertura (0,96 frente a 0,69 en 2023-25) y subió a 1,28 en el Clausura.
- **Rivales fuertes y débiles** (los 6 mejores y los 6 peores rivales por pts/PJ de esa temporada). Contra los 6 mejores, 2026 dejó 1,58 pts y 1,67 GC (2023-25: 1,75-2,00 pts y 0,58-0,67 GC). Contra los 6 peores, 2,08 pts y 0,92 GC (2023-25: 2,08-2,73 pts y 0,17-0,83 GC). Empeora en todos los niveles, más contra los fuertes.
- **Tendencia y rachas en 2026.** La media móvil de 6 partidos estuvo siempre entre 1,17 y 2,33 pts; nunca hubo un tramo de dominio. La racha invicta más larga fue de 6 partidos (13, 13 y 22 en 2023-25). Hubo 13 partidos con 2 o más goles en contra (3-5 en 2023-25). El cierre fue de 1,25 pts y 2,25 GC en los últimos 4 partidos (2-2 Boys, 2-2 Moquegua, 1-4 Huancayo).
- **Calendario.** El torneo es a doble vuelta y todos juegan contra todos. Los rivales de U promediaron 1,35 pts/PJ en 2026 frente a 1,32-1,33 en 2023-25: diferencia despreciable.

## C. Rendimiento subyacente (2022-2026; xG = modelo propio, contrastado con el xG del proveedor)

| Por partido (puesto) | 2022 | 2023 | 2024 | 2025 | 2026 | 2026 − 2023-25 (IC95) |
|---|---|---|---|---|---|---|
| xG a favor (propio) | 1,36 (8.º) | 1,49 (3.º) | 1,47 (4.º) | 1,90 (1.º) | 1,62 (4.º) | 0,00 (−0,31 a +0,32) |
| xG a favor (proveedor) | s/d | 1,72 | 1,61 | 1,87 | 1,79 | +0,06 ruido |
| xGA (propio) | 0,92 (3.º) | 0,72 (1.º) | 0,71 (2.º) | 0,66 (1.º) | **1,12 (2.º)** | **+0,42 (+0,16 a +0,69)** |
| xGA (proveedor) | s/d | 0,74 | 0,77 | 0,67 | **1,23** | **+0,49 (+0,23 a +0,77)** |
| Tiros recibidos | 11,5 (4.º) | 9,3 (1.º) | 9,6 (2.º) | 8,7 (1.º) | **12,2 (5.º)** | **+3,0 (+0,9 a +5,3)** |
| Tiros al arco recibidos | 4,1 | 3,1 | 2,9 | 3,0 | **4,2** | **+1,2 (+0,2 a +2,1)** |
| Tiros recibidos dentro del área | 5,8 | 4,7 | 4,2 | 3,8 | **6,2** | **+1,9 (+0,5 a +3,5)** |
| Ocasiones claras en contra | 0,74 | 0,94 | 0,76 | 1,20 | **1,91** | **+0,94 (+0,39 a +1,52)** |
| Toques rivales en el área propia | s/d | s/d | 7,2 | 9,8 | 14,1 | — |
| Tiros a favor | 13,0 | 15,3 | 15,7 | 16,3 | 15,0 | −0,8 ruido |
| Posesión % | 53,2 | 54,1 | 52,9 | 52,3 | 52,8 | ruido |
| Precisión de pase | 77,7 % | 77,5 % | 77,0 % | 79,5 % | 81,1 % | +3 pp |
| Entradas / intercepciones / faltas | — | — | — | — | 13,6 / 8,9 / 11,2 | todas ruido |
| Amarillas / rojas | 2,61 / 0,19 | 2,64 / 0,36 | 1,85 / 0,12 | 2,06 / 0,23 | 1,71 / 0,12 | más limpio |

Cobertura de xG de U: 35/36 partidos en 2022 y 100 % después. El xG del proveedor falta en 2022 y en 4 partidos de 2025.

- **Cómo concede los goles** (totales de la temporada; tiros / goles): de penal, 10 / 8 en 2026 frente a 2/1, 2/2 y 3/3 en 2023-25. En jugada asistida, 212 / 15 frente a 151-182 / 6-11. En contraataque, 34 / 6 (2025: 28 / 6; 2023-24: 8-11 / 2). En pelota parada (set-piece), 35 / 4 (15-28 / 0-4). Con 10 penales, U fue el 5.º equipo que más concedió en 2026; en 2023-25 estuvo entre los dos que menos. El ritmo de penales de la liga apenas cambió (0,42 por partido frente a 0,35-0,44). Los penales explican 0,17 de los 0,42 de xGA extra (**41 %**). Sin penales, el xGA queda en 0,89 frente a 0,59-0,67: el resto del deterioro es real.
- **Por tramo de minutos** (goles en contra por partido): en el 0-15', 0,24 (0,00-0,11 en 2023-25); en el 76-90+', 0,32 (0,06-0,22). Concede pronto y al final.
- **Estado del marcador:** U fue perdiendo el 22 % de los minutos (8-12 % en 2023-25) y concedió 1,42 goles cada 90' **cuando ganaba** (0,29-0,82). Aun así, solo dejó escapar 8 puntos desde posiciones ganadoras (2, 6 y 6 antes): perdió pocas ventajas, pero sufrió más para cerrarlas.
- **¿Suerte?** El xPts fue de 1,68 frente a 1,94 en 2023-25 (−0,26; IC95 −0,53 a +0,01). En el tricampeonato U sumó +0,24 pts por partido por encima de lo esperado (+0,42 en 2024); en 2026, +0,12. **Cerca de un tercio de la caída de puntos (−0,13 de −0,39) es que el tricampeonato rindió por encima de su xG y 2026 menos.** Los otros dos tercios coinciden con un peor rendimiento subyacente.
- **Descomposición de la brecha de goles en contra (+0,66):** un 65 % es más xGA (75 % con el xG del proveedor). Un 35 % es que los rivales convirtieron por encima de su xG y la portería paró menos: GC − xGA = +0,15 en 2026 frente a −0,09 en 2023-25.

## D. Contexto

- **Nivel de goles de la liga:** 1,42 goles por equipo y partido en 2026, frente a 1,27-1,36 en 2022-25. Explica a lo sumo +0,1 GC; por eso también miramos puestos y z.
- **Elo del proyecto:** U terminó 2026 en 1713-1723, 2.º de la liga (1.º en 2024-25). La media del Elo de los rivales sube (1496 frente a 1466-1475), pero en un torneo a doble vuelta eso refleja deriva del conjunto, no un calendario más duro. Contra lo esperado por Elo, U rindió por encima en 2022-24 y en línea en 2025. En 2026 quedó **por debajo** (0,647 frente a 0,786 de resultado esperado en escala 1/½/0): rindió menos de lo que su Elo heredado anticipaba.
- **Altitud:** en sedes a 2.000 m o más, 2026 dejó 10 partidos, 1,10 pts y **2,10 GC** (2025: 11 PJ, 1,91 pts y 1,09 GC; 2023-24: 0,71-0,78 GC). En el llano, 2,14 pts y 0,86 GC. La API (/history) da lo mismo: altura 10 PJ, 11 pts, 13-21; llano 24 PJ, 50 pts, 47-22. La altura amplifica el problema defensivo, pero no lo causa: en el llano también concede más que antes (0,86 frente a 0,43-0,62 de visita en el llano).
- **Importancia (bandas del proyecto):** U jugó 6 partidos con el título del torneo ya «fuera de alcance» (0 en 2023-25) y sacó 1,33 pts en ellos. En partidos «críticos» sacó 1,80 pts (2,11-2,67 antes).
- **Descansos:** mediana de 6 días entre partidos de liga, igual que siempre; solo 5 descansos de 4 días o menos (9-11 en 2024-25). No hay datos en disco de Copa Libertadores 2025-2026 (solo 2022 y 2024), así que no se puede medir la carga real. La prensa indica que U jugó Libertadores 2026: Rabanal dirigió 12 partidos oficiales frente a 10 de liga.

## E. Plantilla y personas

| | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|
| Jugadores usados | 34 | 26 | 27 | 26 | 31 |
| Con ≥50 % de los minutos | 8 | 10 | 11 | 12 | 9 |
| Titulares repetidos de un partido al siguiente (de 11) | 8,3 | 8,0 | 9,3 | 8,1 | 8,8 |
| Continuidad de la defensa titular | 75 % | 70 % | 92 % | 78 % | 81 % |
| Edad media ponderada por minutos | 28,5 | 29,2 | 30,6 | 31,1 | 30,6 |
| % de minutos de jugadores que ya estaban el año anterior | 48 % | 75 % | 77 % | — | 69 % (2025→2026) |
| Nota media ponderada | 6,94 | 6,94 | 7,05 | 7,10 | 6,88 |

- **No hubo revolución de plantilla.** El 69 % de los minutos de 2026 fue para jugadores de 2025 (75-77 % en las transiciones anteriores), y la rotación y la continuidad defensiva fueron normales. Lo que cambió fue **la portería y el rendimiento de los mismos defensas**.
- **Portería:** Sebastián Britos se fue (0 minutos en 2026; 2.880 en 2025). Diego Romero jugó 2.160 minutos y paró el 73 % de los tiros al arco en partidos completos; Miguel Vargas jugó 900 minutos con un 60 %. El equipo paró el 70 % (9.º; media de la liga, 69 %), frente al 77-83 % (1.º-2.º) del periodo 2022-25. Pasó de una portería de élite a una de nivel medio.
- **Defensas que repiten** (duelos ganados / aéreos ganados, 2025 → 2026): Williams Riveros, 69 % / 67 % → 61 % / 57 %; Matías Di Benedetto, 70 % / 80 % → 61 % / 63 %, con 1.575 minutos frente a 2.638. Ambos tenían 33,6 años. Aldo Corzo **sigue en el club** (289 minutos en liga y expulsado en la ida del play-off), pero dejó de ser titular (1.846 minutos en 2025). Ruben Ureña y Martín Pérez Guedes perdieron peso (0 y 874 minutos). Caín Fara (2.798 minutos) es el defensa nuevo, y Andy Polo pasó a figurar como defensa.
- **Repetidores frente a nuevos:** en 2026 los que ya estaban tuvieron nota 6,91 (los mismos jugadores sacaron 7,13 en 2025) y los nuevos, 6,82. La caída es generalizada entre los que repiten: Valera 7,50 → 7,00, Riveros 7,23 → 6,77, Di Benedetto 7,13 → 6,74, Polo 7,17 → 6,85. Jairo Concha (7,48) y Cristian Inga (7,02) se sostienen.
- **Con y sin jugador en 2026** (muestras de 9-22 partidos; solo indicativo): con Di Benedetto titular, 1,94 pts y 1,06 GC; sin él, 1,62 y 1,50. Con Romero en el arco, 2,04 y 1,21; sin él (Vargas), 1,20 y 1,40. Con Riveros o Santamaría titulares, el equipo concedió **más** (1,43 y 1,56 frente a 0,91 y 0,94). No se extraen conclusiones causales.
- **Entrenadores** (fichas curadas cruzadas con el release por fecha, condición y marcador; variantes normalizadas: Fossati/Fosatti/Fossatti, Compagnucci/Campagnucci, Comizzo, Gregorio Elso Pérez/Pérez):

| Año | Entrenador | PJ | Pts/PJ | GF | GC | xG | xGA |
|---|---|---|---|---|---|---|---|
| 2023 | Jorge Fossati | 30 | 2,13 | 1,63 | 0,53 | 1,46 | 0,72 |
| 2024 | Fabián Bustos | 33 | 2,24 | 1,88 | 0,52 | 1,47 | 0,72 |
| 2025 | Fabián Bustos | 7 | 2,43 | 2,57 | 0,86 | 1,54 | 0,93 |
| 2025 | Jorge Fossati | 20 (+7 sin ficha) | 2,15 | 1,55 | 0,60 | 2,07 | 0,58 |
| 2026 | Javier Rabanal | 10 | 1,80 | 1,30 | 0,90 | 1,47 | 1,08 |
| 2026 | Jorge Araujo (interino) | 5 | 1,40 | 1,80 | 1,00 | 1,65 | 0,79 |
| 2026 | Héctor Cúper | 11 (+1 sin ficha, probablemente suyo) | 1,91 | 1,64 | 1,55 | 1,24 | 1,34 |
| 2026 | Fabián Bustos | 7 | 1,71 | 2,43 | 1,71 | 2,18 | 1,19 |

  Partidos sin cruzar: 2023 uno, 2025 siete (faltan fichas) y 2026 uno (U 3-0 Los Chankas, 23-08). En 2026 **ningún entrenador bajó el xGA de 1,0** salvo el interino, con 5 partidos. Con Bustos, xGA 0,72 en 2024 y 1,19 en 2026; Fossati sostuvo 0,72 en 2023 y 0,58 en 2025. Como el deterioro atraviesa a cuatro entrenadores, apunta más a la plantilla (portería y centrales de 33-34 años) que a un esquema concreto. Los 7 partidos de Bustos en 2026 son muy pocos para juzgarlo.
- **Esquema** (alineaciones cruzadas por lado del partido, no por `team_id`): 2022, sobre todo 4 atrás (4-2-3-1 en 19 partidos); 2023-2026, casi siempre 3 o 5 atrás. En 2026 hubo 3 partidos con 4 atrás. **La hipótesis de que siempre jugó con 3 o 5 atrás es falsa para 2022.** Lo que sí se sostiene: entre 2023-25 y 2026 el sistema no cambió, así que no explica la caída.

## F. La web y la API: qué dicen y si cuadran

| Fuente | Qué aporta a la pregunta | ¿Cuadra con los parquets? | Problemas visibles |
|---|---|---|---|
| `/v1/teams/2305/seasons/{s}/style?tournament=Acumulada` | Pts, GF, GC, xG, xGA y tiros recibidos por temporada; bloques de 5 partidos | Sí, 2022-2026 al céntimo (p. ej. 2026: 1,79 / 1,76 / 1,26 / 1,62 / 1,12 / 12,21) | **Sin `tournament` devuelve solo el Clausura.** La página del equipo ofrece solo Apertura y Clausura, nunca la temporada entera. En el Clausura 2026, el bloque «Fechas 11–14» tiene 5 partidos (hay una fecha jugada fuera de orden) |
| `/v1/seasons/{s}/standings?tournament=Acumulada` y página `/liga/{s}/Acumulada` | Puesto y totales | Sí (2026: 2.º, 61 pts, 60-43) | La URL en minúsculas (`/liga/2026/acumulada`) da 404. En el bloque «Probabilidad de campeonar» de la misma página, los puntos ignoran sanciones y bonificaciones (2026: UTC 27 frente a 17 en la tabla; Sport Boys 47 frente a 43; 2022: Alianza 75 frente a 77; 2023: Mannucci 44 frente a 47) |
| `/v1/teams/2305/seasons/{s}/matches` y página `/equipos/2305-universitario` | Partido a partido, xG, formación, importancia | xG y marcadores idénticos | **Formaciones casi ausentes en 2022-2025:** la web muestra 7/36, 8/36, 8/34 y 3/35, y en cada temporada 2022-24 una es la del rival. En 2026, 34/34 correctas. Causa: `gronestats/api/queries.py:493` filtra `lineups` por `team_id`, y en 2022-2025 ese `team_id` no corresponde al de `matches` (solo el 13-42 % de filas coincide; hay 60 partidos con el mismo `team_id` en ambos lados y 73 filas con 2305 en partidos donde U no juega). No se corrigió |
| `/v1/seasons/{s}/compare/clubs` (U contra Alianza, `side=favor` y `side=contra`) y página `/comparador/clubes` | Métricas a favor y en contra con puesto en la liga | Sí: xGA 1,12 (2.º), tiros recibidos 12,21 (5.º), ocasiones claras en contra 1,91 (3.º) | Solo compara dos clubes **dentro de una temporada**: no se puede poner a U 2026 junto a U 2024. Esta pregunta se responde a pie |
| `/v1/teams/2305/history` | Altura y llano, nivel del rival e importancia por año | Altura 2026: 10 PJ, 11 pts, 13-21, igual que el cálculo propio | El «nivel del rival» usa la etiqueta fija de 2026 de cada club (`teams.level`) también para 2022-2025: en 2022, 18 partidos figuran «contra Descenso». Esa tabla histórica no es comparable entre años |
| `/v1/seasons/{s}/title-odds` y `/title-race` | Probabilidad de título | 2026: máximo 0,48 (Apertura, fecha 5) y 0,50 (Clausura, fecha 9); final 0 | En 2023, «Acumulada» termina en 0 aunque U fue campeón por la final (mide el primer puesto de la tabla, no el título) |
| `/v1/seasons/2026/simulator` | Tras 13 fechas del Clausura, U tenía 27 pts, p(título) 0,43 y 35,4 pts esperados | Final real: 32 pts, 4.º | Coherente: el desplome del final del Clausura está documentado |
| `/v1/seasons/2026/final-stage` y página del simulador | Llave U–Huancayo (0-0 en la ida); p(final) 79,6 % | — | La ficha del partido dice «árbitro: sin dato» |
| `/v1/seasons/{s}/players?team_id=2305` | Minutos e indicadores por jugador | Minutos iguales a `player_stints`, salvo 2 casos (J. Villamarín 2022: 566 frente a 303; G. Costa 2024: 844 frente a 455; probablemente minutos con otro club en la misma temporada) | La página `/jugadores/lista` es una lista personal vacía; no sirve para esto |
| `/v1/seasons/{s}/altitude`, página `/altura` | Rendimiento en altura | Coherente con /history | — |
| `/v1/status`, página `/estado` | Cobertura | 2026 completo; 2022 sin tiros en 44 partidos de la liga (1 de U) | — |

Los tres pilares cuadran: parquets del release = API/web (todas las cifras de equipo, idénticas). Las fichas curadas reproducen exactamente 2022-2024 (61/73/77 pts; 50-29, 57-22, 63-17) y explican las diferencias de 2025 (28 de 35 partidos con ficha) y 2026 (33 de 34; falta el 3-0 a Los Chankas). La prensa confirma los cambios de entrenador y de arquero (sección G).

## G. Contraste externo (prensa, fiabilidad media-alta, consultado el 05-12-2026)

- Jorge Fossati dejó el club en diciembre de 2025, tras el tricampeonato ([RPP](https://rpp.pe/futbol/descentralizado/jorge-fossati-no-continuara-como-entrenador-de-universitario-de-deportes-noticia-1667533), [ESPN](https://espndeportes.espn.com/futbol/peru/nota/_/id/16074295/jorge-fossati-no-es-mas-entrenador-de-universitario-de-deportes)).
- Javier Rabanal fue destituido el 21-04-2026 tras 12 partidos oficiales (5 victorias, 4 empates y 3 derrotas, contando la Libertadores); Jorge Araujo quedó como interino ([RPP](https://rpp.pe/futbol/descentralizado/universitario-anuncio-la-salida-el-tecnico-javier-rabanal-liga-1-noticia-1685163), [El Peruano](https://www.elperuano.pe/noticia/294096-javier-rabanal-ya-no-es-dt-de-la-u)).
- Héctor Cúper salió el 29-09-2026, tras la goleada 0-4 ante Deportivo Garcilaso (fecha 10 del Clausura); fue el cuarto entrenador del año ([Futbolperuano](https://www.futbolperuano.com/liga-1/noticias/universitario-hector-cuper-no-continua-al-mando-del-plantel-604883)). Fabián Bustos volvió en octubre, con una sanción pendiente que le impedía dirigir desde el banco los primeros partidos ([El Peruano](https://elperuano.pe/noticia/305846--tecnico-argentino-fabian-bustos-fue-confirmado-en-tienda-crema-tras-la-salida-de-hector-cuper), [Caretas](https://caretas.pe/deportes/fabian-bustos-vuelve-a-universitario-pero-no-podra-dirigir-sus-primeros-partidos-por-que/)). Las fichas lo anotan como entrenador en esos partidos.
- Sebastián Britos salió el 28-11-2025 por decisión del club, y Diego Romero volvió desde Banfield ([Futbolperuano](https://www.futbolperuano.com/liga-1/noticias/universitario-confirma-la-salida-de-sebastian-britos-y-se-prepara-para-rearmar-su-plantel-rumbo-a-2026-553293), [Futbolperuano](https://www.futbolperuano.com/liga-1/noticias/universitario-de-deportes-hizo-oficial-el-retorno-del-portero-diego-romero-556885)).

No busqué lesiones partido a partido. La caída de minutos de Di Benedetto (−1.063) y de Corzo puede tener causas que no aparecen en los datos.

## H. Veredicto

**¿Peor que en el tricampeonato? EN PARTE, y en defensa SÍ, con certeza alta.**

1. **Defensa: peor de forma real y grande** (certeza alta). Los goles en contra se duplicaron (0,61 → 1,26), el xGA subió +0,42 a +0,49 según el modelo, los tiros y ocasiones claras concedidos aumentaron, y la portería a cero bajó a la mitad. Un salto de xGA así ocurre en ~2 % de los cambios interanuales de esta liga. Peso aproximado de las causas: ~65-75 % se debe a conceder más y mejores ocasiones (con 41 % de ese aumento por penales), y ~25-35 % a definición rival y portería (paradas de nivel medio tras años de élite). Lo primero es estructura; lo segundo es en parte azar y en parte la salida de Britos.
2. **Ataque: no empeoró** (certeza media-alta). GF 1,76 frente a 1,78, y xG igual, tanto con el modelo propio como con el del proveedor.
3. **Resultados: peores, pero la caída de puntos sola no es concluyente** (−0,39 por partido; IC95 −0,86 a +0,08). Un tercio de esa caída es que el tricampeonato rindió por encima de su xG.
4. **En perspectiva 2020-2026,** 2026 está al nivel de 2020-2022. El tricampeonato fue un pico estadísticamente alto (z de la diferencia de gol entre +1,6 y +2,0); 2026 (+1,1) vuelve a la media histórica de la Universitario reciente. Sigue siendo un equipo de podio: 2.º en la acumulada, en xGA y en Elo.

**Verificado con dos o más fuentes:** puntos, GF, GC, DG y puesto (parquets = API = web = fichas en 2022-24); xG y xGA (modelo propio = API, y el xG del proveedor apunta igual); tiros y ocasiones en contra (parquets = compare/clubs); altura (parquets = /history); cambios de entrenador y de arquero (fichas + prensa); fallo de formaciones (parquets + API + HTML de la página).
**Con una sola fuente o por inferencia:** penales en contra (solo `shot_events`); % de paradas por arquero y duelos individuales (solo el release, datos del proveedor); el reparto entre azar y estructura (depende de que el xG propio esté bien calibrado: AUC 0,79, xG total 763 frente a 748 goles en 2026); la explicación por envejecimiento o salida de jugadores (inferencia, sin datos de lesiones); 2020-2021 (solo fichas, sin xG).

**Dónde se rompe esta conclusión:**
- Si el xG propio infravalora a los rivales de 2026 de forma sistemática. El xG del proveedor da una brecha aún mayor, así que es poco probable.
- Si se cuenta la fase final: en 2026 la llave sigue abierta (0-0 de visita). Un título cambiaría la lectura de «resultados», no la de «defensa».
- Si se juzga solo por puntos: con 34 partidos, −0,39 por partido está en el borde del ruido.
- La carga de la Libertadores 2026 no se pudo medir (no hay datos en disco).
- Los cortes «top 6 / bottom 6» y «con/sin jugador» usan muestras de 9 a 22 partidos.

## Scripts (todos en esta carpeta; ejecutar con `py -3.11` en este orden)

`common.py` (carga, filtro de partidos jugados, bootstrap) → `10_resultados.py` (B; genera `u_matches_release.parquet`) → `20_subyacente.py` (C; genera `u_underlying.parquet`) → `30_contexto.py` (D) → `40_plantilla.py` (E) → `07_lineups_trap.py` (comprobación del fallo de `lineups`) → `50_fetch_api.py` + `51_compare_web.py` (F, API) → `52_fetch_pages.py` + `53_pages_check.py` (F, páginas) → `60_azar_vs_estructura.py` (H). Cada script deja su salida en `out_*.md`; las respuestas de la API están en `web_raw/` y el texto de las páginas en `web_pages/`. Los scripts `00_` a `06_` son exploratorios.
