# Revisión en frío de los movimientos de clubes

Estado: HECHO CON RESERVAS. Revisé las 101 filas. Para cada una leí el wikitexto completo de es y en.wikipedia (descargado el 2026-12-16) y abrí unas 50 páginas de prensa. No abrí las notas de ESPN de las filas 25-27 ni las de La República e Infobae de las filas 31-32; esas filas se apoyan en la tabla acumulada de Wikipedia. Veredictos: 94 CONFIRMADA, 7 CORREGIR, 0 NO VERIFICABLE por fila. Detalle en `veredicto_por_fila.csv`.

## Filas a corregir
- **21** Municipal, Liga 2 2024: la Res. 157-CL-FPF-2024 es de la Comisión de Licencias, no del Tribunal. El cuerpo de Infobae y es.wikipedia dicen «Comisión». El motivo debe decir «La Comisión de Licencias (Res. 157-CL-FPF-2024), confirmada tras apelación».
- **41** Rauker: el borrador cuenta tres walkovers («fechas 2, 3 y 4»). Wikipedia cuenta dos (fechas 2 y 3). La sanción de la Comisión Disciplinaria dio por perdidos los partidos desde la fecha 4.
- **47** San Marcos: falta la sanción del 20-ago-2026. Futbolperuano cita una exclusión de la Liga 2 por dos temporadas (2027-2028), con 20 UIT y «pérdida de categoría». `hacia_liga=fuera` lo respalda solo el redactor de Futbolperuano. El comunicado de la LFPP no nombra destino. Wikipedia pone «Retirado. Liga3 2027». Propongo `liga-3`; si se prefiere no afirmar un destino de 2027, dejar `fuera` y decirlo.
- **51** Corazón de León: «no se presentó ante Sporting Company» no tiene respaldo. Futbolperuano (3-ago) dice que el partido se suspendió por ausencia de efectivos policiales. Se registró 0-3, y la resolución de la LINFA no aparece. La fecha 2026-08-02 es la del partido.
- **98-100** ASA, Juventud Huracán y AD Tahuishco: es y en.wikipedia se contradicen en los ordinales (ASA 3.º/4.º, Huracán 4.º/3.º, Tahuishco 5.º/7.º). Los cuatro clubes son correctos. Hay que quitar el ordinal.

## Casos de oro
- **Binacional**, filas 9, 29, 30, 61, todas CONFIRMADAS. 17.º en 2023. Reposición por cautelar del Tercer Juzgado Civil de Puno, no ascenso (es.wikipedia: «2 reintegrados por resolución judicial»). Salida el 19-ago-2025 con 5 partidos anulados (fechas 2-6 del Clausura, verificados). Último del Grupo Descenso B en 2026.
- **Aurich y Huaral** (19, 20): CONFIRMADAS. Licencia B denegada el 9 y el 11-abr-2024 (RPP, Depor).
- **Municipal**: la fila 45 está CONFIRMADA y la 21 va a corregir.
- **Alfonso Ugarte** (14): CONFIRMADA. Resolución del 14-sep-2023 y baja a la Copa Perú.
- **Arguedas, Sporting Company** (48-50): CONFIRMADAS. Res. 002-LINFA-CD-2026 y Res. 008-2026-CA-LINFA.
- **Garcilaso** (7): CONFIRMADA. Campeón de la Copa Perú 2022 (5-1 a Atlético Bruces). No estaba en los 19 clubes de la Liga 1 2022, así que no es un cambio de identificador.

## Las siete decisiones
1. `expulsion` es correcto. La FPF escribe «definitivamente excluido». El diseño define expulsion como «lo saca el organizador». El num. 10.4 regula el retiro del club, que no fue voluntario. «Descalificado» es la etiqueta de tabla de Wikipedia.
2. El hecho es cierto, pero hay un hueco real. Binacional aceptó jugar la Liga 2 el 24-feb-2026 (Futbolperuano). El 16-feb la Liga 2 había anunciado que no competiría (17 equipos). Con `_unexplained`, una fila `expulsion` no explica una entrada a Liga 2 2026. Hace falta una fila `reposicion` en liga-2 2026.
3. Ver fila 47.
4. Correcto según el diseño: `temporada` es la edición que no juega. El borrador lo documenta como convención.
5. Ambas afirmaciones se cumplen. Binacional y Ayacucho volvieron por reposición. La Zona Norte 2024 tuvo 7 clubes (AUH, SMA, LLA, JPA, ADA, PIR, CST) y la Zona Sur 9. El documento de estructura y `competiciones_estructura.csv` (líneas 26-34) todavía listan 9 en el Norte.
6. y 7. Ver la sección siguiente.

## Cambios de nombre e identidad
- **UCV Moquegua → Deportivo Moquegua (492848): misma entidad.** es.wikipedia: fundado el 17-12-2021 «como UCV Moquegua», refundado el 19-12-2024. Es el mismo club en Liga 2 2024 (como UCV), Liga 2 2025 y Liga 1 2026. Se desvincula de la Universidad César Vallejo, que es el club de Trujillo (fila 26). No mapear a ese.
- **FCR San Antonio → Sporting Company (1106447): misma entidad jurídica.** Futbolperuano 27-may-2026 cita el comunicado del club: cambio de denominación «inscrito ante SUNARP» tras fusionarse con el Sporting Company de Arequipa. El partido del 30-may (el de los incidentes) lo jugó aún como «San Antonio». es.wikipedia: fundado el 10-09-2022 como FCR San Antonio.
- **Construcción Civil → Ucayali FC (1092537): misma institución, con cambio de nombre y de sede.** Fecha 23-abr-2026 (en.wikipedia). Futbolperuano 19-may-2026: «el club que hasta la temporada pasada se llamaba Construcción Civil ahora es Ucayali FC». No es Rauker FC, que también es de Ucayali. La cita «no es el mismo club en sentido estricto» (Tu Diario Huánuco) no pude abrirla: NO VERIFICABLE.
- **Juventud Alfa → Valle Sagrado FC (1229164): misma plaza y sede (Písac), con matiz.** es.wikipedia: «anteriormente Juventud Alfa FC», refundado el 26-11-2025. Futbolperuano 20-may-2026: el presidente dice «proyecto nuevo… adquirido de un club que se llamaba Juventud Alfa de Pisac». No aclara si se compró la razón social o solo la plaza.
- **Alto Rendimiento → Corazón de León (1106442): misma plaza por fusión.** Alto Rendimiento JVM se fusionó en febrero de 2026 con Corazón de León (Cusco). A fines de marzo se sumó Defensor Cubillas y la sede pasó a Yauri (es.wikipedia). Es una identidad compuesta, no un simple cambio de nombre.
- Comprobación de conjunto: es.wikipedia cuenta 31 clubes que siguen de 2025 a 2026 en Liga 3 (37 − 2 ascendidos − 4 descendidos). Los 31 salen solo si estos cuatro se cuentan como continuación.
- **Juventus FC = Juventus de Huamachuco** y **Deportivo Municipal (Pangoa) = Municipal de Pangoa (Junín)**: es.wikipedia los enlaza a páginas propias. Municipal de Lima está en el Grupo 2 de 2025 y Pangoa en el Grupo 3. El alias del repo (`dechalaca_alias_clubes.csv` línea 48) coincide.

## Fechas y temporada
Las 101 `temporada` cumplen la convención; no hay error. Fechas que no son la del hecho:
- Fila 7: es la de la nota.
- Fila 28: es el comunicado del club; la FPF aceptó el fallo el 25-nov.
- Fila 45: es la de la nota (en.wikipedia dice 27-mar; la ratificación fue el 7-may).
- Fila 48: es el anuncio del club.
- Filas 35 y 36: es la final; ascendieron antes.
- Fila 62: es la de la nota.
- Filas sin fecha que consta: 12 (2023-09-14) y 40 (2025-11-16).

## Observaciones de integración (no son errores de hecho)
`partidos_afectados` está vacío en las filas `a_mitad_de_torneo` (14, 21, 30, 41, 47, 48, 49, 51). El validador (V3) lo exige. En `_unexplained`, la entrada de Municipal a Liga 3 2025 tampoco queda explicada por `licencia_revocada`. No ejecuté el validador.

## No verificable
- ~~El estado de la apelación de Carlos Stein en 2026 (Res. 013-LINFA-CD-2026).~~ Cerrado el 2026-12-19: la apelación prosperó y bajó por posición; falta solo el texto de la resolución.
- La resolución de la LINFA sobre Corazón de León (pendiente al 2026-12-19; los hechos del 2-ago están confirmados).
- ~~Por qué Wikipedia rotula «descalificado» a Juventus FC.~~ Revisado el 2026-12-19: no hay resolución de la LINFA; descendió por posición y luego perdió dos partidos por walkover. El rótulo solo está en Wikipedia.
- El destino real de San Marcos en 2027 (sigue sin poder verificarse al 2026-12-19).
- Si el Tribunal Constitucional cambia el destino de Binacional (al 2026-12-19 su plaza de la Liga 1 2027 va como `suspendido`).
