# Plan de verificación de huecos y dudas: Liga 2 y Liga 3

Fecha: 2026-12-04. Inventario de solo lectura. No se modificó ningún dato, no se reprocesó nada y no se consultaron dechalaca.com ni sofascore.com.

**Estado al 2026-12-05 de los huecos revisados** (fuentes y URL en las filas de los CSV de `datos-de-apoyo/`; falta reconstruir el bundle para verlo en la web):

| id | Estado |
|---|---|
| H-004 | **Abierto, confianza media (revisado 2026-12-06).** El −3 a Pirata lo dan las dos Wikipedias. La española aporta datos propios y coherentes con el reglamento: se exigían 1620 minutos (2160 prorrateados a 12 PJ), Pirata acumuló 1541 y le faltaron 79, una fracción de 90, es decir, −3. Aun así, ni la prensa ni una resolución nombran el descuento (11 búsquedas, listadas en la fila del CSV), y la tabla de Depor del 23-07-2024 le da 16. Además, la composición de los grupos de la fase 2 cuadra con Pirata 6.º. |
| H-005 | **Cerrado.** Binacional–Municipal (14-07-2024) se suspendió porque se les suspendió la licencia a los dos clubes, y no se reprogramó (comunicado de la LFP, Res. 090-CL-FPF-2024). Nadie suma. Nueva regla `pareja` en `competiciones_huecos.csv` para que no se cuente como W.O. a favor de Binacional, que así queda con los 10 puntos de Wikipedia. El −12 sigue dependiendo solo de Wikipedia, aunque la LFP confirma una pérdida de puntos por la bolsa de minutos. |
| H-009 | **Ayacucho–Binacional documentado:** 1-0 el 16-06-2024 en Uchuypampa, gol de Loayza. El marcador está bien. La fecha no se puede cargar sin una acción nueva en el código; la hoja sigue faltando (re-descarga, DC). |
| H-016 | **Bentín–Ayacucho: confianza alta.** Hay 4 notas de prensa independientes (Comisión Disciplinaria, art. 36, 0-3, 1 UIT). El número de la resolución no consta. |
| H-112 | **Cerrado (2026-12-06): fue W.O., no se jugó.** La LINFA suspendió de forma provisional a Sporting Company el 19-06 (sqala.tv) y luego lo excluyó con la Res. 002-LINFA-CD-2026 (Correo Arequipa y futbolperuano, 29-06). Lo reincorporó con la Res. 008-2026-CA-LINFA y −3 puntos (El Pueblo, 18-07). Según El Pueblo del 29-07, el club volvió tras «más de siete semanas» sin competencia oficial, y es.wikipedia marca el partido como «w.o.». Sigue cargado como `agregar` 3-0 sin ficha, porque no hay acción para un W.O. suelto: la tabla no cambia, pero la bandera `walkover` queda en False. Queda pendiente el −3 de la reincorporación: no figura en la tabla de Wikipedia en inglés (Sporting 32), ni en la nuestra. |
| H-115 | **Cerrado, confianza alta:** Res. N.° 035-LINFA-CD-2026, alineación indebida de Bazul, 0-3. |

**Fuentes leídas**
- Bundle `gronestats/data/competiciones/web/current/*.parquet`: 1399 partidos, 137 huecos declarados, 65 grupos y 220 filas de tabla.
- CSV de `docs/recursos-dashboard/datos-de-apoyo/`.
- Datos curados de DeChalaca: Liga 2 2020-2026 y Liga 3 2025-2026, con sus `raw/`.
- Las tablas de Wikipedia ya transcritas en `scratchpad\wiki\tablas.txt`: 202 filas y 31 grupos.

**Convenciones**
- **[V]** significa verificado con nuestros datos.
- **[S]** significa supuesto o hipótesis que hay que confirmar en internet.
- «Residual» = puntos de Wikipedia − nuestros puntos − 3 × (partidos que el club gana por adjudicación según los huecos declarados). Si el residual es 0, la diferencia la explica la regla «los partidos con rival retirado o descalificado cuentan como 3-0». Si no es 0, queda una diferencia sin explicar.
- `tablas.txt` es una transcripción a mano de Wikipedia hecha en una sesión anterior. Que sea exacta es **[S]**; el paso 0 del orden de ejecución la vuelve a comprobar.

---

## 1. Resumen con totales

| # | Categoría | Liga 2 | Liga 3 | Total | Estado |
|---|---|---|---|---|---|
| 1 | Huecos declarados (`known_gaps`) | 74 | 63 | **137** | [V] |
| 1a | · partido_faltante: descalificación / retiro / por jugar / no disponible en origen | 41 / 20 / 2 / 6 | 27 / 11 / 0 / 6 | 68 / 31 / 2 / 12 = **113** | [V] |
| 1b | · hoja_faltante (partido sin alineaciones) | 2 | 1 | **3** | [V] |
| 1c | · error_calidad excusado (hoja inconsistente) | 3 | 18 | **21** | [V] |
| 2 | Grupos o series con `n_matches < n_expected` | 10 grupos, 69 partidos | 5 grupos, 44 partidos | **15 grupos, 113 partidos** | [V] Los 113 coinciden uno a uno con los partido_faltante: no hay faltantes sin declarar |
| 3 | Grupos comparados con Wikipedia | 16 | 15 | **31 (202 filas)** | [V] 16 iguales y 15 distintos |
| 3a | · distintos, pero explicados solo por la regla del 3-0 | L2 2026 G1 | L3 2026 G1 y G4 | **3** | [V] el cálculo; [S] que la regla sea la oficial |
| 3b | · con residual sin explicar (filas de club) | 7 grupos, 15 filas | 5 grupos, 10 filas | **12 grupos, 25 filas** | [V] el residual; [S] la causa |
| 4 | Fechas nulas / día de la semana incoherente / año imposible | 2 / 5 (+12 en 2020-2022) / 0 | 1 / 0 / 0 | 3 / 5 (+12) / 0 | [V] |
| 4b | Marcador del título ≠ marcador del artículo | 6 (2020-2024) | 9 | **15** | [V]; 2 explicarían diferencias con Wikipedia (H-002 y H-104) [S] |
| 4c | Marcador ≠ goles listados en la hoja | 1 | 3 | **4** | [V] |
| 4d | Equipo-partido con menos de 11 titulares | 2021: 4 · 2022: 6 · 2023: 1 · 2024: 3 · 2026: 2 | 2025: 4 · 2026: 18 | **38** | [V] |
| 4e | Goles con goleador fuera de la alineación | 2021: 2 | 2026: 9 goles en 5 partidos | **11** | [V] |
| 4f | Jugador repetido en la misma alineación | 2024: 1 | 2026: 2 | **3** | [V] |
| 4g | Dorsal repetido (equipo-partido) | 2020: 10 · 2021: 10 · 2022: 24 · 2023: 9 · 2024: 15 · 2025: 27 · 2026: 10 | 2025: 16 · 2026: 44 | **165** | [V] |
| 4h | Alias de jugador pendientes | 0 | 6 | **6** | [V] |
| 5 | Evidencia débil («lectura resumida», «sin verificar», «una sola fuente») | estructura 40 filas; huecos 6; ajustes 1 | estructura 87 filas; huecos 9; `known_gaps` de 2 clubes (23 partidos) con «una sola fuente» | estructura **127/282**, huecos **15/44**, ajustes **1/28** | [V] |
| 6 | Cobertura: temporadas fuera del bundle | 2020-2022: 340 partidos curados | n/a | 340 | [V] |
| 6b | Cobertura: partidos por descargar | final y repechaje 2026 (2 vueltas) | 2026: semifinales y final (≈6 [S]) | ≈8 | [V] que faltan; [S] cuántos son |
| 6c | Clubes sin `team_id` de SofaScore | UCV Moquegua | Alto Rendimiento, Construcción Civil, FCR San Antonio | **4** | [V] |
| 6d | Árbitro / estadio / técnico ausentes | 2024: 2 / 2 / 0 | 2026: 14 (4,2 %) / 1 / 7 de 668; 2025: 0 / 0 / 2 de 698 | n/a | [V] |

`crest_id` está vacío en 61 de 66 clubes, pero **no es un hueco**: según `competiciones_escudos.csv`, `crest_id` solo se usa en las 9 filiales «B», para mostrar el escudo del club principal. El resto toma el escudo de su `team_id` [V].

---

## 2. Diferencias con Wikipedia (detalle del punto 3)

Método: cada grupo de `tablas.txt` se emparejó con nuestro grupo (fase/grupo) y se compararon PJ, puntos y posición. Así se modeló a partir de `contraste.py`, con una corrección: `contraste.py` empareja «Alto Rendimiento» con `corazon-de-leon` y «Real San Antonio» con `sporting-company`. En 2025 son `alto-rendimiento` y `fcr-san-antonio`, y sus cifras coinciden exactamente [V].

**Grupos idénticos (16) [V]:**
- Liga 2 2025: los 5 grupos.
- Liga 2 2026: fase final A, B y C.
- Liga 3 2025: segunda fase A a D y grupo 4, este con los nombres corregidos.
- Liga 3 2026: fase final A, C y D.

**Grupos explicados por la regla del 3-0 (3) [V]:**
- **L2 2026 G1:** 9 filas. Cada rival de FC San Marcos suma +3 por partido adjudicado; San Marcos tiene 16 PJ y 0 puntos.
- **L3 2026 G1:** Juventud Cautivo +1 PJ y +3; Carlos Stein +1 PJ y 0.
- **L3 2026 G4:** Melgar II +12, Nacional +12, Valle Sagrado +9, ANBA +9, Cienciano II +9, Patriotas +9 y Sporting Company +6. Wikipedia cuenta 14 PJ para Corazón de León y para Defensor Arguedas: no se enfrentan entre ellos.

**Residuales sin explicar (25 filas en 12 grupos).** Las columnas son: nuestro / Wikipedia / residual.

| Liga-año | Grupo | Club: nuestro → Wikipedia (residual) | Partido candidato [S] |
|---|---|---|---|
| L2 2023 | Fase regular | Alfonso Ugarte 27 → 26 (−1). Wikipedia lo pone 14.º; nosotros, 10.º | Sanción de −1 o regla «el retirado va último» |
| L2 2024 | Zona Norte | Pirata FC 16 → 13 (−3), con los mismos 12 PJ | Sanción de −3 o un partido ganado en mesa por el rival |
| L2 2024 | Zona Sur | Deportivo Binacional 10 → 10 (−3 si el partido ante Municipal se le adjudicó) | Binacional–Municipal no adjudicado, o descuento distinto de −12 |
| L2 2024 | Grupo A | Alianza Universidad 16 → 24 (+2), Santos 12 → 16 (+1), ADA Jaén 7 → 11 (−2), Deportivo Municipal 3 (1 PJ) → −1 (10 PJ) | El único partido jugado por Municipal, Santos 1-2 Municipal (2024-08-26), y su descuento; la suma no es 0, así que hay sanciones de por medio |
| L2 2024 | Grupo B | Comerciantes FC 11 → 13 (+2), FC San Marcos 15 → 13 (−2) | FC San Marcos 1-1 Comerciantes FC (2024-09-17); el artículo dice 0-2. Explica +2/−1; falta −1 de San Marcos |
| L2 2024 | Descenso | UCV Moquegua 11 → 9 (−2), Carlos Stein 0 → −2 (−2) | Dos descuentos de −2 que no están en `competiciones_ajustes_tabla.csv` |
| L2 2026 | Grupo 2 | Bentín Tacna Heroica 29 → 26 (−3), Ayacucho FC 19 → 22 (+3), Sport Huancayo II 25 → 24 (−1), Alianza Universidad 21 → 23 (+2). **El 1.º cambia: para nosotros es Bentín y para Wikipedia, Comerciantes** | Bentín 2-0 Ayacucho (08-02) o Ayacucho 0-1 Bentín (04-18) dado vuelta; Huancayo II–Alianza U 1-1 (04-19 o 07-31) ganado por Alianza U |
| L3 2025 | Grupo 1 | Cultural Volante 20 → 17 (−3), Carlos Stein 13 → 16 (+3); 4 posiciones cambian | Volante 2-1 Stein (2025-06-22) dado vuelta |
| L3 2025 | Grupo 2 | Unión Huaral 30 → 29 (−1), Juventud Santo Domingo 11 → 13 (+2); Huaral y Alianza Lima II se cruzan en el 3.º-4.º | JSD 1-1 Huaral (2025-07-27); **el artículo de la ficha dice 2-0** |
| L3 2025 | Grupo 3 | Deportivo Ucrania 23 → 31 (+2), Ecosem Pasco 12 → 17 (−1). **El 1.º cambia: para nosotros es Nuevo San Cristóbal y para Wikipedia, Ucrania** | Ecosem 2-2 Ucrania (2025-07-19) ganado por Ucrania |
| L3 2026 | Grupo 3 | UDA 21 → 24 (+3), AD Tahuishco 21 → 18 (−3); 4 posiciones cambian | Tahuishco 4-0 UDA (2026-07-05). El `source_id` de esa ficha es `en-vivo-ad-tahuishco-0-uda-0`, un título de partido en vivo |
| L3 2026 | Fase final B | Juventud Cautivo 9 → 11 (+2), Juan Aurich 7 → 6 (−1) | Aurich 0-0 Cautivo (2026-10-24) ganado por Cautivo |

**Consecuencia grave [V]: hay una contradicción interna.** Las bonificaciones de la fase final (`competiciones_ajustes_tabla.csv`) se asignaron con las posiciones regionales de **Wikipedia**:
- L2 2026: Comerciantes recibe +2 como «ganador del Grupo 2» y Bentín +1.
- L3 2025: Ucrania recibe +2 como 1.º y Construcción Civil +1 como 2.º.

Pero nuestras tablas regionales ponen 1.º a Bentín (L2 2026) y a Nuevo San Cristóbal y Sport Huancayo II (L3 2025). La web muestra dos verdades distintas.

**Lo que no se ha comparado nunca [V]:**
- Goles a favor y en contra: `tablas.txt` solo trae PJ y puntos.
- L2 2026 Descenso A y B.
- L3 2026 Grupo 2. Según `competiciones_estructura.csv` coincide de forma literal, pero no está en `tablas.txt`.
- Todas las llaves de play-off.
- Liga 2 2020-2022.

---

## 3. Tabla de Liga 2

Columna «Desc.»: si hace falta una descarga de DeChalaca (DC) o SofaScore (SS) que debe lanzar Alvaro.

| id | liga | temp. | fase/grupo | Qué falta o qué duda hay | Casos | Por qué importa | Cómo verificarlo (fuente y palabras clave) | Prio. | Esf. | Desc. |
|---|---|---|---|---|---|---|---|---|---|---|
| H-001 | L2 | 2024 | fase-grupos / Grupo A | «licencia revocada a Deportivo Municipal» con evidencia «Wikipedia 2026-12-01 (resumen, sin verificar)». Residuales: AU +2, Santos +1, ADA −2, Municipal −4 (Wikipedia: 10 PJ y −1) | 9 partidos (grupo) + 2 (zona sur) + 4 filas con residual | Cambia el orden 2.º-3.º (Santos y Llacuabamba) y los puntos de 5 clubes | es.wikipedia «Liga 2 2024 (Perú)», sección Grupo A y notas de la tabla; prensa: «Deportivo Municipal licencia revocada Liga 2 2024», «Municipal Santos 26 agosto 2024 resultado anulado», «Comisión de Licencias FPF Municipal 2024». Confirmar si el 1-2 ante Santos se mantuvo o se anuló y qué descuento tuvo Municipal (−4 [S]) | Alta | Medio | No |
| H-002 | L2 | 2024 | fase-grupos / Grupo B | FC San Marcos 1-1 Comerciantes FC (2024-09-17); el artículo de la ficha dice 0-2. Residuales: Comerciantes +2, San Marcos −2 | 1 partido + 1 punto sin explicar | 3.º y 4.º se invierten | Wikipedia es/en, Grupo B 2024 (cuadrícula de resultados); prensa: «San Marcos Comerciantes FC 17 setiembre 2024 Liga 2», «FC San Marcos resta puntos 2024». Si se confirma 0-2, añadirlo a `dechalaca_marcadores_corregidos.csv` | Alta | Bajo | No |
| H-003 | L2 | 2024 | fase-grupos / Descenso | Wikipedia da UCV Moquegua 9 (nosotros 11) y Carlos Stein −2 (nosotros 0), con los mismos 6 PJ | 2 clubes | Descuentos que faltan en `competiciones_ajustes_tabla.csv`; Stein en negativo | Notas de la tabla en Wikipedia 2024; prensa: «UCV Moquegua descuento puntos Liga 2 2024», «Carlos Stein resta de puntos 2024 SAFAP», resoluciones de la Comisión de Licencias o del TJD de la FPF | Alta | Bajo | No |
| H-004 | L2 | 2024 | fase-zonal / Zona Norte | Pirata FC: nosotros 16 y Wikipedia 13, con los mismos 12 PJ (−3 sin explicar) | 1 club | Pirata pasa del 4.º al 6.º | Notas de la tabla en Wikipedia; prensa: «Pirata FC pierde tres puntos 2024», «Pirata FC mesa Liga 2 2024». Revisar también ADA Jaén–Pirata (2024-06-22), donde la hoja repite a un jugador de Pirata (¿alineación indebida? [S]) | Alta | Bajo | No |
| H-005 | L2 | 2024 | fase-zonal / Zona Sur | El −12 a Binacional está en «lectura resumida». Con la regla del 3-0 a Binacional le faltarían 3 puntos (Binacional–Municipal) | 1 ajuste + 1 partido | Su posición 8.º/9.º | Texto literal de la nota sobre la bolsa de minutos en es.wikipedia 2024; prensa: «Binacional resta 12 puntos bolsa de minutos 2024»; ver si Binacional–Municipal se adjudicó | Media | Bajo | No |
| H-006 | L2 | 2024 | fase-zonal / Zona Norte | Juan Aurich y Unión Huaral aparecen con 0 PJ (7.º y 8.º) y Carlos Stein 9.º. Wikipedia los saca de la tabla. Además, los 30 partidos con ellos están declarados como «descalificación» y no como «no se programaron» | 2 filas y 30 huecos | Tabla con 9 clubes frente a 7 oficiales; Stein figura 9.º en vez de 7.º | Wikipedia 2024, Zona Norte («descendidos administrativamente»); prensa: «Juan Aurich Unión Huaral descenso administrativo 2024 Liga 2». Es sobre todo una decisión (D-1) | Media | Bajo | No |
| H-007 | L2 | 2024 | fase-zonal | Partidos jugados sin ficha: FC San Marcos 6-0 ADA y Universidad San Martín 2-2 UCV Moquegua («lectura parcial, sin verificar») | 2 | +3 a San Marcos y +1 a USM y a UCV Moquegua; los 4 clubes quedan con 11 o 15 PJ | Cuadrícula de resultados de Wikipedia; Soccerway o Flashscore («Liga 2 Peru 2024 results»); prensa con fecha y goleadores | Alta | Bajo | No (alta manual, D-3) |
| H-008 | L2 | 2024 | fase-zonal | Cruces que no consta que se jugaran: Carlos Stein–JP II College (sanción) y Santos–Binacional («no fue programado»). Wikipedia los cuenta como PJ con 3 puntos para JP II y para Santos | 2 | Explica JP II +3 y Santos +3 en las tablas de Wikipedia | Notas de la cuadrícula de Wikipedia; prensa: «Carlos Stein Comisión de Licencias 2024 partido no jugado», «Santos Binacional no programado 2024» | Media | Bajo | No |
| H-009 | L2 | 2024 | fase-zonal | Partidos sin hoja, sin fecha, sin estadio y sin árbitro: Ayacucho FC 1-0 Binacional (marcador 1-0 y 0 goles listados; `raw/errors.csv` = CacheMiss de la hoja de Google) y Llacuabamba–Alianza Universidad (`fallback_needed`: «sin google sheet embebido») | 2 | Faltan la fecha (calendario y racha), el goleador, el árbitro y las alineaciones | Fecha y goleador: prensa regional (Ayacucho, Huamachuco o Trujillo), Soccerway, Flashscore. **La hoja de Ayacucho–Binacional puede recuperarse volviendo a descargarla (CacheMiss)** | Media | Medio | **DC** (re-descarga de 1 ficha) |
| H-010 | L2 | 2024 | reducido / Semifinal 2 | Falta la vuelta: JP II College 2-1 Comerciantes (13-10-2024, pasó JP II 4-3 en penales), «lectura parcial» | 1 | La llave figura incompleta (1/2) | Wikipedia (play-offs 2024); prensa: «Juan Pablo II College Comerciantes semifinal vuelta 13 octubre 2024 penales» | Media | Bajo | No (D-3) |
| H-011 | L2 | 2024 | fase-grupos B y Descenso; reducido | 20 filas de estructura en «lectura resumida»: Grupo B, Descenso y las 5 llaves. Se duda de que cuartos y final fueran a **partido único** | 20 filas, 7 grupos | Si la final fue de ida y vuelta, falta un partido | Wikipedia es/en, sección del formato; prensa: «final Liga 2 2024 partido único sede» | Media | Bajo | No |
| H-012 | L2 | 2023 | general / Fase regular | Alfonso Ugarte: nosotros 27 (10.º, 24 PJ) y Wikipedia 26 (14.º, 26 PJ). Los 2 partidos que no jugó están declarados como «retiro» | 1 club, 2 partidos | Del 10.º al 14.º se desplazan 5 clubes | Notas de Wikipedia 2023 («Desciende Alfonso Ugarte, walkovers»); prensa: «Alfonso Ugarte descuento de puntos 2023», «Alfonso Ugarte walkover Liga 2 2023» | Media | Bajo | No |
| H-013 | L2 | 2023 | reducido / Final | Falta la vuelta: Los Chankas 3-1 Alianza Universidad (27-10-2023, Chankas 3-2 en penales), «texto leído» | 1 | La final se muestra incompleta y el campeón no se ve | Wikipedia 2023 (liguilla); prensa: «Los Chankas campeón Liga 2 2023 penales Alianza Universidad» | Media | Bajo | No (D-3) |
| H-014 | L2 | 2023 | Fase regular | `date_ok = False` (el día de la semana no cuadra): Coopsol–Santos 2023-05-02, Aurich–Stein y Santos–Huaral 05-29, USM–Santos 06-05, Santos–Aurich 07-07 | 5 | Calendario, rachas y días de descanso | Soccerway o Flashscore (fecha y hora); prensa del día. [S] Puede ser el día o el mes intercambiado | Baja | Bajo | No |
| H-015 | L2 | 2023 | Fase regular | El marcador no coincide con el artículo: Ayacucho–Llacuabamba 1-3 (artículo 0-4) y USM–Comerciantes Unidos 0-1 (artículo 1-0). Las tablas coinciden con Wikipedia, así que [S] el que se equivoca es el artículo | 2 | Solo afecta a GF/GC y al goleador | Soccerway; prensa | Baja | Bajo | No |
| H-016 | L2 | 2026 | fase-regional / Grupo 2 | Residuales de Bentín −3, Ayacucho +3, Huancayo II −1 y Alianza U +2. **El 1.º del grupo cambia y las bonificaciones de la fase final contradicen nuestra tabla** | 4 clubes, 2 a 4 partidos candidatos | Cambia el ganador del grupo, que lleva +2, y el orden 1.º, 2.º, 4.º, 6.º y 7.º | es.wikipedia «Liga 2 2026 (Perú)», Grupo 2 y cuadrícula; prensa: «Bentín Tacna Heroica Ayacucho FC 2026», «Bentín pierde puntos en mesa», «Alianza Universidad Sport Huancayo 2026 resultado»; comunicados de la Comisión de Justicia de la FPF | **Alta** | Medio | No |
| H-017 | L2 | 2026 | fase-final / Descenso A y B | No están en `tablas.txt`. Descenso A tiene 2 de 6 partidos (4 huecos por la retirada de San Marcos) | 2 grupos | Quién desciende | Wikipedia 2026 (Grupo Descenso A y B) | Media | Bajo | No |
| H-018 | L2 | 2026 | fase-regional G1 y fase-final Descenso A | FC San Marcos se retiró: 18 huecos «retiro». Evidencia: «Wikipedia 2026-12-01 (retirado)», una sola fuente | 18 partidos | Con la regla del 3-0 explica los +3 y +6 de los 8 rivales | Prensa: «FC San Marcos se retira Liga 2 2026», comunicado de la FPF; fecha de la retirada (¿cuentan sus 2 partidos jugados? [S]) | Alta | Bajo | No |
| H-019 | L2 | 2026 | definiciones / Final y Repechaje | Faltan la vuelta de la final (ADA Jaén–USM; ida 1-0) y la del repechaje (Mannucci–Unión Comercio; ida 4-4). Datos hasta 2026-11-29 | 2 | Campeón, ascenso y repechaje sin cerrar | Wikipedia 2026, prensa: «final Liga 2 2026 vuelta Universidad San Martín ADA Jaén», «repechaje Mannucci Unión Comercio» | Alta | Bajo | **DC** (2 fichas) |
| H-020 | L2 | 2025-2026 | definiciones | 20 filas de estructura de llaves en «lectura resumida». En 2025 hay una sola llave de cuartos (cuartos-1, a partido único), además de «segundo ascenso» y «tercer puesto» | 2025: 12 filas / 6 llaves; 2026: 8 / 4 | Formato y orden de las llaves en la web | Wikipedia en inglés, sección del formato; prensa: «Liga 2 2025 formato play-offs segundo ascenso» | Baja | Bajo | No |
| H-021 | L2 | 2025 | definiciones → L3 | Melgar B–Defensor Arguedas (2025-10-12) pasó de L2 a L3 como cuartos 3; evidencia «sin verificar el resultado de la serie» | 1 | Llave de cuartos de L3 2025 | Wikipedia en inglés «2025 Liga 3», cuartos de final | Baja | Bajo | No |
| H-022 | L2 | 2020-2022 | todas | Temporadas fuera del bundle (decisión D10 del plan 2026-12-02): 48, 136 y 156 partidos curados. **2022 no tiene llaves** (solo Apertura 78 + Clausura 78) y 2021 tiene 4 de reducido [V] | 340 partidos | Si se publican, faltan la estructura, los huecos y la comprobación | Wikipedia «Liga 2 2020/2021/2022 (Perú)» (formato, ¿hubo final en 2022?, número de partidos); calidad propia: 12 días de la semana incoherentes, 2 marcadores contra artículo, 10 equipo-partido con <11 titulares y 2 goleadores fuera de la alineación | Baja (hasta D-4) | Alto | Quizá DC (llaves de 2022) |
| H-023 | L2 | 2024 | fase-zonal | Hojas inconsistentes excusadas: ADA–Pirata (jugador repetido, Carrillo) y las 2 sin hoja | 3 | Minutos y apariciones duplicadas | Prensa (ficha técnica) si existe; si no, no se puede | Baja | Bajo | No |
| H-024 | L2 | 2024 | fase-zonal | ADA Jaén–JP II College 3-1 en el título; el artículo dice 2-1 | 1 | GF/GC y goleador | Soccerway o Flashscore | Baja | Bajo | No |
| H-025 | L2 | 2024 | n/a | UCV Moquegua sin `team_id` de SofaScore | 1 club | Sin escudo ni enlace | Buscar el club en SofaScore («UCV Moquegua» / «Universidad César Vallejo Moquegua») | Baja | Bajo | **SS** (consulta de 1 equipo) |
| H-026 | L2 | 2021-2026 | n/a | Alineaciones con <11 titulares: 2021 4, 2022 6, 2023 1, 2024 3, 2026 2 (p. ej. 2026 Alianza Universidad–Estudiantil CNI y Bentín–Binacional) | 16 | Minutos por jugador | Ficha técnica en la prensa; en general no se resuelve | Baja | Medio | No |

---

## 4. Tabla de Liga 3

| id | liga | temp. | fase/grupo | Qué falta o qué duda hay | Casos | Por qué importa | Cómo verificarlo (fuente y palabras clave) | Prio. | Esf. | Desc. |
|---|---|---|---|---|---|---|---|---|---|---|
| H-101 | L3 | 2025 | fase-regional / Grupo 3 | Residuales de Ucrania +2 y Ecosem −1. Wikipedia: Ucrania 1.º con 31 (igualado con Construcción Civil y Nuevo San Cristóbal). Nosotros: NSC 1.º, Huancayo II 2.º, Ucrania 4.º. **Las bonificaciones (+2 Ucrania y +1 Construcción Civil) siguen a Wikipedia** | 2 clubes, 1 partido candidato (Ecosem 2-2 Ucrania, 2025-07-19) | Cambia el ganador del grupo y la bonificación de la fase final C y D | en.wikipedia «2025 Liga 3» y es.wikipedia «Liga 3 2025», Grupo 3 (cuadrícula y desempates); prensa de Pasco y Huancayo: «Ecosem Pasco Deportivo Ucrania 19 julio 2025» | **Alta** | Medio | No |
| H-102 | L3 | 2025 | fase-regional / Grupo 3 | Rauker FC descalificado (15 huecos), más 2 resultados que Wikipedia lista «sin precisar si se jugó o se adjudicó»: Construcción Civil 3-0 UDA y Ecosem 0-3 UDA | 17 partidos | Con la regla del 3-0 explican +6 o +9 de 7 clubes | Prensa: «Rauker FC descalificado Liga 3 2025», «UDA Construcción Civil 3-0 mesa»; comunicado de la FPF o de la LINFA | Alta | Medio | No |
| H-103 | L3 | 2025 | fase-regional / Grupo 1 | Cultural Volante 20 → 17 (−3) y Carlos Stein 13 → 16 (+3); 4 posiciones del 6.º al 9.º cambian | 1 partido candidato (Volante 2-1 Stein, 2025-06-22) | Puesto del 6.º al 9.º | Wikipedia 2025, Grupo 1; prensa: «Cultural Volante Carlos Stein 22 junio 2025», «Carlos Stein gana en mesa» | Media | Bajo | No |
| H-104 | L3 | 2025 | fase-regional / Grupo 2 | Juventud Santo Domingo 1-1 Unión Huaral (2025-07-27); **el artículo dice 2-0**. Wikipedia cuadra con el 2-0: Huaral −1 y JSD +2 | 1 | Huaral y Alianza Lima II se cruzan en el 3.º y el 4.º | Prensa: «Juventud Santo Domingo Unión Huaral 27 julio 2025»; si se confirma, añadirlo a `dechalaca_marcadores_corregidos.csv` | Alta | Bajo | No |
| H-105 | L3 | 2025 | fase-regional / Grupo 4 | `competiciones_huecos.csv` dice «Diablos Rojos de Juliaca fue descalificado», pero tiene sus 16 partidos y 9 puntos (igual que Wikipedia). Además, hay dos W.O. entre ambos: el del 08-03 lo perdió Diablos Rojos (0-3 en su casa; Futbolperuano 03-08 y 04-08-2025: no se presentó ante Melgar B, su «tercer W.O.») y el del 06-11 aparece como derrota de Melgar B de local (0-3), sin fuente que lo confirme y con una nota de Futbolperuano del 11-06-2025 que podría ser de un W.O. de Diablos Rojos, así que ese marcador puede estar al revés (pendiente en `partidos_motivos_pendientes.md`) | 1 fila de hueco que no genera nada; 2 W.O. | Riesgo de que un cambio futuro le quite partidos; el W.O. de Melgar B como local es raro y no está confirmado | Prensa de Puno: «Diablos Rojos de Juliaca descalificado 2025» (¿descalificado al final o para 2026? [S]), «Melgar B Diablos Rojos walkover» | Media | Bajo | No |
| H-106 | L3 | 2025 | Grupo 4 → 2026 Grupo 4 | Identidad de los clubes: Alto Rendimiento (2025) y Corazón de León – AR (2026); FCR San Antonio, que Wikipedia llama «Real San Antonio» (2025), y Sporting Company (2026). Las claves son distintas y no hay `team_id` en 2025 | 2 pares + Construcción Civil sin `team_id` | Historial del club partido en dos y escudo vacío | Wikipedia (sección de equipos 2025 y 2026, cambios de nombre); prensa de Arequipa: «Corazón de León Alto Rendimiento», «Sporting Company Real San Antonio» | Media | Bajo | **SS** (3 `team_id`) |
| H-107 | L3 | 2025 | definiciones / Cuartos 4 | Falta la vuelta: Sport Huancayo II 4-1 Nacional (11-10-2025, 4-2 en penales), «lectura parcial» | 1 | Llave incompleta | Wikipedia en inglés «2025 Liga 3»; prensa de Huancayo | Media | Bajo | No (D-3) |
| H-108 | L3 | 2025 | fase-final / Grupo A | Unión Huaral–Juventud Cautivo (2025-08-30): DeChalaca lo puso en la fase regional y se reasignó a la fase final, Grupo A, «sin verificar la letra del grupo» | 1 | Grupo de la fase final | Wikipedia 2025, segunda fase (composición de los grupos) | Baja | Bajo | No |
| H-109 | L3 | 2025 | fase-regional y fase-final | 53 filas de estructura (8 grupos) en «lectura resumida» | 53 | Composición de los grupos | Copiar de forma literal las listas de Wikipedia es/en | Media | Bajo | No |
| H-110 | L3 | 2025 | varias | El marcador no coincide con el artículo en 5 fichas. Una cambia la tabla (H-104). En las otras 4 la tabla coincide con Wikipedia, así que [S] el artículo se equivoca: Juventud Alfa–Huancayo II 1-2 (artículo 1-1), Lute–USD 3-0 (0-4), Huamachuco–Bolognesi 10-0 (9-0), Volante–UCV B 3-0 (0-3) | 4 | GF/GC | Soccerway o prensa | Baja | Bajo | No |
| H-111 | L3 | 2025 | n/a | Calidad: <11 titulares 4; 1 hoja excusada (Nacional–Ucrania, minutos imposibles); técnico ausente en 2 equipo-partido; 50 equipo-partido con <5 suplentes (7 %) | ≈57 | Planteles y minutos | En su mayoría no se puede resolver | Baja | n/a | No |
| H-112 | L3 | 2026 | fase-regional / Grupo 4 | Corazón de León retirado (11 huecos, «una sola fuente, sin resolución de la LINFA verificada») y Defensor Arguedas excluido (12, «sin resolución de la LINFA verificada ni apelación conocida»). Además, Melgar II 3-0 Sporting Company se jugó sin ficha | 24 partidos | Es la diferencia más grande con Wikipedia (+9 a +12 por club; 5 posiciones). Con la regla del 3-0 cuadra todo | Comunicado de la LINFA del 27-06-2026 (Arguedas); prensa: «Defensor José María Arguedas excluido Liga 3 2026», «Corazón de León retirado Liga 3 walkover»; resultado y fecha de «Melgar Sporting Company 3-0 2026» | **Alta** | Medio | No |
| H-113 | L3 | 2026 | fase-regional / Grupo 3 | UDA +3 y AD Tahuishco −3. Partido candidato: Tahuishco 4-0 UDA (2026-07-05), cuya ficha se titula «en-vivo-…-0-uda-0». Además, UDA 0-3 Nuevo San Cristóbal está «sin precisar si se jugó» | 2 partidos | Orden del 4.º al 7.º | Wikipedia 2026, Grupo 3; prensa: «AD Tahuishco UDA 5 julio 2026», «UDA gana en mesa Tahuishco» | Alta | Bajo | No |
| H-114 | L3 | 2026 | fase-regional / Grupo 1 | Carlos Stein 0-3 Juventud Cautivo «sin precisar si se jugó o se adjudicó de oficio» | 1 | Residual 0 con la regla del 3-0 | Prensa: «Carlos Stein Juventud Cautivo 2026 walkover» | Baja | Bajo | No |
| H-115 | L3 | 2026 | fase-final / Grupo B | Juventud Cautivo +2 y Juan Aurich −1. Partido candidato: Aurich 0-0 Cautivo (2026-10-24) | 1 | Puntos de la fase final, que clasifica a cuartos | Wikipedia 2026, fase final B; prensa: «Juan Aurich Juventud Cautivo 24 octubre 2026» | Media | Bajo | No |
| H-116 | L3 | 2026 | definiciones | Solo están los 4 cuartos (8 partidos, hasta 2026-11-29). **Faltan las semifinales y la final**, en datos y en estructura (`competiciones_estructura.csv` no tiene esas llaves) | ≈6 [S] | Campeón y ascenso a Liga 2 | Wikipedia 2026 (formato y fechas); prensa: «semifinales Liga 3 2026» | Alta | Medio | **DC** |
| H-117 | L3 | 2026 | fase-regional / Grupo 2 | Sporting Cristal B 1-1 Deportivo Coopsol, sin hoja ni fecha: la ficha enlaza la hoja de Cantolao–Pirata. La fecha «23 de agosto» sale de una «lectura resumida» | 1 | Calendario; goleadores | Prensa: «Sporting Cristal Coopsol Liga 3 23 agosto 2026»; Soccerway | Media | Bajo | No |
| H-118 | L3 | 2026 | fase-final A y C | La hoja lista más goles que el marcador: Sporting Company 5-2 Valle Sagrado (3 goles listados de Valle) y Unión Santo Domingo 4-0 Volante (5 de USD). Los puntos coinciden con Wikipedia | 2 | GF/GC y tabla de goleadores | Prensa o Soccerway: marcador y autores | Media | Bajo | No |
| H-119 | L3 | 2026 | varias | 17 hojas excusadas (`error_calidad`): <11 titulares (ANBA 9, JSD 9, Stein 9, UCV B 8 y 5, Ecosem 5), goleadores fuera de la alineación (9 goles en 5 partidos), 2 jugadores repetidos y minutos imposibles | 17 partidos | Planteles, minutos y goleadores | Solo los goleadores se pueden verificar en la prensa local. Las alineaciones casi nunca | Media | Alto | No |
| H-120 | L3 | 2026 | varias | El marcador no coincide con el artículo en 4 fichas. Las tablas coinciden con Wikipedia, así que [S] el artículo se equivoca: Cautivo–Alianza Lima B 3-1 (2-1), Patriotas–Sporting 0-4 (0-3), Sporting–ANBA 0-1 (1-0), Melgar B–Nacional 4-1 (0-5) | 4 | GF/GC | Soccerway o prensa | Baja | Bajo | No |
| H-121 | L3 | 2026 | n/a | Árbitro ausente en 14 partidos (4,2 %), 1 el 31-05, 12 entre el 30-09 y el 31-10 y 1 sin fecha (Cristal B–Coopsol); 1 estadio; técnico ausente en 7 de 668 equipo-partido | 22 datos | Fichas de árbitro y técnico | Prensa local («terna arbitral»), designaciones de la Comisión de Árbitros de la FPF | Baja | Medio | No |
| H-122 | L3 | 2025-2026 | n/a | Alias de jugador pendientes (`dechalaca_alias_jugadores_pendientes.csv`): Morales/Rosales Alessandro (Aurich, impacto 10), Chiroque Joau/Josué (Amazon Callao, 7), Casavilca Luis/Wis (Patriotas, 3), Alaoz/Aráoz Juan (Cienciano B, 3), Orihuela Francesco/Francisco (Municipal 2025, 2), Galdo/Galoc Manuel (Cristal B, 2) | 6 | Planteles: un jugador partido en dos | Transfermarkt o Soccerway (plantel 2026 del club), Instagram del club; «Alessandro Rosales Juan Aurich» | Baja | Bajo | No |
| H-123 | L3 | 2026 | fase-final C/D, regional G1/G3, definiciones | 34 filas de estructura en «lectura resumida» | 34 | Composición de los grupos | Listas literales de Wikipedia | Baja | Bajo | No |

---

## 5. Comunes a las dos ligas

| id | Qué | Casos | Cómo verificarlo | Prio. | Esf. |
|---|---|---|---|---|---|
| H-201 | **Regla de los partidos adjudicados.** Wikipedia cuenta como jugados (3-0) los partidos ante clubes retirados o descalificados; nosotros los dejamos fuera de la tabla. Por grupo: L2 2023 FR 2; L2 2024 ZS 3 y GA 9; L2 2026 G1 14 y Descenso A 4; L3 2025 G3 15 (+2 dudosos); L3 2026 G1 1, G3 1 y G4 23. Excepción: L2 2024 Zona Norte, donde Wikipedia **quita** a Aurich y Huaral (30 huecos) en vez de adjudicar | ≈72 partidos en 9 grupos (+2 dudosos) | Reglamento de la Liga 2 o la Liga 3 de cada año (FPF: «reglamento Liga 2 2026 retiro de un club resultados») para saber si es la regla oficial | **Alta** (decisión D-1) | Bajo |
| H-202 | **Las bonificaciones de la fase final siguen a Wikipedia y no a nuestras tablas.** Contradicen nuestra tabla en L2 2026 G2 y en L3 2025 G3; en el resto (L2 2025, L2 2026 G1, L3 2025 G1/G2/G4, L3 2026 G1-G4) coinciden [V] | 2 grupos, 4 bonificaciones | Se resuelve con H-016 y H-101 | Alta | Bajo |
| H-203 | La comparación con Wikipedia no cubre GF/GC, las llaves ni varios grupos (ver §2) | 3 grupos sin comparar + todas las llaves + GF/GC de 31 grupos | Ampliar `tablas.txt` con columnas PG/PE/PP/GF/GC, copiadas de forma literal | Media | Medio |

---

## 6. Orden de ejecución recomendado

0. **Volver a transcribir de forma literal** las tablas de Wikipedia, con todas las columnas, de los 12 grupos con residual y de los 3 sin comparar (L2 2026 Descenso A/B y L3 2026 G2), más las notas al pie de sanciones. Sin esto, todo lo demás se apoya en una transcripción no auditada [S].
1. **Decidir D-1** (regla del 3-0) con el reglamento en la mano (H-201). Por sí sola explica 3 grupos enteros y la mayor parte de la diferencia de otros 6, sin tocar ni un partido.
2. **Ganadores de grupo en conflicto**: H-016 (L2 2026 G2) y H-101 (L3 2025 G3), y con ellos H-202. Cambian quién es 1.º y las bonificaciones que ya se aplicaron.
3. **Resultados dados vuelta, uno por grupo, de impacto alto y esfuerzo bajo**: H-104 (JSD–Huaral, con el artículo a favor), H-113 (Tahuishco–UDA), H-002 (San Marcos–Comerciantes), H-103 (Volante–Stein) y H-115 (Aurich–Cautivo). Cada uno se confirma con una sola búsqueda de prensa por fecha.
4. **Sanciones de Liga 2 2024**: H-001 (Municipal), H-003 (UCV Moquegua y Stein), H-004 (Pirata), H-005 (Binacional) y H-012 (Ugarte 2023). Van a `competiciones_ajustes_tabla.csv` con la cita literal.
5. **Retiros y exclusiones con una sola fuente**: H-112 (Corazón y Arguedas, 23 partidos), H-018 (San Marcos 2026) y H-102 (Rauker y los 2 de UDA).
6. **Partidos jugados sin ficha** (si se aprueba D-3): H-007, H-010, H-013 y H-107, y Melgar II 3-0 Sporting (H-112).
7. **Descargas que lanza Alvaro**: H-019 (vueltas de la final y del repechaje de L2 2026), H-116 (semifinales y final de L3 2026, después de añadir sus llaves a la estructura) y H-009 (volver a descargar Ayacucho–Binacional).
8. **Fechas y fichas sin hoja**: H-009, H-117 y H-014.
9. **Estructura «lectura resumida» → literal**: H-011, H-020, H-109 y H-123. Ampliar la comparación: H-203, H-017.
10. **Cobertura menor**: H-106 y H-025 (`team_id`, con SofaScore lanzado por Alvaro), H-121 (árbitros), H-122 (alias), H-118, H-110, H-120 y H-024 (GF/GC).
11. **Liga 2 2020-2022** (H-022), solo si D-4 dice que sí.

## 7. Decisiones que necesitan a Alvaro

- **D-1 Partidos adjudicados.**
  - (a) Contarlos como 3-0, como Wikipedia y (casi seguro [S]) el reglamento. Es lo más fiel a la tabla oficial, pero mete partidos sin ficha en la tabla.
  - (b) Dejarlos fuera con una nota, como ahora. Es más honesto con los datos, pero la tabla nunca cuadrará con la oficial.
  - (c) Las dos cosas: tabla oficial con 3-0 y una columna «jugados».

  Además: si los clubes retirados o descalificados con 0-2 PJ (Aurich y Huaral 2024, San Marcos 2026, Rauker 2025, Corazón y Arguedas 2026) se muestran como filas o se sacan.
- **D-2 Conflicto de marcador sin una tercera fuente.** Si DeChalaca y Wikipedia discrepan y la prensa no lo aclara, ¿cuál gana? La propuesta es exigir 2 fuentes independientes para cambiar un marcador y, si no las hay, marcarlo como «en disputa».
- **D-3 Partidos sin ficha con resultado conocido** (6 casos). ¿Se añaden como partido manual (marcador y fecha, sin alineaciones), siguiendo el modelo de `competiciones_partidos.csv`?
- **D-4 Liga 2 2020-2022.** ¿Se publican? Hace falta la estructura completa y confirmar si 2022 tuvo final.
- **D-5 Identidad de clubes.** ¿Alto Rendimiento es el mismo club que Corazón de León – AR, y FCR San Antonio el mismo que Sporting Company, a efectos de historial?
- **D-6 Bonificaciones.** ¿Se calculan con nuestras posiciones regionales o se fijan según la fuente oficial? Tras H-016 y H-101 deberían coincidir; si no, hay que elegir.

## 8. Lo que no se puede resolver con internet

- **Alineaciones incompletas o inconsistentes de la fuente**: 38 equipo-partido con <11 titulares, 3 jugadores repetidos, minutos imposibles y bancas cortas en L3 (7-11 % con <5 suplentes). La prensa casi nunca publica las alineaciones de L3; quedan como «ficha parcial».
- **Dorsales repetidos** (165 equipo-partido) y dorsales que alternan: son erratas de la fuente y el dorsal no es clave de nada.
- **Homónimos con el mismo `player_key`** (41 casos del mismo día, según `informe_planteles.md`, H3). Revisado después: no es un hueco. La identidad de un jugador es club más `player_key`, y la API del plantel, el esquema y el control de calidad ya filtran por club; el mismo nombre en dos clubes son dos personas y no se mezclan. Solo quedaban 4 alineaciones con el mismo nombre dos veces dentro de un club, ya resueltas (se conserva la fila con el dorsal habitual).
- **Las fichas de DeChalaca que faltan**: no se pueden bajar desde aquí (robots.txt bloquea a los agentes); las tiene que lanzar Alvaro (H-009, H-019 y H-116).
- **Los `team_id` de SofaScore**: requieren una consulta a SofaScore, que debe lanzar Alvaro.
- **Las decisiones D-1 a D-6**: son de criterio, no de datos.
- **Si Wikipedia está al día**: ninguna de sus tablas es oficial. Donde sea la única fuente (los huecos con «una sola fuente»), hay que buscar un comunicado de la FPF o la LINFA. Si no existe, queda como **[S]** declarado y no se puede cerrar.

## Actualización 2026-12-06
- **H-009 Ayacucho–Binacional 2024 (Liga 2, Zona Sur):** fechado el 2024-06-16 (1-0, fecha 12) con la acción nueva `fechar` de `competiciones_partidos.csv` (futbolperuano.com y ovacion.pe). La regla de huecos usa la clave nueva `2024-06-16|ayacucho fc|deportivo binacional`. El partido sigue sin hoja de alineaciones.
- **H-112 Melgar B–Sporting Company 2026 (Liga 3, Grupo 4):** **fue W.O.**, no se jugó (Sporting estaba suspendido y excluido en esas fechas: sqala.tv, Correo Arequipa, futbolperuano.com, El Pueblo). El partido se carga con `agregar` y la columna nueva `walkover=si`.
- **H-004 Pirata −3 (Liga 2 2024):** sigue en confianza **media**. es.wikipedia trae las cifras (1.541 de 1.620 minutos exigidos, le faltaron 79), pero ninguna prensa ni resolución nombra el descuento (13 búsquedas).
- **Sporting Company −3 por la reincorporación (Res. 008-2026-CA-LINFA, según El Pueblo del 18-07-2026):** **no se aplica**. La tabla de futbolperuano.com del Grupo 4 le da 32 puntos (42-18), igual que la nuestra, y la fase final le da 1 punto de bonificación por terminar 2.º, que solo cuadra con 32. Una sola fuente lo menciona y la tabla oficial no lo refleja.

