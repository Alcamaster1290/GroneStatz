# Movimientos de clubes: fuentes y comprobaciones

Escrito el 2026-12-16 por el agente investigador de la Tarea 6. Acompaña a `docs/recursos-dashboard/datos-de-apoyo/movimientos_clubes.csv` (la numeración de las fichas sigue el orden del borrador original: el CSV final retira una fila, Sport Chavelines, que no figura en ninguna plantilla de las tres ligas, y agrega una, la entrada de Binacional a la Liga 2 2026). Cada fila del CSV tiene aquí su dato exacto y dónde se leyó. Todo está en español salvo las citas en inglés de Wikipedia.

## Revisión en frío y cambios al CSV final (2026-12-16)

## Revisión del 2026-12-19 (cambios al CSV)

- **Fila 47 (FC San Marcos):** motivo precisado (exclusión por dos temporadas, 2027 y 2028, con multa de 20 UIT y pérdida de categoría); confianza baja a `media` porque su destino de 2027 no consta. Sigue con `hacia_liga=fuera`.
- **Fila 51 (Corazón de León):** el 2-ago-2026 el comisario y los árbitros suspendieron en Puerto Maldonado el partido ante Sporting Company por ausencia de efectivos policiales; la tabla lo registró 0-3 y fue su segundo walkover (el primero, ante Melgar el 12-jul, por falta de ambulancia). No consta la resolución de la LINFA.
- **Fila 53 (Carlos Stein):** cerrado. La Res. 013-LINFA-CD-2026 (11-sep) le impuso descenso automático; apeló y hacia el 25-sep la LINFA dejó sin efecto el descenso y reprogramó sus partidos (ante Juventud Santo Domingo, 30-sep, 6-2). Bajó por posición (8.º del Grupo 1).
- **Fila 54 (Juventus FC):** descendió por posición a dos fechas del cierre (fecha 2026-09-23); después perdió por walkover ante Carlos Stein y Juventud Cautivo (17-oct). No consta resolución de la LINFA que lo descalifique: el rótulo «descalificado» solo está en Wikipedia.
- **Fila 59 (Universidad San Martín):** la fuente citaba el artículo del partido de Mannucci; se reemplazó por notas de la final (ida 29-nov ADA Jaén 1-0; vuelta 6-dic USM 4-1; global 4-2).
- **Fila 60 (Mannucci):** «partido por el segundo ascenso» (2-0 a ADA Jaén, 13-dic), no «subcampeonato». Antes eliminó a Unión Comercio en el repechaje (global 6-6, 3-1 en penales, según el paquete de competiciones; la propuesta de la investigación decía «semifinal», pero en la semifinal Mannucci perdió ante ADA Jaén).
- **Fila 61 (Binacional, descenso Liga 2 2026):** añade la sentencia 114/2026 del TC (30-abr-2026), la orden del Tercer Juzgado Civil de Puno (8-dic) y la Licencia A negada para 2027 por deudas vencidas al 31-ago-2026. Filas nuevas: Sport Boys y Binacional como `suspendido` en la Liga 1 2027; ADA Cajabamba como `ingreso` desde `copa-peru` a la Liga 2 2027 (en `clubes_registro.csv`, sin plantilla todavía).
- **Llegadas desde la Copa Perú:** las filas de campeones y subcampeones (7, 15, 16, 35, 36, 40) pasan a `desde_liga=copa-peru` y la web las muestra en «Llegaron por ascenso». La fila 8 («Segundo de la Finalísima») queda en `fuera` hasta confirmar su redacción.
- **Pendiente (2026-12-19), sin verificar:** el texto exacto de las resoluciones de la LINFA sobre Stein y Corazón de León, el destino de San Marcos en 2027 y los reglamentos de la Copa Perú 2024.

Un segundo agente, que no vio el razonamiento del primero, revisó las 101 filas contra Wikipedia (es y en) y unas 50 páginas de prensa: 94 confirmadas, 7 por corregir, ninguna sin verificar por fila. El informe completo está en `movimientos-de-clubes-revision.md`. Cambios aplicados:

- **Fila 21 (Municipal, Liga 2 2024):** la Res. 157-CL-FPF-2024 es de la Comisión de Licencias, no del Tribunal.
- **Fila 41 (Rauker FC):** dos walkovers (fechas 2 y 3); la sanción dio por perdidos los partidos desde la fecha 4.
- **Fila 47 (FC San Marcos):** se agrega la sanción del 20-ago-2026 (exclusión de la Liga 2 por dos temporadas, 20 UIT, pérdida de categoría) con sus dos fuentes; el destino de 2027 no está confirmado, así que se queda `fuera` y el motivo lo dice.
- **Fila 51 (Corazón de León):** el partido ante Sporting Company se suspendió por ausencia de efectivos policiales (se registró 0-3); no consta que «no se presentó». La fecha queda vacía: 2026-08-02 es la del partido, no la de la resolución.
- **Filas 98 a 100 (ASA, Juventud Huracán, AD Tahuishco):** se quita el ordinal; las dos Wikipedias se contradicen.
- **Fila nueva:** Binacional entra a la Liga 2 2026 por `reposicion` (acepta jugarla el 24-feb-2026). Sin ella la entrada quedaba sin explicar. Confianza `media`: hay una sola nota de prensa de la aceptación.
- **Identidad de clubes:** `datos-de-apoyo/club_identidad.csv` une bajo un mismo `club_id` a UCV Moquegua y Deportivo Moquegua, FCR San Antonio y Sporting Company, Construcción Civil y Ucayali FC, Juventud Alfa y Valle Sagrado FC, y Alto Rendimiento y Corazón de León. Las dos últimas son cambios de identidad con matiz (proyecto nuevo sobre la misma plaza y fusión); la nota de cada fila lo dice.
- **Validador:** una baja anunciada antes del torneo puede tener fecha anterior al primer partido; y un club inscrito en un grupo que no jugó ningún partido (Juan Aurich y Unión Huaral en la Liga 2 2024) no cuenta como miembro de esa edición.

## Cómo se leyó

- **Wikipedia (es y en):** texto fuente (wikitext) de cada página descargado con la API pública de MediaWiki el 2026-12-16 y leído en local, no a través de un resumen automático. Revisiones: es Liga1_2022 (2026-10-22), Liga1_2023 (2026-10-22), Liga1_2024 (2026-06-19), Liga1_2025 (2026-12-06), Liga1_2026 (2026-12-15), Liga2_2022 y 2023 (2026-09-01), Liga2_2024 y 2025 (2026-11-29), Liga2_2026 (2026-12-15), Liga3_2025 (2026-11-27), Liga3_2026 (2026-12-15), Torneo_Clausura_2025 (2026-09-05); en 2025 Liga 1 (2026-12-13), 2024 Liga 2 (2026-12-13), 2025 Liga 3 (2026-12-13), 2026 Liga 3 (2026-12-15).
- **Prensa y organismos:** páginas abiertas con una herramienta de lectura que devuelve un resumen de la página y citas de hasta 125 caracteres; por eso las citas literales de prensa son cortas y el resto es el dato exacto (fecha, número de resolución, marcador). Las que solo vi como extracto de búsqueda están marcadas «extracto de búsqueda» y no figuran en la columna `fuentes`.
- **No leí** los dos sitios de estadísticas de los que se alimenta el proyecto. Las páginas de Wikipedia traen enlaces a las fichas de partido de uno de ellos; no los abrí ni los cito.
- **Archivos del proyecto** usados como contraste (no como fuente pública): `competiciones_huecos.csv`, `competiciones_ajustes_tabla.csv` y `ligas-2-y-3-estructura-wikipedia.md`. Lo marcado «[resumen]» en ese documento se comprobó contra el texto de Wikipedia o se descartó (ver «Dudas y huecos»).
- **Fecha de consulta** de todo lo anterior: 2026-12-16.

## Convenciones que adopté (revisar)

1. `temporada` en salidas **antes del torneo** (descensos administrativos de Juan Aurich y Unión Huaral; descalificación de Deportivo Municipal de la Liga 3 2026): la edición de la que se les impide participar (2024, 2024, 2026). Así el destino «al año siguiente» (V2) cuadra con la plantilla de Liga 3 2025. Si el validador exige la última temporada jugada, hay que cambiar solo esas tres filas.
2. Ascensos desde Copa Perú o Torneo de Reservas y entradas desde fuera de las tres ligas: `tipo=ingreso`, `desde_liga=fuera`, `temporada` = primera del club en la liga de destino (la que figura en `liga`).
3. Salidas: `liga` = liga de origen; `hacia_liga=fuera` cuando el club va a la Copa Perú o pierde la membresía.
4. Se usa **un nombre por club y momento**, tal como lo escribe es.wikipedia en esa página (por ejemplo «UCV Moquegua» en 2024 y «Deportivo Moquegua» en 2025). Los cambios de nombre conocidos están en «Dudas y huecos».
5. `partidos_afectados`: el investigador lo dejó vacío; las ocho filas `a_mitad_de_torneo` lo llevan completo en el CSV final (los partidos de oficio del club en esa edición, o los cinco anulados de Binacional), porque el validador lo exige.
6. Una sola fila por hecho. Cuando un club tiene varios hechos el mismo año (Binacional 2025; Sporting Company 2026) hay una fila por hecho.

## Casos de oro: dónde están

| Caso | Filas | Estado |
|---|---|---|
| Binacional (desciende tras 2023; vuelve a Liga 1 en 2025; sale a mitad del Clausura 2025 con 5 partidos anulados; no está en la Liga 1 2026) | descenso liga-1 2023; reposicion liga-1 2025; expulsion liga-1 2025; descenso liga-2 2026 | completo; la vuelta de 2025 es una reposición judicial, no un ascenso |
| Juan Aurich y Unión Huaral (descenso administrativo antes de la Fase Regional 2024) | descenso_administrativo liga-2 2024 (2 filas) | completo |
| Deportivo Municipal (licencia revocada, 2024) | licencia_revocada liga-2 2024; descalificacion liga-3 2026 | completo; la fecha exacta de la resolución no consta |
| Alfonso Ugarte (2023, walkovers y descenso) | descalificacion liga-2 2023 | completo |
| Rauker FC (descalificado, Liga 3 2025) | descalificacion liga-3 2025 | completo; la fecha de la resolución no consta |
| FC San Marcos (retirado, Liga 2 2026) | retiro liga-2 2026 | completo; destino dudoso (fuera o Liga 3) |
| Corazón de León (descalificado, Liga 3 2026) | descalificacion liga-3 2026 | incompleto: confianza media, sin resolución de la LINFA |
| Defensor Arguedas (excluido por la LINFA, Liga 3 2026) | expulsion liga-3 2026 | incompleto: confianza media, una sola cabecera de prensa más el comunicado del club |
| Sporting Company (suspendido y luego excluido por la LINFA, Liga 3 2026) | expulsion liga-3 2026; reposicion liga-3 2026 | parcial: la exclusión y la reincorporación están; la suspensión previa no la pude confirmar. Además fue reincorporado, hecho que el encargo no mencionaba |

## Filas del CSV

El número es la línea de datos del CSV (1 = primera fila después de la cabecera).

**1. Ayacucho FC · liga-1 2022 · descenso · fin_de_temporada · confianza alta**

- Hecho en el CSV: liga-1 → liga-2, fecha 2022-11-13. Motivo: Terminó 17.º de la tabla acumulada y perdió la revalidación ante Unión Comercio (global 2-4).
- Dato exacto y dónde lo leí: es.wikipedia Liga1_2022, sección «Revalidación»: «Ayacucho FC descendió tras perder en el global 2-4 ante Unión Comercio» (ida 3-0 el 6-nov, vuelta 2-1 el 13-nov). RPP 13-11-2022: «El resultado global quedó 4-2 a favor de Unión Comercio» y «los 'Zorros' descendieron a la Liga 2». La República 31-10-2022: Ayacucho terminó 17.º y jugaba la revalidación ante Unión Comercio.
- Fuentes en el CSV: https://es.wikipedia.org/wiki/Liga1_2022_(Perú); https://rpp.pe/futbol/descentralizado/ayacucho-fc-vs-union-comercio-directo-transmision-vivo-minuto-minuto-revalidacion-liga1-noticia-1446331; https://larepublica.pe/deportes/2022/10/30/liga-1-acumulado-2022-en-vivo-como-quedo-la-tabla-de-posiciones-como-se-define-al-campeon-del-futbol-peruano-y-quienes-clasifican-a-copa-libertadores-y-sudamericana-alianza-lima-sporting-cristal-fbc-melgar

**2. Universidad San Martín · liga-1 2022 · descenso · fin_de_temporada · confianza alta**

- Hecho en el CSV: liga-1 → liga-2, sin fecha. Motivo: Terminó 18.º de la tabla acumulada y descendió.
- Dato exacto y dónde lo leí: es.wikipedia Liga1_2023, «Ascensos y descensos»: «18° … Universidad San Martin … (D)». Mismo dato en Liga1_2022 y Liga2_2023. La República 31-10-2022: «San Martín y Carlos Stein son los equipos que perdieron la categoría».
- Fuentes en el CSV: https://es.wikipedia.org/wiki/Liga1_2022_(Perú); https://es.wikipedia.org/wiki/Liga1_2023_(Perú); https://larepublica.pe/deportes/2022/10/30/liga-1-acumulado-2022-en-vivo-como-quedo-la-tabla-de-posiciones-como-se-define-al-campeon-del-futbol-peruano-y-quienes-clasifican-a-copa-libertadores-y-sudamericana-alianza-lima-sporting-cristal-fbc-melgar

**3. Carlos Stein · liga-1 2022 · descenso · fin_de_temporada · confianza alta**

- Hecho en el CSV: liga-1 → liga-2, sin fecha. Motivo: Terminó 19.º (último) de la tabla acumulada y descendió.
- Dato exacto y dónde lo leí: es.wikipedia Liga1_2023, «Ascensos y descensos»: «19° … FC Carlos Stein … (D)». La República 31-10-2022: «San Martín y Carlos Stein son los equipos que perdieron la categoría».
- Fuentes en el CSV: https://es.wikipedia.org/wiki/Liga1_2022_(Perú); https://es.wikipedia.org/wiki/Liga1_2023_(Perú); https://larepublica.pe/deportes/2022/10/30/liga-1-acumulado-2022-en-vivo-como-quedo-la-tabla-de-posiciones-como-se-define-al-campeon-del-futbol-peruano-y-quienes-clasifican-a-copa-libertadores-y-sudamericana-alianza-lima-sporting-cristal-fbc-melgar

**4. Cusco FC · liga-2 2022 · ascenso · fin_de_temporada · confianza alta**

- Hecho en el CSV: liga-2 → liga-1, sin fecha. Motivo: Campeón de la Liga 2 2022.
- Dato exacto y dónde lo leí: es.wikipedia Liga2_2023: «Ascendidos de la Liga2 2022: 1.° Cusco FC». Infobae 18-09-2022 («Cusco FC consiguió el ascenso y jugará la Liga 1 en 2023»): se coronó campeón de la Liga 2 2022 con una fecha por jugarse (17 ganados, 4 empates, 1 perdido). Futbolperuano 25-09-2022: «Cusco FC acabó la temporada como campeón, Unión Comercio irá por la revalidación y Sport Chavelines descendió».
- Fuentes en el CSV: https://es.wikipedia.org/wiki/Liga2_2023_(Perú); https://www.infobae.com/america/peru/2022/09/19/cusco-fc-consiguio-el-ascenso-y-jugara-la-liga-1-en-2023/; https://www.futbolperuano.com/liga-2/noticias/liga-2-asi-culmino-el-torneo-clausura-y-la-tabla-acumulada-de-la-segunda-division-368337

**5. Unión Comercio · liga-2 2022 · ascenso · fin_de_temporada · confianza alta**

- Hecho en el CSV: liga-2 → liga-1, fecha 2022-11-13. Motivo: Subcampeón de la Liga 2 2022; ganó la revalidación a Ayacucho FC (global 4-2).
- Dato exacto y dónde lo leí: RPP 13-11-2022: volvió a la Liga 1 tras tres años; «El resultado global quedó 4-2 a favor de Unión Comercio». es.wikipedia Liga1_2023: «Unión Comercio (Liga2 2022 Regular y Ganador Partidos de Revalidación 1D 2022) Asciende». Futbolperuano 25-09-2022: «Unión Comercio irá por la revalidación».
- Fuentes en el CSV: https://es.wikipedia.org/wiki/Liga1_2022_(Perú); https://rpp.pe/futbol/descentralizado/ayacucho-fc-vs-union-comercio-directo-transmision-vivo-minuto-minuto-revalidacion-liga1-noticia-1446331; https://www.futbolperuano.com/liga-2/noticias/liga-2-asi-culmino-el-torneo-clausura-y-la-tabla-acumulada-de-la-segunda-division-368337

**6. Sport Chavelines · liga-2 2022 · descenso · fin_de_temporada · confianza alta**

- Hecho en el CSV: liga-2 → fuera, sin fecha. Motivo: Terminó último (13.º) de la tabla acumulada y bajó a la Copa Perú 2023.
- Dato exacto y dónde lo leí: es.wikipedia Liga2_2022, «Descenso a Copa Perú»: «El equipo que ocupó el 13.° puesto de la Tabla acumulada descendió de categoría y disputó la Copa Perú 2023». es.wikipedia Liga2_2023: «Descendidos de la Liga2 2022: 13.° Sport Chavelines». Futbolperuano 25-09-2022: «Sport Chavelines descendió».
- Fuentes en el CSV: https://es.wikipedia.org/wiki/Liga2_2022_(Perú); https://es.wikipedia.org/wiki/Liga2_2023_(Perú); https://www.futbolperuano.com/liga-2/noticias/liga-2-asi-culmino-el-torneo-clausura-y-la-tabla-acumulada-de-la-segunda-division-368337

**7. Deportivo Garcilaso · liga-1 2023 · ingreso · antes_del_torneo · confianza alta**

- Hecho en el CSV: fuera → liga-1, fecha 2022-12-04. Motivo: Campeón de la Copa Perú 2022; ascendió a la Liga 1 por esa vía.
- Dato exacto y dónde lo leí: es.wikipedia Liga1_2023, «Ascensos y descensos»: «Deportivo Garcilaso (Copa Perú 2022 Cuadrangular Final … Último Campeón de Copa Perú en Ascender a Primera División) Asciende». Libero 04-12-2022: «Deportivo Garcilaso se consagró campeón de la Copa Perú y será nuevo club de Liga 1 2023» (goleó 5-1 a Atlético Bruces en la última fecha de la Finalísima). No es un cambio de identificación: no jugó la Liga 1 2022 (ver «Dudas y huecos»).
- Fuentes en el CSV: https://es.wikipedia.org/wiki/Liga1_2023_(Perú); https://libero.pe/futbol-peruano/liga-1/2022/12/04/deportivo-garcilaso-se-consagro-campeon-copa-peru-sera-nuevo-club-liga-1-2023-91663

**8. Comerciantes FC · liga-2 2023 · ingreso · antes_del_torneo · confianza media**

- Hecho en el CSV: fuera → liga-2, sin fecha. Motivo: Segundo de la Finalísima de la Copa Perú 2022; ascendió a la Liga 2.
- Dato exacto y dónde lo leí: es.wikipedia Liga2_2023, «Ascensos y descensos»: «Ascendido de la Copa Perú 2022: 2.° Comerciantes FC». Una sola fuente leída por mí (la prensa solo aparece en un extracto de búsqueda).
- Fuentes en el CSV: https://es.wikipedia.org/wiki/Liga2_2023_(Perú)

**9. Deportivo Binacional · liga-1 2023 · descenso · fin_de_temporada · confianza alta**

- Hecho en el CSV: liga-1 → liga-2, sin fecha. Motivo: Terminó 17.º de la tabla acumulada y descendió.
- Dato exacto y dónde lo leí: es.wikipedia Liga1_2024, «Ascensos y descensos»: «17° Deportivo Binacional». Futbolperuano 29-10-2023 (nota «Los tres equipos de la Liga 1 descendidos a la Liga 2»): Binacional quedó en la casilla 17 de la tabla acumulada. El club litigó después ese descenso (ver «Dudas y huecos»).
- Fuentes en el CSV: https://es.wikipedia.org/wiki/Liga1_2024_(Perú); https://www.futbolperuano.com/liga-1/noticias/los-tres-equipos-de-la-liga-1-descendidos-a-la-liga-2-431360

**10. Deportivo Municipal · liga-1 2023 · descenso · fin_de_temporada · confianza alta**

- Hecho en el CSV: liga-1 → liga-2, sin fecha. Motivo: Terminó 18.º de la tabla acumulada y descendió.
- Dato exacto y dónde lo leí: es.wikipedia Liga1_2024: «18° Deportivo Municipal». Futbolperuano 29-10-2023: lo cuenta entre «los tres equipos de la Liga 1 descendidos a la Liga 2».
- Fuentes en el CSV: https://es.wikipedia.org/wiki/Liga1_2024_(Perú); https://www.futbolperuano.com/liga-1/noticias/los-tres-equipos-de-la-liga-1-descendidos-a-la-liga-2-431360

**11. Academia Cantolao · liga-1 2023 · descenso · fin_de_temporada · confianza alta**

- Hecho en el CSV: liga-1 → liga-2, sin fecha. Motivo: Terminó 19.º (último) de la tabla acumulada y descendió.
- Dato exacto y dónde lo leí: es.wikipedia Liga1_2024: «19° Academia Cantolao». Futbolperuano 29-10-2023: Cantolao «el colero de la tabla acumulada de la Liga 1».
- Fuentes en el CSV: https://es.wikipedia.org/wiki/Liga1_2024_(Perú); https://www.futbolperuano.com/liga-1/noticias/los-tres-equipos-de-la-liga-1-descendidos-a-la-liga-2-431360

**12. Comerciantes Unidos · liga-2 2023 · ascenso · fin_de_temporada · confianza alta**

- Hecho en el CSV: liga-2 → liga-1, sin fecha. Motivo: Campeón de la Liga 2 2023.
- Dato exacto y dónde lo leí: RPP 14-09-2023: «Al ganarle al Unión Huaral, Comerciantes Unidos firmó su retorno a la Liga 1 para la temporada 2024». es.wikipedia Liga1_2024: «1.° Primero en la Fase Regular y campeón: Comerciantes Unidos».
- Fuentes en el CSV: https://es.wikipedia.org/wiki/Liga1_2024_(Perú); https://rpp.pe/futbol/descentralizado/liga-2-comerciantes-unidos-es-el-nuevo-campeon-y-jugara-en-primera-division-en-2024-noticia-1505645

**13. Los Chankas · liga-2 2023 · ascenso · fin_de_temporada · confianza alta**

- Hecho en el CSV: liga-2 → liga-1, fecha 2023-10-27. Motivo: Ganó los play-offs de ascenso de la Liga 2 2023 (final ante Alianza Universidad, 3-2 en penales).
- Dato exacto y dónde lo leí: La República 28-10-2023: «Los Chankas vencieron en tanda de penales a Alianza Universidad y jugarán la Liga 1 2024» (ida 3-1 a favor de Alianza Universidad, penales 3-2). es.wikipedia Liga2_2023, «Final»: vuelta 27-10-2023, resultado penal 3-2.
- Fuentes en el CSV: https://es.wikipedia.org/wiki/Liga2_2023_(Perú); https://larepublica.pe/deportes/2023/10/28/apurimac-tendra-futbol-de-primera-los-chankas-vencen-a-alianza-universidad-y-ascienden-a-la-liga-1-juan-carlos-bazalar-luis-ramos-andahuaylas-lionard-pajoy-2148579

**14. Alfonso Ugarte · liga-2 2023 · descalificacion · a_mitad_de_torneo · confianza alta**

- Hecho en el CSV: liga-2 → fuera, fecha 2023-09-14. Motivo: La Comisión Disciplinaria de la FPF determinó su descenso por dos walkovers (ante Unión Huaral y Carlos Stein) y le dio por perdidos los partidos restantes.
- Dato exacto y dónde lo leí: RPP 15-09-2023: con fecha 14 de setiembre de 2023 la Comisión Disciplinaria determinó el descenso administrativo de Alfonso Ugarte; dos walkovers: ante Unión Huaral (fecha 20) y ante Carlos Stein (fecha 23, partido del 5-09-2023); «sancionar al club Alfonso Ugarte con su declaración como perdedor, con marcador de cero (0) a tres (3)» en todos los partidos pendientes; multa de 50 UIT e impedimento de volver a la Liga 2 durante tres años. es.wikipedia Liga2_2024: «Descendido de la Liga2 2023: Des. Descalificado — Alfonso Ugarte». Ajuste de tabla del proyecto: competiciones_ajustes_tabla.csv (el 1-1 con Ayacucho cuenta 0-3).
- Fuentes en el CSV: https://rpp.pe/futbol/segunda-division/liga-2-2023-alfonso-ugarte-descendio-administrativamente-por-sumar-dos-walkover-noticia-1505784; https://es.wikipedia.org/wiki/Liga2_2024_(Perú)

**15. ADA Jaén · liga-2 2024 · ingreso · antes_del_torneo · confianza media**

- Hecho en el CSV: fuera → liga-2, sin fecha. Motivo: Ascendió de la Copa Perú 2023 (campeón de la etapa nacional).
- Dato exacto y dónde lo leí: es.wikipedia Liga2_2024, «Ascensos y descensos»: «Ascendidos de la Copa Perú 2023: campeón — ADA». Extracto de búsqueda: ADA Jaén ganó 3-1 a FC San Marcos la final del 26-11-2023; los cuatro mejores de la etapa nacional suben a la Liga 2. Páginas de prensa no abiertas.
- Fuentes en el CSV: https://es.wikipedia.org/wiki/Liga2_2024_(Perú); https://en.wikipedia.org/wiki/2024_Liga_2_(Peru)

**16. FC San Marcos · liga-2 2024 · ingreso · antes_del_torneo · confianza media**

- Hecho en el CSV: fuera → liga-2, sin fecha. Motivo: Ascendió de la Copa Perú 2023 (subcampeón de la etapa nacional).
- Dato exacto y dónde lo leí: es.wikipedia Liga2_2024, «Ascensos y descensos»: «Ascendidos de la Copa Perú 2023: subcampeón — FC San Marcos». Extracto de búsqueda: ADA Jaén ganó 3-1 a FC San Marcos la final del 26-11-2023; los cuatro mejores de la etapa nacional suben a la Liga 2. Páginas de prensa no abiertas.
- Fuentes en el CSV: https://es.wikipedia.org/wiki/Liga2_2024_(Perú); https://en.wikipedia.org/wiki/2024_Liga_2_(Peru)

**17. Juan Pablo II College · liga-2 2024 · ingreso · antes_del_torneo · confianza media**

- Hecho en el CSV: fuera → liga-2, sin fecha. Motivo: Ascendió de la Copa Perú 2023 (semifinalista de la etapa nacional).
- Dato exacto y dónde lo leí: es.wikipedia Liga2_2024, «Ascensos y descensos»: «Ascendidos de la Copa Perú 2023: semifinalista — Juan Pablo II College». Extracto de búsqueda: ADA Jaén ganó 3-1 a FC San Marcos la final del 26-11-2023; los cuatro mejores de la etapa nacional suben a la Liga 2. Páginas de prensa no abiertas.
- Fuentes en el CSV: https://es.wikipedia.org/wiki/Liga2_2024_(Perú); https://en.wikipedia.org/wiki/2024_Liga_2_(Peru)

**18. UCV Moquegua · liga-2 2024 · ingreso · antes_del_torneo · confianza media**

- Hecho en el CSV: fuera → liga-2, sin fecha. Motivo: Ascendió de la Copa Perú 2023 (semifinalista de la etapa nacional).
- Dato exacto y dónde lo leí: es.wikipedia Liga2_2024, «Ascensos y descensos»: «Ascendidos de la Copa Perú 2023: semifinalista — UCV Moquegua». Extracto de búsqueda: ADA Jaén ganó 3-1 a FC San Marcos la final del 26-11-2023; los cuatro mejores de la etapa nacional suben a la Liga 2. Páginas de prensa no abiertas.
- Fuentes en el CSV: https://es.wikipedia.org/wiki/Liga2_2024_(Perú); https://en.wikipedia.org/wiki/2024_Liga_2_(Peru)

**19. Juan Aurich · liga-2 2024 · descenso_administrativo · antes_del_torneo · confianza alta**

- Hecho en el CSV: liga-2 → liga-3, fecha 2024-04-09. Motivo: El Tribunal de Licencias de la FPF le denegó la Licencia B para la Liga 2 2024; perdió la categoría y no jugó el torneo.
- Dato exacto y dónde lo leí: RPP 09-04-2024: «Denegar la Licencia B al Club Juan Aurich S.A.» para la Liga 2 2024; no participará. es.wikipedia Liga2_2024, Zona Norte, nota JUA: «la FPF comunicó que Juan Aurich no cumplió con los requisitos necesarios para su participación en la Liga 2 2024… no formará parte de la misma»; «al descender administrativamente, al inicio del torneo, no fueron considerados en la tabla». es.wikipedia Liga3_2025: figura entre los «Descendidos de la Liga2 2024 — Des. Descalificado — Juan Aurich» y juega el Grupo 1 de la Liga 3 2025. Convención de `temporada`: ver nota en el informe.
- Fuentes en el CSV: https://rpp.pe/futbol/descentralizado/juan-aurich-le-deniegan-licencia-b-y-no-jugara-en-liga-2024-noticia-1546612; https://es.wikipedia.org/wiki/Liga2_2024_(Perú); https://es.wikipedia.org/wiki/Liga3_2025_(Perú)

**20. Unión Huaral · liga-2 2024 · descenso_administrativo · antes_del_torneo · confianza alta**

- Hecho en el CSV: liga-2 → liga-3, fecha 2024-04-11. Motivo: El Tribunal de Licencias de la FPF declaró infundada su apelación y confirmó la negativa de la Licencia B; no jugó la Liga 2 2024.
- Dato exacto y dónde lo leí: Depor 11-04-2024: el Tribunal de Licencias declaró infundado el recurso de apelación de Unión Huaral y confirmó la negativa de la Licencia B; según la LFP el club «no cumplió con los requisitos necesarios para su participación en la Liga 2 2024 y, por ende, no formará parte de la misma»; su única derrota oficial, un 3-0 por walkover ante San Marcos en la primera fecha, solo queda en las estadísticas. es.wikipedia Liga2_2024, Zona Norte, nota HUA (mismo texto). Juega el Grupo 2 de la Liga 3 2025.
- Fuentes en el CSV: https://depor.com/futbol-peruano/segunda-division/union-huaral-no-recibio-licencia-b-y-no-jugara-la-liga-2-descendiendo-al-igual-que-juan-aurich-deportes-noticia/; https://es.wikipedia.org/wiki/Liga2_2024_(Perú); https://es.wikipedia.org/wiki/Liga3_2025_(Perú)

**21. Deportivo Municipal · liga-2 2024 · licencia_revocada · a_mitad_de_torneo · confianza alta**

- Hecho en el CSV: liga-2 → liga-3, sin fecha. Motivo: El Tribunal de Licencias de la FPF le revocó la Licencia A para la Liga 2 2024 por deudas vencidas; jugó la Liga 3 en 2025.
- Dato exacto y dónde lo leí: Infobae 20-10-2024: la resolución N.° 157-CL-FPF-2024 dispone «Revocar la Licencia A al Club Centro Deportivo Municipal para su participación en el Campeonato 2024 Liga 2» por incumplir el art. 86 del Reglamento (deudas vencidas de ejercicios anteriores); el club apeló el 12-10-2024 y la Comisión ratificó; durante el torneo había recibido hasta tres suspensiones parciales de licencia, que le costaron hasta 11 partidos por 3-0. en.wikipedia 2025_Liga_3: «in October 2024, Deportivo Municipal suffered revocation of its Liga 2 license and was relegated to the Liga 3». es.wikipedia Liga2_2025: «Descendido de la Liga2 2024: Des. Descalificado — Deportivo Municipal». La fecha exacta de la resolución no consta; la nota es del 20-10-2024.
- Fuentes en el CSV: https://www.infobae.com/peru/deportes/2024/10/20/deportivo-municipal-intensifica-su-crisis-club-edil-descendio-a-liga-3-tras-nueva-sancion-de-la-fpf/; https://es.wikipedia.org/wiki/Liga2_2025_(Perú); https://en.wikipedia.org/wiki/2025_Liga_3_(Peru)

**22. Carlos Stein · liga-2 2024 · descenso · fin_de_temporada · confianza alta**

- Hecho en el CSV: liga-2 → liga-3, sin fecha. Motivo: Terminó último del Grupo Descenso de la Liga 2 2024.
- Dato exacto y dónde lo leí: Ovación 02-09-2024: «Se veía venir y hoy se concretó el descenso» (perdió 6-1 en Moquegua ante UCV Moquegua en el Grupo Descenso). es.wikipedia Liga2_2025: «Descendido de la Liga2 2024: GD. Último del Grupo Descenso — Carlos Stein».
- Fuentes en el CSV: https://ovacion.pe/noticias/liga-2/carlos-stein-fue-goleado-moquegua-descendio-liga-3; https://es.wikipedia.org/wiki/Liga2_2025_(Perú)

**23. Alianza Universidad · liga-2 2024 · ascenso · fin_de_temporada · confianza alta**

- Hecho en el CSV: liga-2 → liga-1, fecha 2024-10-20. Motivo: Campeón de la Liga 2 2024 (final 1-0 ante Juan Pablo II College).
- Dato exacto y dónde lo leí: Infobae 13-10-2024: Juan Pablo II y Alianza Universidad «jugarán la Liga 1 2025» tras superar las semifinales; la final fue a partido único el 20-10-2024. es.wikipedia Liga2_2024, «Final»: Alianza Universidad 1-0 Juan Pablo II College (20-10).
- Fuentes en el CSV: https://es.wikipedia.org/wiki/Liga2_2024_(Perú); https://www.infobae.com/peru/deportes/2024/10/13/juan-pablo-ii-y-alianza-universidad-jugaran-la-liga-1-2025-el-club-de-agustin-lozano-y-otro-que-regresa-despues-de-4-anos-son-los-nuevos-inquilinos-de-primera-division/; https://es.wikipedia.org/wiki/Liga1_2025_(Perú)

**24. Juan Pablo II College · liga-2 2024 · ascenso · fin_de_temporada · confianza alta**

- Hecho en el CSV: liga-2 → liga-1, fecha 2024-10-20. Motivo: Subcampeón de la Liga 2 2024; ambos finalistas ascendían.
- Dato exacto y dónde lo leí: Infobae 13-10-2024 (ver fila anterior); es.wikipedia Liga2_2024: «Ambos finalistas ascenderán a la Liga1 2025»; es.wikipedia Liga1_2025: «Ascendidos de la Liga2 2024: 2.° Juan Pablo II College».
- Fuentes en el CSV: https://es.wikipedia.org/wiki/Liga2_2024_(Perú); https://www.infobae.com/peru/deportes/2024/10/13/juan-pablo-ii-y-alianza-universidad-jugaran-la-liga-1-2025-el-club-de-agustin-lozano-y-otro-que-regresa-despues-de-4-anos-son-los-nuevos-inquilinos-de-primera-division/; https://es.wikipedia.org/wiki/Liga1_2025_(Perú)

**25. Carlos A. Mannucci · liga-1 2024 · descenso · fin_de_temporada · confianza alta**

- Hecho en el CSV: liga-1 → liga-2, sin fecha. Motivo: Terminó 16.º de la tabla acumulada y descendió.
- Dato exacto y dónde lo leí: ESPN 02-11-2024: «Trujillo se quedó sin Liga 1: Mannucci y César Vallejo se fueron al descenso»; UTC, Vallejo y Mannucci tenían 30 puntos (diferencia de gol −18, −19, −30). es.wikipedia Liga1_2025: «16.º Carlos A. Mannucci».
- Fuentes en el CSV: https://www.espn.com.pe/futbol/peru/nota/_/id/14394399/trujillo-se-quedo-sin-liga-1-mannucci-y-cesar-vallejo-se-fueron-al-descenso; https://es.wikipedia.org/wiki/Liga1_2025_(Perú)

**26. Universidad César Vallejo · liga-1 2024 · descenso · fin_de_temporada · confianza alta**

- Hecho en el CSV: liga-1 → liga-2, sin fecha. Motivo: Terminó 17.º de la tabla acumulada y descendió.
- Dato exacto y dónde lo leí: ESPN 02-11-2024 (ver fila anterior). es.wikipedia Liga1_2025: «17.º Universidad César Vallejo».
- Fuentes en el CSV: https://www.espn.com.pe/futbol/peru/nota/_/id/14394399/trujillo-se-quedo-sin-liga-1-mannucci-y-cesar-vallejo-se-fueron-al-descenso; https://es.wikipedia.org/wiki/Liga1_2025_(Perú)

**27. Unión Comercio · liga-1 2024 · descenso · fin_de_temporada · confianza alta**

- Hecho en el CSV: liga-1 → liga-2, sin fecha. Motivo: Terminó 18.º (último) de la tabla acumulada y descendió.
- Dato exacto y dónde lo leí: ESPN 27-09-2024: «Unión Comercio descendió a Liga2 tras perder ante Sport Boys», «dejándolo con 14 puntos en el último lugar»; primer descendido del año. es.wikipedia Liga1_2025: «18.º Unión Comercio».
- Fuentes en el CSV: https://espndeportes.espn.com/futbol/peru/nota/_/id/14231257/union-comercio-descendio-a-liga2-tras-perder-ante-sport-boys; https://es.wikipedia.org/wiki/Liga1_2025_(Perú)

**28. Ayacucho FC · liga-1 2025 · reposicion · antes_del_torneo · confianza alta**

- Hecho en el CSV: liga-2 → liga-1, fecha 2024-11-28. Motivo: Repuesto en la Liga 1 2025 por una sentencia judicial; había descendido tras la revalidación de 2022.
- Dato exacto y dónde lo leí: La República 26-11-2024: la FPF acepta el fallo judicial y ejecuta la reincorporación de Ayacucho FC a la Liga 1 2025 (sentencia del Tercer Juzgado de la Corte Superior de Ayacucho que ordena actualizar la tabla de 2022), aunque apelará; la ejecución se hace, según RPP citado por la nota, «para no incurrir en desacato judicial». es.wikipedia Liga1_2025, «Restitución de Ayacucho FC»: sentencia el 30-10-2024 y «el 28 de noviembre de 2024, mediante un comunicado de la cuenta oficial del club, se notificó su vuelta a la Liga1 en la temporada 2025 tras quedar en un acuerdo». en.wikipedia: «Ayacucho and Binacional were both reinstated … after winning judicial cases».
- Fuentes en el CSV: https://es.wikipedia.org/wiki/Liga1_2025_(Perú); https://larepublica.pe/deportes/2024/11/25/fpf-acepta-fallo-judicial-y-confirma-incorporacion-de-ayacucho-fc-a-la-liga-1-2025-pero-apelara-sentencia-2308725; https://en.wikipedia.org/wiki/2025_Liga_1_(Peru)

**29. Deportivo Binacional · liga-1 2025 · reposicion · antes_del_torneo · confianza alta**

- Hecho en el CSV: liga-2 → liga-1, sin fecha. Motivo: Repuesto en la Liga 1 2025 por una medida cautelar de un juzgado civil de Puno; había descendido en 2023.
- Dato exacto y dónde lo leí: Futbolperuano 27-12-2024 («Binacional regresa a la Liga 1: Justicia concede medida cautelar innovativa al Poderoso del Sur»): el Tercer Juzgado Civil de Puno concedió la medida y ordena a la FPF reincorporarlo a la Liga 1 2025; debe «reponga[r] el estado de cosas hasta al momento anterior a la violación de sus derechos constitucionales», ejecutando las Res. 003-TL-FPF-2023 y 004-TL-FPF-2023 sobre las sanciones a Sport Boys. es.wikipedia Liga1_2025, «Restitución de Deportivo Binacional»: «se confirmó su vuelta a Primera División para la temporada 2025». La fecha exacta de la cautelar no consta (la nota es del 27-12-2024).
- Fuentes en el CSV: https://www.futbolperuano.com/liga-1/noticias/binacional-regresa-a-la-liga-1-justicia-concede-medida-cautelar-innovativa-al-poderoso-del-sur-499534; https://es.wikipedia.org/wiki/Liga1_2025_(Perú); https://en.wikipedia.org/wiki/2025_Liga_1_(Peru)

**30. Deportivo Binacional · liga-1 2025 · expulsion · a_mitad_de_torneo · confianza alta**

- Hecho en el CSV: liga-1 → liga-2, fecha 2025-08-19. Motivo: La FPF lo excluyó de la Liga 1 2025 tras revocarse la medida cautelar que lo mantenía; se anularon sus partidos del Clausura.
- Dato exacto y dónde lo leí: La República 19/20-08-2025: comunicado de la Junta Directiva de la FPF: «el club Binacional queda definitivamente excluido de la Liga 1 2025 y el Torneo Juvenil sub-18 2025»; la Sala Civil de la Corte Superior de Puno declaró improcedente el amparo y revocó la cautelar. ESPN 19-08-2025: quedan anulados todos los partidos de Binacional hasta la sexta fecha del Clausura, incluidos los goles; rivales afectados: UTC, Cusco FC, Alianza Atlético, Juan Pablo II y Sporting Cristal. Ovación 19-08-2025: numeral 10.4 del reglamento: «todos los partidos que el Club haya disputado hasta la fecha de su retiro serán declarados anulados». es.wikipedia Torneo_Clausura_2025: cinco partidos marcados «Anulado» (F2 25-jul Binacional–UTC; F3 31-jul Cusco FC–Binacional; F4 6-ago Binacional–Alianza Atlético; F5 10-ago Juan Pablo II–Binacional; F6 16-ago Binacional–Sporting Cristal). Wikipedia lo clasifica como «descalificado»; aquí se usa `expulsion` porque lo saca el organizador (FPF). Destino liga-2: Liga 2 2026 (ver fila de Binacional 2026).
- Fuentes en el CSV: https://larepublica.pe/deportes/2025/08/19/fpf-confirmo-descenso-de-binacional-de-la-liga-1-con-lapidario-comunicado-definitivamente-excluido-332443; https://espndeportes.espn.com/futbol/peru/nota/_/id/15567253/binacional-fue-desafectado-de-la-liga-1-de-peru-torneo-clausura; https://ovacion.pe/noticias/liga1-te-apuesto-2025/poder-judicial-dejo-sin-efecto-medida-cautelar-binacional-podria; https://es.wikipedia.org/wiki/Liga1_2025_(Perú); https://es.wikipedia.org/wiki/Torneo_Clausura_2025_(Perú); https://en.wikipedia.org/wiki/2025_Liga_1_(Peru)

**31. Ayacucho FC · liga-1 2025 · descenso · fin_de_temporada · confianza alta**

- Hecho en el CSV: liga-1 → liga-2, fecha 2025-11-23. Motivo: Terminó 17.º de la tabla acumulada y descendió.
- Dato exacto y dónde lo leí: La República 23-11-2025: Ayacucho FC descendió tras perder 2-1 ante Cienciano (23-nov-2025); la nota dice que sus descensos «se suman a los descensos de Alianza Universidad y Binacional». es.wikipedia Liga1_2026: «17.º Ayacucho FC».
- Fuentes en el CSV: https://larepublica.pe/futbol-peruano/2025/11/23/descenso-en-liga-1-2025-peru-resultados-en-vivo-y-ultimos-partidos-de-los-clubes-que-luchan-la-permanencia-en-el-torneo-clausura-1260032; https://es.wikipedia.org/wiki/Liga1_2026_(Perú)

**32. Alianza Universidad · liga-1 2025 · descenso · fin_de_temporada · confianza alta**

- Hecho en el CSV: liga-1 → liga-2, fecha 2025-11-08. Motivo: Terminó 18.º de la tabla acumulada y descendió.
- Dato exacto y dónde lo leí: Infobae 08/10-11-2025: Alianza Universidad descendió a Segunda División (perdió 3-1 ante Atlético Grau el 8-nov-2025, sin posibilidad matemática de salvarse); cita: «El equipo ‘azulgrana’ disputará la próxima temporada en la Liga 2». es.wikipedia Liga1_2026: «18.º Alianza Universidad».
- Fuentes en el CSV: https://www.infobae.com/peru/deportes/2025/11/08/alianza-universidad-descendio-de-la-liga-1-2025-juan-pablo-ii-gano-y-sentencio-al-equipo-de-roberto-mosquera-a-falta-de-dos-fechas/; https://es.wikipedia.org/wiki/Liga1_2026_(Perú)

**33. FC Cajamarca · liga-2 2025 · ascenso · fin_de_temporada · confianza alta**

- Hecho en el CSV: liga-2 → liga-1, fecha 2025-11-02. Motivo: Campeón de la Liga 2 2025 (final ante Deportivo Moquegua, global 3-2).
- Dato exacto y dónde lo leí: Depor 02-11-2025: «La Liga 1 tiene nuevo inquilino: FC Cajamarca venció a CD Moquegua y es campeón de Liga 2» (2-0 en la vuelta, global 3-2). es.wikipedia Liga1_2026: «Campeón: FC Cajamarca».
- Fuentes en el CSV: https://depor.com/futbol-peruano/segunda-division/fc-cajamarca-jugara-liga-1-2026-y-es-campeon-de-liga-2-derroto-a-cd-moquegua-noticia/; https://es.wikipedia.org/wiki/Liga1_2026_(Perú)

**34. Deportivo Moquegua · liga-2 2025 · ascenso · fin_de_temporada · confianza alta**

- Hecho en el CSV: liga-2 → liga-1, fecha 2025-11-16. Motivo: Ganó el partido por el subcampeonato de la Liga 2 2025 (3-2 a Universidad César Vallejo, global 4-2).
- Dato exacto y dónde lo leí: La República 17-11-2025: «El equipo local gana este repechaje y asciende a la Liga 1 2026» (3-2 el 16-nov-2025). es.wikipedia Liga1_2026: «Sub.: Ganador del partido por el subcampeonato — Deportivo Moquegua». Nombre anterior: UCV Moquegua (cambió el 19-12-2024).
- Fuentes en el CSV: https://larepublica.pe/futbol-peruano/2025/11/15/ucv-moquegua-vs-cesar-vallejo-en-vivo-por-la-final-repechaje-de-liga-2-peru-via-atv-802230; https://es.wikipedia.org/wiki/Liga1_2026_(Perú)

**35. Bentín Tacna Heroica · liga-2 2025 · ingreso · antes_del_torneo · confianza media**

- Hecho en el CSV: fuera → liga-2, fecha 2024-12-22. Motivo: Campeón de la Copa Perú 2024; ascendió a la Liga 2.
- Dato exacto y dónde lo leí: es.wikipedia Liga2_2025, «Ascensos y descensos»: «Ascendidos de la Copa Perú 2024: Campeón — Bentín Tacna Heroica». Extracto de búsqueda: final del 22-12-2024 en Villa El Salvador, 1-1 y 4-3 en penales ante FC Cajamarca. Prensa no abierta.
- Fuentes en el CSV: https://es.wikipedia.org/wiki/Liga2_2025_(Perú)

**36. FC Cajamarca · liga-2 2025 · ingreso · antes_del_torneo · confianza media**

- Hecho en el CSV: fuera → liga-2, fecha 2024-12-22. Motivo: Subcampeón de la Copa Perú 2024; ascendió a la Liga 2.
- Dato exacto y dónde lo leí: es.wikipedia Liga2_2025: «Ascendidos de la Copa Perú 2024: Subcampeón — FC Cajamarca». Extracto de búsqueda: finalistas ya clasificados antes de la final. Prensa no abierta.
- Fuentes en el CSV: https://es.wikipedia.org/wiki/Liga2_2025_(Perú)

**37. Deportivo Coopsol · liga-2 2025 · descenso · fin_de_temporada · confianza alta**

- Hecho en el CSV: liga-2 → liga-3, fecha 2025-09-20. Motivo: Terminó último del Grupo Descenso de la Liga 2 2025.
- Dato exacto y dónde lo leí: Futbolperuano 20-09-2025: «El Submarino Amarillo tocó fondo: Deportivo Coopsol descendió a la Liga 3» (perdió 1-0 ante Pirata FC; «quedó anclado en el último lugar del Grupo Descenso con nueve puntos»). es.wikipedia Liga2_2026: «Descendido de la Liga2 2025: GD. Último del Grupo Descenso — Deportivo Coopsol».
- Fuentes en el CSV: https://www.futbolperuano.com/liga-2/noticias/deportivo-coopsol-descendio-a-la-liga-3-537130; https://es.wikipedia.org/wiki/Liga2_2026_(Perú)

**38. Sport Huancayo B · liga-3 2025 · ascenso · fin_de_temporada · confianza alta**

- Hecho en el CSV: liga-3 → liga-2, fecha 2025-11-08. Motivo: Campeón de la Liga 3 2025 (final ante Estudiantil CNI, global 3-2).
- Dato exacto y dónde lo leí: ESPN 08-11-2025: «El filial de Sport Huancayo logró su ascenso directo a la Liga 2 2026» (ida 2-1, vuelta 1-1 ante Estudiantil CNI). es.wikipedia Liga2_2026: «Ascendidos de la Liga3 2025: Cam. Sport Huancayo B». Nota: en en.wikipedia aparece como «Sport Huancayo II».
- Fuentes en el CSV: https://espndeportes.espn.com/futbol/peru/nota/_/id/15878433/estudiantil-cni-vs-sport-huancayo-ii-final-liga-3-de-peru-equipo-fecha-hora-y-tv-en-vivo; https://es.wikipedia.org/wiki/Liga2_2026_(Perú)

**39. Estudiantil CNI · liga-3 2025 · ascenso · fin_de_temporada · confianza alta**

- Hecho en el CSV: liga-3 → liga-2, fecha 2025-11-30. Motivo: Subcampeón de la Liga 3 2025; ganó el play-off de ascenso al subcampeón de la Copa Perú 2025 (ANBA Perú, 4-2 en penales).
- Dato exacto y dónde lo leí: La República 30-11-2025: global 3-3 y CNI ganó la tanda de penales 4-2; «Con este triunfo, Estudiantil CNI jugará por primera vez en segunda división». es.wikipedia Liga2_2026: «PO — Ganador del play-off de ascenso ante el subcampeón de la Copa Perú 2025 — Estudiantil CNI».
- Fuentes en el CSV: https://larepublica.pe/deportes/2025/11/30/fc-anba-vs-estudiantil-cni-en-vivo-final-de-repechaje-vuelta-por-el-ascenso-a-la-liga-2-2026-youtube-fpf-dyj-sports-2287830; https://es.wikipedia.org/wiki/Liga2_2026_(Perú)

**40. Unión Minas · liga-2 2026 · ingreso · antes_del_torneo · confianza alta**

- Hecho en el CSV: fuera → liga-2, sin fecha. Motivo: Campeón de la Copa Perú 2025 (final ante ANBA Perú, 5-4 en penales); ascendió a la Liga 2.
- Dato exacto y dónde lo leí: La República (17-11-2025): «Unión Minas derrotó 5-4 por penales a FC Anba y ascendió a la Liga 2». es.wikipedia Liga2_2026: «Ascendido de la Copa Perú 2025: Cam. Unión Minas».
- Fuentes en el CSV: https://larepublica.pe/futbol-peruano/2025/11/15/union-minas-vs-anba-en-vivo-por-la-final-de-copa-peru-2025-via-youtube-fpf-y-dyj-sports-1254480; https://es.wikipedia.org/wiki/Liga2_2026_(Perú)

**41. Rauker FC · liga-3 2025 · descalificacion · a_mitad_de_torneo · confianza alta**

- Hecho en el CSV: liga-3 → fuera, sin fecha. Motivo: Perdió la categoría por acumular walkovers (fechas 2, 3 y 4); la Comisión Disciplinaria le dio por perdidos 3-0 los partidos restantes y lo envió a la Copa Perú.
- Dato exacto y dónde lo leí: Futbolperuano 07-06-2025: la Comisión Disciplinaria de la FPF sanciona a Rauker FC (Club Rauker FC Callería 2022) «con el descenso a la categoría inferior inmediata», pérdida de sus partidos restantes desde la Fecha 04 (3-0 a favor de los rivales) y multa de 20 UITC (arts. 124.1 y 125 del reglamento de la Liga 3 Joma 2025). Futbolperuano 15-05-2025: tres walkovers (fecha 2 ante Nuevo San Cristóbal, fecha 3 ante UDA, fecha 4 ante Sport Huancayo el 15-may con ocho jugadores). es.wikipedia Liga3_2025, nota RAU: «descalificado con la pérdida de categoría tras haber acumulado dos walkovers (Fechas 2 y 3)… reglamentariamente este perdió la categoría en el segundo w.o.». La fecha de la resolución no consta (la nota es del 7-jun-2025).
- Fuentes en el CSV: https://www.futbolperuano.com/liga-3/noticias/se-confirma-el-primer-descenso-de-la-liga-3-522378; https://www.futbolperuano.com/liga-3/noticias/rauker-fc-acumula-tres-walk-over-en-la-liga-3-y-lo-siguen-programando-519357; https://www.futbolperuano.com/liga-3/noticias/los-equipso-descendidos-de-la-liga-3-529805; https://es.wikipedia.org/wiki/Liga3_2025_(Perú); https://en.wikipedia.org/wiki/2025_Liga_3_(Peru)

**42. Diablos Rojos · liga-3 2025 · descenso_administrativo · fin_de_temporada · confianza media**

- Hecho en el CSV: liga-3 → fuera, sin fecha. Motivo: Terminó último del Grupo 4 de la fase regional; además acumuló walkovers (multa de 20 UIT y tres años fuera de toda competición oficial).
- Dato exacto y dónde lo leí: Futbolperuano 04-08-2025: tercer walkover de la temporada, ante FBC Melgar (3-0, última fecha del 3-ago); multa de 20 UIT; queda fuera de toda competición oficial por 3 años; el club ya estaba descendido antes de ese partido. Futbolperuano 03-08-2025: perdió la categoría por su segundo Walk Over, al no presentarse ante Melgar en la última fecha. es.wikipedia Liga3_2025, nota DIA: «descalificado con la pérdida de categoría tras haber acumulado dos walkovers (Fechas 1 y 18)». El conteo de walkovers (2 o 3) difiere entre fuentes; jugó sus 16 partidos (competiciones_huecos.csv), por eso no se marca como salida a mitad de torneo.
- Fuentes en el CSV: https://www.futbolperuano.com/liga-3/noticias/liga-3-diablos-rojos-sufre-dura-sancion-por-parte-de-la-federacion-peruana-de-futbol-tras-su-tercer-walk-over-de-la-temporada-529941; https://www.futbolperuano.com/liga-3/noticias/los-equipso-descendidos-de-la-liga-3-529805; https://es.wikipedia.org/wiki/Liga3_2025_(Perú)

**43. Sport Bolognesi · liga-3 2025 · descenso · fin_de_temporada · confianza media**

- Hecho en el CSV: liga-3 → fuera, sin fecha. Motivo: Terminó 9.º (último) del Grupo 1 de la fase regional.
- Dato exacto y dónde lo leí: es.wikipedia Liga3_2026: «Descendidos de la Liga3 2025: 9.º G1 — Sport Bolognesi». en.wikipedia 2026_Liga_3: «Sport Bolognesi (Group 1 - 9th)». es.wikipedia Liga3_2025, Grupo 1: orden …, STE, SBO (SBO último, estado D). Nota: una primera lista de descendidos (Futbolperuano 03-08-2025) traía a Carlos Stein como último del Grupo 1; un reclamo posterior (27-09-2025, competiciones_ajustes_tabla.csv) cambió el orden. No abrí la nota del 27-09-2025.
- Fuentes en el CSV: https://es.wikipedia.org/wiki/Liga3_2026_(Perú); https://en.wikipedia.org/wiki/2026_Liga_3_(Peru); https://es.wikipedia.org/wiki/Liga3_2025_(Perú)

**44. Juventud Santo Domingo · liga-3 2025 · descenso · fin_de_temporada · confianza alta**

- Hecho en el CSV: liga-3 → fuera, sin fecha. Motivo: Terminó último (10.º) del Grupo 2 de la fase regional.
- Dato exacto y dónde lo leí: Futbolperuano 03-08-2025 (nota «Los equipos descendidos de la Liga 3»): Juventud Santo Domingo de Nasca terminó último de su grupo y perdió la categoría tras caer 2-1 ante Amazon Callao en la última fecha. Ovación 12-05-2026: el club había descendido en la temporada anterior tras quedar último del Grupo B. es.wikipedia Liga3_2025, nota MUN: «Originalmente el descendido del Grupo 2 era Juventud Santo Domingo». Fue repuesto para 2026 (fila siguiente en el tiempo).
- Fuentes en el CSV: https://www.futbolperuano.com/liga-3/noticias/los-equipso-descendidos-de-la-liga-3-529805; https://ovacion.pe/noticias/liga-3/juventud-santo-domingo-vuelve-liga-3; https://es.wikipedia.org/wiki/Liga3_2025_(Perú)

**45. Deportivo Municipal · liga-3 2026 · descalificacion · antes_del_torneo · confianza alta**

- Hecho en el CSV: liga-3 → fuera, fecha 2026-03-26. Motivo: La Comisión Disciplinaria de la LINFA lo descalificó de la Liga 3 2026 por deudas; rechazada su apelación, perdió su plaza y bajó a la Copa Perú.
- Dato exacto y dónde lo leí: Andina 26-03-2026: «Deportivo Municipal fue descalificado de Liga 3, pero el club ya presentó apelación» (Comisión Disciplinaria de la LINFA; motivo: deudas; Liga 3 2026). Exitosa 09-05-2026 («Deportivo Municipal jugará la Copa Perú: LINFA rechazó apelación de ediles y pierden su lugar en la Liga 3»): la LINFA rechazó la apelación y el club no participa en la tercera división. es.wikipedia Liga3_2025, nota MUN: el 7-05-2026 la LINFA sancionó a Municipal con la pérdida de categoría por deuda y Juventud Santo Domingo ocupó su plaza. `temporada` = 2026 (edición de la que se le impide participar); jugó la Liga 3 2025 y terminó 8.º del Grupo 2.
- Fuentes en el CSV: https://andina.pe/agencia/noticia-deportivo-municipal-fue-descalificado-liga-3-pero-club-ya-presento-apelacion-1068644.aspx; https://www.exitosanoticias.pe/deportes/deportivo-municipal-jugara-copa-peru-linfa-rechazo-apelacion-ediles-pierden-su-lugar-liga-3-n175377; https://es.wikipedia.org/wiki/Liga3_2025_(Perú); https://en.wikipedia.org/wiki/2026_Liga_3_(Peru)

**46. Juventud Santo Domingo · liga-3 2026 · reposicion · antes_del_torneo · confianza alta**

- Hecho en el CSV: fuera → liga-3, sin fecha. Motivo: Repuesto en la Liga 3 2026 (Res. 003-2026-CA-LINFA) en la plaza que dejó Deportivo Municipal.
- Dato exacto y dónde lo leí: Ovación 12-05-2026: «Juventud Santo Domingo vuelve a la Liga 3», Resolución N.° 003-2026-CA-LINFA; «ocupará el lugar dejado por Deportivo Municipal, club que quedó fuera de la competencia». en.wikipedia 2026_Liga_3: «LINFA decided to reinstate Juventud Santo Domingo to Liga 3 through Resolution No. 003-2026-CA-LINFA, despite the club having been relegated the previous season».
- Fuentes en el CSV: https://ovacion.pe/noticias/liga-3/juventud-santo-domingo-vuelve-liga-3; https://es.wikipedia.org/wiki/Liga3_2025_(Perú); https://en.wikipedia.org/wiki/2026_Liga_3_(Peru)

**47. FC San Marcos · liga-2 2026 · retiro · a_mitad_de_torneo · confianza alta**

- Hecho en el CSV: liga-2 → fuera, fecha 2026-04-16. Motivo: Presentó su renuncia al torneo; la LFP la oficializó, dio por perdidos 3-0 sus partidos desde la fecha 3 y el club perdió su condición de miembro.
- Dato exacto y dónde lo leí: Futbolperuano 17-04-2026 (comunicado de la LFPP): renuncia presentada el 16-04-2026; los partidos pendientes «serán declarados con un marcador final de 3-0 a favor de sus rivales»; «el club perderá su condición de miembro de la LFPP»; la nota añade que volvería al fútbol amateur (Copa Perú 2027). es.wikipedia Liga2_2026, tabla Grupo 1: «El 16 de abril, FC San Marcos anunció su retiro voluntario del campeonato, oficializado por la Liga de Fútbol Profesional. Desde la Fecha 3 en adelante, sus resultados serán contabilizados por una derrota de 0-3»; nota de la Fase Final: «oficializado … el 17 de abril de 2026». Destino: Wikipedia dice «Retirado. Liga3 2027»; el comunicado habla de pérdida de membresía, por eso se marca `fuera` (ver «Dudas y huecos»).
- Fuentes en el CSV: https://www.futbolperuano.com/liga-2/noticias/liga-2-liga-de-futbol-profesional-emite-comunicado-tras-renuncia-de-san-marcos-y-confirma-sanciones-580062; https://es.wikipedia.org/wiki/Liga2_2026_(Perú); https://en.wikipedia.org/wiki/2026_Liga_2_(Peru)

**48. Defensor José María Arguedas · liga-3 2026 · expulsion · a_mitad_de_torneo · confianza media**

- Hecho en el CSV: liga-3 → fuera, fecha 2026-06-27. Motivo: La LINFA lo excluyó de la Liga 3 2026 tras los incidentes del partido del 30 de mayo ante Sporting Company; bajó a la Copa Perú.
- Dato exacto y dónde lo leí: Futbolperuano 27-06-2026 («José María Arguedas queda excluido de la Liga 3 2026», según comunicado del club): la LINFA lo excluyó de la Liga 3 2026; el club lo calificó de «arbitraria, carente de fundamentos y alejada de los principios de justicia deportiva». Futbolperuano 29-06-2026: incidentes del 30-may en el Estadio 25 de Noviembre; ambos clubes (Arguedas y Sporting Company) fueron expulsados de la Liga 3 y descendidos a la Copa Perú; jugadores sancionados con 10 fechas y multa de 5 UIT; Arguedas acató la sanción. Futbolperuano 07-10-2026 (cuadro de los descendidos): fueron «retirados del torneo por temas de indisciplina». en.wikipedia 2026_Liga_3: «On June 27, 2026, Defensor José María Arguedas announced … that LINFA had decided to exclude the club». No hallé el texto de la resolución de la LINFA ni una segunda cabecera periodística.
- Fuentes en el CSV: https://www.futbolperuano.com/liga-3/noticias/jose-maria-arguedas-queda-excluido-de-la-liga-3-2026-589699; https://www.futbolperuano.com/liga-3/noticias/sporting-company-apelo-su-expulsion-de-la-liga-3-tras-batalla-campal-ante-jose-maria-arguedas-589850; https://www.futbolperuano.com/liga-3/noticias/los-ocho-descendidos-en-la-liga-3-del-2026-606033; https://en.wikipedia.org/wiki/2026_Liga_3_(Peru); https://es.wikipedia.org/wiki/Liga3_2026_(Perú)

**49. Sporting Company · liga-3 2026 · expulsion · a_mitad_de_torneo · confianza alta**

- Hecho en el CSV: liga-3 → fuera, sin fecha. Motivo: La LINFA lo excluyó del campeonato (Res. 002-LINFA-CD-2026) por los incidentes del 30 de mayo; el club apeló.
- Dato exacto y dónde lo leí: Diario Correo (actualizado 29-06-2026): resolución N.° 002-LINFA-CD-2026 de la Comisión de Disciplina de la LINFA, que dispone la exclusión del club del campeonato y le impone una sanción económica; incidentes en la primera fecha, a puertas cerradas; el club la llama «excesivamente abusiva y desproporcional». Futbolperuano 29-06-2026: Sporting Company, como local y organizador, recibió el doble de la sanción impuesta en primera instancia; apeló el domingo 28-jun. El club es la antigua plaza FCR San Antonio (ver «Dudas y huecos»). Partidos afectados (texto): FBC Melgar B–Sporting Company, fecha 3, 21-06-2026, 3-0 de oficio (competiciones_huecos.csv).
- Fuentes en el CSV: https://diariocorreo.pe/edicion/arequipa/fc-sporting-company-apela-exclusion-del-campeonato-y-considera-la-sancion-de-abusiva-y-desproporcional-noticia/; https://www.futbolperuano.com/liga-3/noticias/sporting-company-apelo-su-expulsion-de-la-liga-3-tras-batalla-campal-ante-jose-maria-arguedas-589850; https://es.wikipedia.org/wiki/Liga3_2026_(Perú)

**50. Sporting Company · liga-3 2026 · reposicion · a_mitad_de_torneo · confianza alta**

- Hecho en el CSV: fuera → liga-3, sin fecha. Motivo: El Consejo de Apelaciones de la LINFA (Res. 008-2026-CA-LINFA) declaró fundada su apelación y lo reincorporó con una deducción de tres puntos.
- Dato exacto y dónde lo leí: Diario El Pueblo 18-07-2026: resolución N.° 008-2026-CA-LINFA «declaró fundado el recurso de apelación»; el club «volvió al Campeonato Liga 3 2026», con deducción de tres puntos y localía en Moquegua. Futbolperuano 03-08-2026 (fecha 9): «vuelve a formar parte del Grupo D de la Liga 3 2026». Wikipedia en inglés (2026_Liga_3) recoge la exclusión pero no la reincorporación. Es una `reposicion` dentro del mismo torneo (excepción a la convención de `temporada`).
- Fuentes en el CSV: https://diarioelpueblo.com.pe/2026/07/18/sporting-company-vuelve-a-la-liga-3-luego-de-apelacion/; https://www.futbolperuano.com/liga-3/noticias/liga-3-2026-tablas-y-resultados-de-la-fecha-9-de-la-fase-regional-de-la-tercera-division-594105; https://es.wikipedia.org/wiki/Liga3_2026_(Perú)

**51. Corazón de León - AR · liga-3 2026 · descalificacion · a_mitad_de_torneo · confianza media**

- Hecho en el CSV: liga-3 → fuera. Motivo (2026-12-19): el 2 de agosto el comisario y los árbitros suspendieron en Puerto Maldonado su partido ante Sporting Company por ausencia de efectivos policiales y la tabla lo registró 0-3; fue su segundo walkover (el primero, ante FBC Melgar el 12 de julio, por falta de ambulancia). No consta la resolución de la LINFA que lo excluye; bajó a la Copa Perú 2027.
- Dato exacto y dónde lo leí: Futbolperuano 12-07-2026: el partido Corazón de León–FBC Melgar (fecha 6) «no pudo iniciarse debido al incumplimiento de las condiciones reglamentarias» (sin ambulancia tipo I); Melgar espera el walkover. Futbolperuano 03-08-2026: segundo walkover en la fecha 9 del Grupo 4, 02-08-2026, 0-3 ante Sporting Company; «quedó al borde de la eliminación»; si se confirma, queda eliminado de forma directa. Futbolperuano 07-10-2026 (cuadro de los descendidos): Corazón de León «acumuló más de dos Walk Over». en.wikipedia 2026_Liga_3: «In August 2026, Corazón de León was retirated from the tournament after receiving its second walkover … resulting in its automatic relegation. The first walkover occurred against Melgar on matchday 6, when the club failed to provide an ambulance». es.wikipedia Liga3_2026: Grupo 4 «Descalificados. Descenso a Copa Perú 2027». No hallé la resolución de la LINFA. Club resultante de la fusión de Alto Rendimiento con Corazón de León (feb-2026).
- Fuentes en el CSV: https://www.futbolperuano.com/liga-3/noticias/liga-3-pierde-otro-equipo-corazon-de-leon-quedara-fuera-por-segundo-walk-over-594598; https://www.futbolperuano.com/liga-3/noticias/melgar-revelo-el-motivo-de-la-suspension-del-partido-ante-corazon-de-leon-por-liga-3-2026-591703; https://www.futbolperuano.com/liga-3/noticias/los-ocho-descendidos-en-la-liga-3-del-2026-606033; https://en.wikipedia.org/wiki/2026_Liga_3_(Peru); https://es.wikipedia.org/wiki/Liga3_2026_(Perú)

**52. Alianza Lima B · liga-3 2026 · ascenso · fin_de_temporada · confianza alta**

- Hecho en el CSV: liga-3 → liga-2, fecha 2026-12-14. Motivo: Campeón de la Liga 3 2026 (final ante Ecosem Pasco).
- Dato exacto y dónde lo leí: Futbolperuano 14-12-2026: «Alianza Lima se coronó campeón de la Liga 3 2026 y consiguió su boleto a la próxima edición de la Liga 2». es.wikipedia Liga3_2026, «Final»: «Campeón Nacional … Asciende a la Liga2 2027» (vuelta 14-12-2026). en.wikipedia: «won the final against Ecosem Pasco with a 4–3 aggregate score» (cita El Comercio y Futbolperuano).
- Fuentes en el CSV: https://www.futbolperuano.com/liga-3/noticias/alianza-lima-vs-ecosem-pasco-en-vivo-por-la-final-de-vuelta-de-la-liga-3-2026-616599; https://es.wikipedia.org/wiki/Liga3_2026_(Perú); https://en.wikipedia.org/wiki/2026_Liga_3_(Peru)

**53. Carlos Stein · liga-3 2026 · descenso · fin_de_temporada · confianza media**

- Hecho en el CSV: liga-3 → fuera, sin fecha. Motivo: Terminó entre los dos últimos del Grupo 1 de la fase regional y bajó a la Copa Perú 2027.
- Dato exacto y dónde lo leí: es.wikipedia Liga3_2026, tabla del Grupo 1 y tabla acumulada: «Descenso a Copa Perú 2027». en.wikipedia 2026_Liga_3, `relegated`: lista a los ocho. Futbolperuano 07-10-2026 («Los ocho descendidos en la Liga 3 del 2026») confirma siete de los ocho. La LINFA le había impuesto además el descenso automático y tres años fuera de la Liga 3 (Res. 013-LINFA-CD-2026, nota del 11-09-2026), que apeló y siguió jugando; Futbolperuano 07-10-2026 lo describe como «reinsertado tras una apelación».
- Fuentes en el CSV: https://www.futbolperuano.com/liga-3/noticias/los-ocho-descendidos-en-la-liga-3-del-2026-606033; https://es.wikipedia.org/wiki/Liga3_2026_(Perú); https://en.wikipedia.org/wiki/2026_Liga_3_(Peru); https://www.futbolperuano.com/liga-3/noticias/linfa-sanciona-a-carlos-stein-con-descenso-automatico-y-lo-deja-fuera-de-la-liga-3-durante-tres-temporadas-tras-el-caso-ante-juventud-santo-domingo-600199

**54. Juventus FC · liga-3 2026 · descenso · fin_de_temporada · confianza media**

- Hecho en el CSV: liga-3 → fuera, sin fecha. Motivo: Terminó entre los dos últimos del Grupo 1 de la fase regional y bajó a la Copa Perú 2027.
- Dato exacto y dónde lo leí: es.wikipedia Liga3_2026, tabla del Grupo 1 y tabla acumulada: «Descenso a Copa Perú 2027». en.wikipedia 2026_Liga_3, `relegated`: lista a los ocho. Futbolperuano 07-10-2026 («Los ocho descendidos en la Liga 3 del 2026») confirma siete de los ocho. es.wikipedia lo rotula «descalificado» en un par de tablas; Futbolperuano 07-10-2026 lo cuenta como «descenso deportivo (posición)».
- Fuentes en el CSV: https://www.futbolperuano.com/liga-3/noticias/los-ocho-descendidos-en-la-liga-3-del-2026-606033; https://es.wikipedia.org/wiki/Liga3_2026_(Perú); https://en.wikipedia.org/wiki/2026_Liga_3_(Peru)

**55. Amazon Callao · liga-3 2026 · descenso · fin_de_temporada · confianza media**

- Hecho en el CSV: liga-3 → fuera, sin fecha. Motivo: Terminó entre los dos últimos del Grupo 2 de la fase regional y bajó a la Copa Perú 2027.
- Dato exacto y dónde lo leí: es.wikipedia Liga3_2026, tabla del Grupo 2 y tabla acumulada: «Descenso a Copa Perú 2027». en.wikipedia 2026_Liga_3, `relegated`: lista a los ocho. Futbolperuano 07-10-2026 («Los ocho descendidos en la Liga 3 del 2026») confirma siete de los ocho.
- Fuentes en el CSV: https://www.futbolperuano.com/liga-3/noticias/los-ocho-descendidos-en-la-liga-3-del-2026-606033; https://es.wikipedia.org/wiki/Liga3_2026_(Perú); https://en.wikipedia.org/wiki/2026_Liga_3_(Peru)

**56. Deportivo Coopsol · liga-3 2026 · descenso · fin_de_temporada · confianza media**

- Hecho en el CSV: liga-3 → fuera, sin fecha. Motivo: Terminó entre los dos últimos del Grupo 2 de la fase regional y bajó a la Copa Perú 2027.
- Dato exacto y dónde lo leí: es.wikipedia Liga3_2026, tabla del Grupo 2 y tabla acumulada: «Descenso a Copa Perú 2027». en.wikipedia 2026_Liga_3, `relegated`: lista a los ocho. Futbolperuano 07-10-2026 («Los ocho descendidos en la Liga 3 del 2026») confirma siete de los ocho.
- Fuentes en el CSV: https://www.futbolperuano.com/liga-3/noticias/los-ocho-descendidos-en-la-liga-3-del-2026-606033; https://es.wikipedia.org/wiki/Liga3_2026_(Perú); https://en.wikipedia.org/wiki/2026_Liga_3_(Peru)

**57. ADT B · liga-3 2026 · descenso · fin_de_temporada · confianza media**

- Hecho en el CSV: liga-3 → fuera, sin fecha. Motivo: Terminó entre los dos últimos del Grupo 3 de la fase regional y bajó a la Copa Perú 2027.
- Dato exacto y dónde lo leí: es.wikipedia Liga3_2026, tabla del Grupo 3 y tabla acumulada: «Descenso a Copa Perú 2027». en.wikipedia 2026_Liga_3, `relegated`: lista a los ocho. Futbolperuano 07-10-2026 («Los ocho descendidos en la Liga 3 del 2026») confirma siete de los ocho. El octavo descendido se definía en la última fecha (AD Tahuishco–ADT B); en Futbolperuano 07-10-2026 aún no figuraba; consta como descendido solo en la tabla final de es.wikipedia.
- Fuentes en el CSV: https://www.futbolperuano.com/liga-3/noticias/los-ocho-descendidos-en-la-liga-3-del-2026-606033; https://es.wikipedia.org/wiki/Liga3_2026_(Perú); https://en.wikipedia.org/wiki/2026_Liga_3_(Peru)

**58. Ucayali FC · liga-3 2026 · descenso · fin_de_temporada · confianza media**

- Hecho en el CSV: liga-3 → fuera, sin fecha. Motivo: Terminó entre los dos últimos del Grupo 3 de la fase regional y bajó a la Copa Perú 2027.
- Dato exacto y dónde lo leí: es.wikipedia Liga3_2026, tabla del Grupo 3 y tabla acumulada: «Descenso a Copa Perú 2027». en.wikipedia 2026_Liga_3, `relegated`: lista a los ocho. Futbolperuano 07-10-2026 («Los ocho descendidos en la Liga 3 del 2026») confirma siete de los ocho. Plaza de Construcción Civil (cambió de nombre el 23-04-2026).
- Fuentes en el CSV: https://www.futbolperuano.com/liga-3/noticias/los-ocho-descendidos-en-la-liga-3-del-2026-606033; https://es.wikipedia.org/wiki/Liga3_2026_(Perú); https://en.wikipedia.org/wiki/2026_Liga_3_(Peru)

**59. Universidad San Martín · liga-2 2026 · ascenso · fin_de_temporada · confianza alta**

- Hecho en el CSV: liga-2 → liga-1, fecha 2026-12-06. Motivo: Campeón de la Liga 2 2026 (final ante ADA Jaén, global 4-2).
- Dato exacto y dónde lo leí: Caretas 14-12-2026: Universidad San Martín «había conseguido el primer boleto tras ganar la final de la Liga 2»; Mannucci fue el segundo. es.wikipedia Liga2_2026, «Final»: ida 1-0 ADA Jaén (29-nov), vuelta 4-1 USMP (6-dic); «Campeón Nacional … Asciende a la Liga1 2027». es.wikipedia Liga1_2026 (infobox): «Ascendidos: Univ. San Martín, Carlos A. Mannucci».
- Fuentes en el CSV: https://caretas.pe/deportes/el-tricolor-esta-de-vuelta-carlos-mannucci-vencio-a-ada-jaen-y-consiguio-el-ascenso-a-la-liga-1-2027/; https://es.wikipedia.org/wiki/Liga2_2026_(Perú); https://es.wikipedia.org/wiki/Liga1_2026_(Perú)

**60. Carlos A. Mannucci · liga-2 2026 · ascenso · fin_de_temporada · confianza alta**

- Hecho en el CSV: liga-2 → liga-1, fecha 2026-12-13. Motivo: Ganó el partido por el subcampeonato de la Liga 2 2026 (2-0 a ADA Jaén).
- Dato exacto y dónde lo leí: Caretas 14-12-2026: «Carlos Mannucci venció a ADA Jaén y consiguió el ascenso a la Liga 1 2027». es.wikipedia Liga2_2026, «Subcampeonato Final» 13-12: ADA Jaén 0-2 Mannucci; «Subcampeón … Asciende a la Liga1 2027».
- Fuentes en el CSV: https://caretas.pe/deportes/el-tricolor-esta-de-vuelta-carlos-mannucci-vencio-a-ada-jaen-y-consiguio-el-ascenso-a-la-liga-1-2027/; https://es.wikipedia.org/wiki/Liga2_2026_(Perú); https://es.wikipedia.org/wiki/Liga1_2026_(Perú)

**61. Deportivo Binacional · liga-2 2026 · descenso · fin_de_temporada · confianza media**

- Hecho en el CSV: liga-2 → liga-3, sin fecha. Motivo: Terminó último del Grupo de Descenso B de la Liga 2 2026.
- Dato exacto y dónde lo leí: es.wikipedia Liga2_2026, «Grupo Descenso B»: Binacional último, `estado_BIN=D`, «Descenso a Liga3 2027». Futbolperuano 02-11-2026: el club perdió la categoría en la Liga 2 tras terminar último en la fase regional y en la fase 2; su descenso se consumó con una goleada 8-0 ante Academia Cantolao. Pendiente: el club afirma que la LFPP le otorgó el derecho a jugar la Liga 1 2027 (Res. 016-2026-LFPP) por una sentencia del Tribunal Constitucional (nota ESPN 18-05-2026; FPF replica que no lo reincorporará — El Peruano 18/19-05-2026). Situación sin resolver al 2026-12-16.
- Fuentes en el CSV: https://es.wikipedia.org/wiki/Liga2_2026_(Perú); https://www.futbolperuano.com/liga-1/noticias/binacional-asegura-que-jugara-la-liga-1-pese-a-haber-descendido-a-liga-3-609871; https://espndeportes.espn.com/futbol/peru/nota/_/id/16727420/binacional-jugara-en-la-liga-1-de-peru-primera-division-temporada-2027

**62. UTC · liga-1 2026 · descenso · fin_de_temporada · confianza alta**

- Hecho en el CSV: liga-1 → liga-2, fecha 2026-10-18. Motivo: Terminó 18.º de la tabla acumulada y descendió (tuvo además deducciones de puntos por deudas).
- Dato exacto y dónde lo leí: La República 18-10-2026: «UTC jugará la Liga 2 en 2027: es el primer descendido de la Liga 1» (perdió 1-0 ante Cienciano); «resta acumulada de diez puntos por deudas». es.wikipedia Liga1_2026: orden final …, CAJ, UTC con `estado=D`.
- Fuentes en el CSV: https://larepublica.pe/deportes/2026/10/18/utc-jugara-la-liga-2-en-2027-es-el-primer-descendido-de-la-liga-1-1680048; https://es.wikipedia.org/wiki/Liga1_2026_(Perú)

**63. FC Cajamarca · liga-1 2026 · descenso · fin_de_temporada · confianza alta**

- Hecho en el CSV: liga-1 → liga-2, fecha 2026-11-21. Motivo: Terminó 17.º de la tabla acumulada y descendió.
- Dato exacto y dónde lo leí: Infobae 21-11-2026: Alianza Lima 5-0 FC Cajamarca en la última fecha del Clausura; «los cajamarquinos se despiden de la máxima categoría de Perú». es.wikipedia Liga1_2026 (infobox y tabla acumulada): «Descendidos: FC Cajamarca, UTC».
- Fuentes en el CSV: https://www.infobae.com/peru/deportes/2026/11/21/alianza-lima-vs-fc-cajamarca-en-vivo-hoy-minuto-a-minuto-partido-matute-fecha-17-torneo-clausura-liga-1-2026-goles-resumen-resultado/; https://es.wikipedia.org/wiki/Liga1_2026_(Perú)

### Ingresos a la Liga 3 (filas de Copa Perú y Torneo de Reservas)

Todas con confianza media: la base es Wikipedia en español y en inglés (tablas «Ascendidos de la Copa Perú 2024/2025» y «Clasificados del Torneo de Reservas 2024» / «Clasificado vía Torneo Sub-18 2025»). No abrí los reglamentos de la FPF que citan esas páginas. No se pueden validar por plantilla de años anteriores (no hay Liga 3 antes de 2025).

- **64.** Unión Santo Domingo · liga-3 2025 · ingreso. es.wikipedia Liga3_2025, «Ascensos y descensos», tabla «Ascendidos de la Copa Perú 2024»: «Amazonas — Unión Santo Domingo». en.wikipedia 2025_Liga_3, «Team changes»: «Promoted from 2024 Copa Perú». El reglamento de la Copa Perú 2024 (FPF) que cita Wikipedia no se abrió.
- **65.** Centro Social Pariacoto · liga-3 2025 · ingreso. es.wikipedia Liga3_2025, «Ascensos y descensos», tabla «Ascendidos de la Copa Perú 2024»: «Áncash — Centro Social Pariacoto». en.wikipedia 2025_Liga_3, «Team changes»: «Promoted from 2024 Copa Perú». El reglamento de la Copa Perú 2024 (FPF) que cita Wikipedia no se abrió.
- **66.** Defensor José María Arguedas · liga-3 2025 · ingreso. es.wikipedia Liga3_2025, «Ascensos y descensos», tabla «Ascendidos de la Copa Perú 2024»: «Apurímac — Defensor José María Arguedas». en.wikipedia 2025_Liga_3, «Team changes»: «Promoted from 2024 Copa Perú». El reglamento de la Copa Perú 2024 (FPF) que cita Wikipedia no se abrió.
- **67.** Nacional FBC · liga-3 2025 · ingreso. es.wikipedia Liga3_2025, «Ascensos y descensos», tabla «Ascendidos de la Copa Perú 2024»: «Arequipa — Nacional FBC». en.wikipedia 2025_Liga_3, «Team changes»: «Promoted from 2024 Copa Perú». El reglamento de la Copa Perú 2024 (FPF) que cita Wikipedia no se abrió.
- **68.** Nuevo San Cristóbal · liga-3 2025 · ingreso. es.wikipedia Liga3_2025, «Ascensos y descensos», tabla «Ascendidos de la Copa Perú 2024»: «Ayacucho — Nuevo San Cristóbal». en.wikipedia 2025_Liga_3, «Team changes»: «Promoted from 2024 Copa Perú». El reglamento de la Copa Perú 2024 (FPF) que cita Wikipedia no se abrió.
- **69.** Cultural Volante · liga-3 2025 · ingreso. es.wikipedia Liga3_2025, «Ascensos y descensos», tabla «Ascendidos de la Copa Perú 2024»: «Cajamarca (2.º mejor) — Cultural Volante». en.wikipedia 2025_Liga_3, «Team changes»: «Promoted from 2024 Copa Perú». El reglamento de la Copa Perú 2024 (FPF) que cita Wikipedia no se abrió.
- **70.** Amazon Callao · liga-3 2025 · ingreso. es.wikipedia Liga3_2025, «Ascensos y descensos», tabla «Ascendidos de la Copa Perú 2024»: «Callao — Amazon Callao». en.wikipedia 2025_Liga_3, «Team changes»: «Promoted from 2024 Copa Perú». El reglamento de la Copa Perú 2024 (FPF) que cita Wikipedia no se abrió.
- **71.** Juventud Alfa · liga-3 2025 · ingreso. es.wikipedia Liga3_2025, «Ascensos y descensos», tabla «Ascendidos de la Copa Perú 2024»: «Cusco — Juventud Alfa». en.wikipedia 2025_Liga_3, «Team changes»: «Promoted from 2024 Copa Perú». El reglamento de la Copa Perú 2024 (FPF) que cita Wikipedia no se abrió.
- **72.** UDA · liga-3 2025 · ingreso. es.wikipedia Liga3_2025, «Ascensos y descensos», tabla «Ascendidos de la Copa Perú 2024»: «Huancavelica — UDA». en.wikipedia 2025_Liga_3, «Team changes»: «Promoted from 2024 Copa Perú». El reglamento de la Copa Perú 2024 (FPF) que cita Wikipedia no se abrió.
- **73.** Construcción Civil · liga-3 2025 · ingreso. es.wikipedia Liga3_2025, «Ascensos y descensos», tabla «Ascendidos de la Copa Perú 2024»: «Huánuco — Construcción Civil». en.wikipedia 2025_Liga_3, «Team changes»: «Promoted from 2024 Copa Perú». El reglamento de la Copa Perú 2024 (FPF) que cita Wikipedia no se abrió.
- **74.** Juventud Santo Domingo · liga-3 2025 · ingreso. es.wikipedia Liga3_2025, «Ascensos y descensos», tabla «Ascendidos de la Copa Perú 2024»: «Ica — Juventud Santo Domingo». en.wikipedia 2025_Liga_3, «Team changes»: «Promoted from 2024 Copa Perú». El reglamento de la Copa Perú 2024 (FPF) que cita Wikipedia no se abrió.
- **75.** Deportivo Municipal (Pangoa) · liga-3 2025 · ingreso. es.wikipedia Liga3_2025, «Ascensos y descensos», tabla «Ascendidos de la Copa Perú 2024»: «Junín — Deportivo Municipal (Pangoa)». en.wikipedia 2025_Liga_3, «Team changes»: «Promoted from 2024 Copa Perú». El reglamento de la Copa Perú 2024 (FPF) que cita Wikipedia no se abrió.
- **76.** Juventus FC · liga-3 2025 · ingreso. es.wikipedia Liga3_2025, «Ascensos y descensos», tabla «Ascendidos de la Copa Perú 2024»: «La Libertad — Juventus FC». en.wikipedia 2025_Liga_3, «Team changes»: «Promoted from 2024 Copa Perú». El reglamento de la Copa Perú 2024 (FPF) que cita Wikipedia no se abrió.
- **77.** Deportivo Lute · liga-3 2025 · ingreso. es.wikipedia Liga3_2025, «Ascensos y descensos», tabla «Ascendidos de la Copa Perú 2024»: «Lambayeque — Deportivo Lute». en.wikipedia 2025_Liga_3, «Team changes»: «Promoted from 2024 Copa Perú». El reglamento de la Copa Perú 2024 (FPF) que cita Wikipedia no se abrió.
- **78.** Pacífico FC SMP · liga-3 2025 · ingreso. es.wikipedia Liga3_2025, «Ascensos y descensos», tabla «Ascendidos de la Copa Perú 2024»: «Lima — Pacífico FC SMP». en.wikipedia 2025_Liga_3, «Team changes»: «Promoted from 2024 Copa Perú». El reglamento de la Copa Perú 2024 (FPF) que cita Wikipedia no se abrió.
- **79.** Estudiantil CNI · liga-3 2025 · ingreso. es.wikipedia Liga3_2025, «Ascensos y descensos», tabla «Ascendidos de la Copa Perú 2024»: «Loreto — Estudiantil CNI». en.wikipedia 2025_Liga_3, «Team changes»: «Promoted from 2024 Copa Perú». El reglamento de la Copa Perú 2024 (FPF) que cita Wikipedia no se abrió.
- **80.** Alto Rendimiento · liga-3 2025 · ingreso. es.wikipedia Liga3_2025, «Ascensos y descensos», tabla «Ascendidos de la Copa Perú 2024»: «Madre de Dios — Alto Rendimiento». en.wikipedia 2025_Liga_3, «Team changes»: «Promoted from 2024 Copa Perú». El reglamento de la Copa Perú 2024 (FPF) que cita Wikipedia no se abrió.
- **81.** FCR San Antonio · liga-3 2025 · ingreso. es.wikipedia Liga3_2025, «Ascensos y descensos», tabla «Ascendidos de la Copa Perú 2024»: «Moquegua — FCR San Antonio». en.wikipedia 2025_Liga_3, «Team changes»: «Promoted from 2024 Copa Perú». El reglamento de la Copa Perú 2024 (FPF) que cita Wikipedia no se abrió.
- **82.** Ecosem Pasco · liga-3 2025 · ingreso. es.wikipedia Liga3_2025, «Ascensos y descensos», tabla «Ascendidos de la Copa Perú 2024»: «Pasco — Ecosem Pasco». en.wikipedia 2025_Liga_3, «Team changes»: «Promoted from 2024 Copa Perú». El reglamento de la Copa Perú 2024 (FPF) que cita Wikipedia no se abrió.
- **83.** Juventud Cautivo · liga-3 2025 · ingreso. es.wikipedia Liga3_2025, «Ascensos y descensos», tabla «Ascendidos de la Copa Perú 2024»: «Piura — Juventud Cautivo». en.wikipedia 2025_Liga_3, «Team changes»: «Promoted from 2024 Copa Perú». El reglamento de la Copa Perú 2024 (FPF) que cita Wikipedia no se abrió.
- **84.** Diablos Rojos · liga-3 2025 · ingreso. es.wikipedia Liga3_2025, «Ascensos y descensos», tabla «Ascendidos de la Copa Perú 2024»: «Puno — Diablos Rojos». en.wikipedia 2025_Liga_3, «Team changes»: «Promoted from 2024 Copa Perú». El reglamento de la Copa Perú 2024 (FPF) que cita Wikipedia no se abrió.
- **85.** Deportivo Ucrania · liga-3 2025 · ingreso. es.wikipedia Liga3_2025, «Ascensos y descensos», tabla «Ascendidos de la Copa Perú 2024»: «San Martín — Deportivo Ucrania». en.wikipedia 2025_Liga_3, «Team changes»: «Promoted from 2024 Copa Perú». El reglamento de la Copa Perú 2024 (FPF) que cita Wikipedia no se abrió.
- **86.** Patriotas FC · liga-3 2025 · ingreso. es.wikipedia Liga3_2025, «Ascensos y descensos», tabla «Ascendidos de la Copa Perú 2024»: «Tacna (2.º mejor) — Patriotas FC». en.wikipedia 2025_Liga_3, «Team changes»: «Promoted from 2024 Copa Perú». El reglamento de la Copa Perú 2024 (FPF) que cita Wikipedia no se abrió.
- **87.** Sport Bolognesi · liga-3 2025 · ingreso. es.wikipedia Liga3_2025, «Ascensos y descensos», tabla «Ascendidos de la Copa Perú 2024»: «Tumbes — Sport Bolognesi». en.wikipedia 2025_Liga_3, «Team changes»: «Promoted from 2024 Copa Perú». El reglamento de la Copa Perú 2024 (FPF) que cita Wikipedia no se abrió.
- **88.** Rauker FC · liga-3 2025 · ingreso. es.wikipedia Liga3_2025, «Ascensos y descensos», tabla «Ascendidos de la Copa Perú 2024»: «Ucayali — Rauker FC». en.wikipedia 2025_Liga_3, «Team changes»: «Promoted from 2024 Copa Perú». El reglamento de la Copa Perú 2024 (FPF) que cita Wikipedia no se abrió.
- **89.** Universitario B · liga-3 2025 · ingreso. es.wikipedia Liga3_2025, «Clasificados del Torneo de Reservas 2024: Cuartofinalista — Universitario B». en.wikipedia 2025_Liga_3, «Qualified from 2024 Torneo de Promoción y Reserva». El reglamento del Torneo de Reservas 2024 que cita Wikipedia no se abrió.
- **90.** Universidad César Vallejo B · liga-3 2025 · ingreso. es.wikipedia Liga3_2025, «Clasificados del Torneo de Reservas 2024: Cuartofinalista — Universidad César Vallejo B». en.wikipedia 2025_Liga_3, «Qualified from 2024 Torneo de Promoción y Reserva». El reglamento del Torneo de Reservas 2024 que cita Wikipedia no se abrió.
- **91.** FBC Melgar B · liga-3 2025 · ingreso. es.wikipedia Liga3_2025, «Clasificados del Torneo de Reservas 2024: Cuartofinalista — FBC Melgar B». en.wikipedia 2025_Liga_3, «Qualified from 2024 Torneo de Promoción y Reserva». El reglamento del Torneo de Reservas 2024 que cita Wikipedia no se abrió.
- **92.** Alianza Lima B · liga-3 2025 · ingreso. es.wikipedia Liga3_2025, «Clasificados del Torneo de Reservas 2024: Cuartofinalista — Alianza Lima B». en.wikipedia 2025_Liga_3, «Qualified from 2024 Torneo de Promoción y Reserva». El reglamento del Torneo de Reservas 2024 que cita Wikipedia no se abrió.
- **93.** Cienciano B · liga-3 2025 · ingreso. es.wikipedia Liga3_2025, «Clasificados del Torneo de Reservas 2024: Cuartofinalista — Cienciano B». en.wikipedia 2025_Liga_3, «Qualified from 2024 Torneo de Promoción y Reserva». El reglamento del Torneo de Reservas 2024 que cita Wikipedia no se abrió.
- **94.** Sport Boys B · liga-3 2025 · ingreso. es.wikipedia Liga3_2025, «Clasificados del Torneo de Reservas 2024: Cuartofinalista — Sport Boys B». en.wikipedia 2025_Liga_3, «Qualified from 2024 Torneo de Promoción y Reserva». El reglamento del Torneo de Reservas 2024 que cita Wikipedia no se abrió.
- **95.** Sport Huancayo B · liga-3 2025 · ingreso. es.wikipedia Liga3_2025, «Clasificados del Torneo de Reservas 2024: Cuartofinalista — Sport Huancayo B». en.wikipedia 2025_Liga_3, «Qualified from 2024 Torneo de Promoción y Reserva». El reglamento del Torneo de Reservas 2024 que cita Wikipedia no se abrió.
- **96.** ADT B · liga-3 2025 · ingreso. es.wikipedia Liga3_2025, «Clasificados del Torneo de Reservas 2024: Cuartofinalista — ADT B». en.wikipedia 2025_Liga_3, «Qualified from 2024 Torneo de Promoción y Reserva». El reglamento del Torneo de Reservas 2024 que cita Wikipedia no se abrió.
- **97.** ANBA Perú · liga-3 2026 · ingreso. es.wikipedia Liga3_2026, «Ascensos y descensos», tabla «Ascendidos de la Copa Perú 2025»: «perdedor del play-off ante Estudiantil CNI; 2.º de la tabla nacional de la Copa Perú 2025 — ANBA Perú». en.wikipedia 2026_Liga_3, «Promoted from 2025 Copa Perú» (el orden de ASA, Huracán y Tahuishco difiere entre las dos Wikipedias).
- **98.** ASA FC · liga-3 2026 · ingreso. es.wikipedia Liga3_2026, «Ascensos y descensos», tabla «Ascendidos de la Copa Perú 2025»: «3.º de la tabla nacional de la Copa Perú 2025 entre los no ascendidos — ASA FC». en.wikipedia 2026_Liga_3, «Promoted from 2025 Copa Perú» (el orden de ASA, Huracán y Tahuishco difiere entre las dos Wikipedias).
- **99.** Juventud Huracán · liga-3 2026 · ingreso. es.wikipedia Liga3_2026, «Ascensos y descensos», tabla «Ascendidos de la Copa Perú 2025»: «4.º de la tabla nacional de la Copa Perú 2025 entre los no ascendidos — Juventud Huracán». en.wikipedia 2026_Liga_3, «Promoted from 2025 Copa Perú» (el orden de ASA, Huracán y Tahuishco difiere entre las dos Wikipedias).
- **100.** AD Tahuishco · liga-3 2026 · ingreso. es.wikipedia Liga3_2026, «Ascensos y descensos», tabla «Ascendidos de la Copa Perú 2025»: «5.º de la tabla nacional de la Copa Perú 2025 entre los no ascendidos — AD Tahuishco». en.wikipedia 2026_Liga_3, «Promoted from 2025 Copa Perú» (el orden de ASA, Huracán y Tahuishco difiere entre las dos Wikipedias).
- **101.** Sporting Cristal B · liga-3 2026 · ingreso. es.wikipedia Liga3_2026, «Clasificado vía Torneo Sub-18 2025: 1.° Mejor equipo posicionado en la Tabla Acumulada — Sporting Cristal B». en.wikipedia 2026_Liga_3: «Qualified from 2025 Torneo Juvenil Sub-18: Sporting Cristal II (1st)».

## Hallazgos que contradicen o corrigen lo que ya estaba escrito

1. **Deportivo Garcilaso (Liga 1 2023): es un ascenso por Copa Perú, no un cambio de identificación.** es.wikipedia Liga1_2023: «Deportivo Garcilaso (Copa Perú 2022 Cuadrangular Final, Último Campeón de Copa Perú en Ascender a Primera División) Asciende»; Libero 04-12-2022: se consagró campeón de la Copa Perú (5-1 a Atlético Bruces en la última fecha de la Finalísima) y «será nuevo club de Liga 1 2023». No jugó la Liga 1 2022 (su lista de 19 clubes no lo incluye) y es otro club que Cusco FC (campeón de la Liga 2 2022, también de Cusco). Se registra como `ingreso` desde `fuera`. En 2024 a 2026 sigue en la lista de Liga 1 con ese nombre.
2. **Liga 2 2024, Zona Norte: jugaron 7 clubes, no 9.** El documento de estructura da 9 clubes. es.wikipedia Liga2_2024 explica que Juan Aurich y Unión Huaral figuran en el reparto inicial, pero la FPF les negó la Licencia B (9 y 11 de abril de 2024) y «no fueron considerados en la tabla de posiciones». La tabla de la Zona Norte lleva 7 clubes: ADA Jaén, Alianza Universidad, Carlos Stein, Deportivo Llacuabamba, FC San Marcos, Juan Pablo II College, Pirata FC.
3. **La vuelta de Binacional y la de Ayacucho FC a la Liga 1 2025 fueron reposiciones judiciales**, no ascensos (es.wikipedia Liga1_2025: «2 devueltos por resolución judicial»). Binacional salió luego de la Liga 1 2025 por el fin de esa cautelar.
4. **Deportivo Municipal tiene dos hechos distintos:** licencia revocada en la Liga 2 2024 (FPF, resolución 157-CL-FPF-2024) y descalificación de la Liga 3 2026 por deudas (LINFA). El documento de estructura solo recogía el primero, y como «resumen, sin verificar». Quedó verificado.
5. **Diablos Rojos (Liga 3 2025):** Wikipedia dice «descalificado por dos walkovers»; la prensa habla de tercer walkover y de que jugó hasta la última fecha. Se mantiene como `descenso_administrativo` de fin de temporada, como en `competiciones_huecos.csv`.
6. **Juventus FC (Liga 3 2026):** es.wikipedia lo rotula «descalificado» en un par de tablas; Futbolperuano (07-10-2026) lo cuenta como descenso deportivo. No hay descalificación comprobada; va como `descenso`.
7. **Sporting Company:** fue reincorporado (Res. 008-2026-CA-LINFA, nota del 18-07-2026) y siguió en el Grupo D; en.wikipedia solo recoge la exclusión.

## Dudas y huecos

Lo que no pude confirmar o quedó fuera del CSV. No hay filas con confianza `baja`: lo que no alcanzó el mínimo quedó fuera y se lista aquí; lo que se apoya en una sola fuente fiable va con `media`.

1. **Binacional, 2026 y 2027.** (a) La expulsión de 2025 va como `expulsion` (lo saca el organizador, la FPF); Wikipedia usa «descalificado/disqualified». (b) Binacional entró a la Liga 2 2026 porque el club aceptó esa opción (Futbolperuano 24-02-2026, tras elegir entre Liga 2, Copa Perú o quedarse sin actividad); no hay fila propia de esa entrada, solo `hacia_liga=liga-2` en la fila de expulsión; si el validador la pide, sería una `reposicion` o `ingreso` en liga-2 2026. (c) El Tribunal Constitucional (sentencia 114/2026, nota del 18-05-2026) ordenó a la FPF reponerlo en la Liga 1 2027 y recalcular la tabla de 2023; la FPF respondió que no lo hará (El Peruano 18/19-05-2026); el club dijo el 02-11-2026 que la LFPP le otorgó el derecho a jugar la Liga 1 2027 (Res. 016-2026-LFPP). Mientras no se resuelva, su fila de descenso de la Liga 2 2026 va con confianza media y puede volverse una `reposicion` en 2027. (d) El descenso de 2023 es objeto de litigio (sanción a Sport Boys); El Peruano dice que Binacional fue 17.º con 35 puntos. **Revisión 2026-12-19:** la sentencia 114/2026 del TC es del 30-04-2026; la Comisión de Licencias le negó la Licencia A para 2027 (3-dic, por deudas vencidas al 31-08-2026) y el Tercer Juzgado Civil de Puno ordenó el 8-dic su participación en la Liga 1. Su plaza de la Liga 1 2027 va como `suspendido` (fila nueva); la fila de descenso de la Liga 2 2026 sigue.
2. **Convención de `temporada`** para Aurich, Huaral y Municipal-Liga 3 (ver arriba).
3. **FC San Marcos, `hacia_liga`.** Wikipedia: «Retirado. Liga3 2027»; el comunicado de la LFPP: pierde la condición de miembro; Futbolperuano: volvería al fútbol amateur (Copa Perú 2027). Puse `fuera`. **Revisión 2026-12-19:** el destino de 2027 sigue sin poder verificarse (el comunicado de la LFPP no lo nombra); queda `fuera` y la fila baja a confianza `media`.
4. **Fechas que no constan:** resolución de licencia de Municipal 2024 (nota del 20-10-2024; apelación del 12-10-2024); resolución contra Rauker (nota del 07-06-2025); exclusión de Sporting Company (conocida el 28-06-2026); reincorporación de Sporting Company (nota del 18-07-2026); medida cautelar de Binacional (nota del 27-12-2024); reposición de Juventud Santo Domingo (nota del 12-05-2026). Esas filas van sin fecha, salvo Ayacucho (2024-11-28, fecha del comunicado del club recogida por Wikipedia). Las filas de ascensos y descensos deportivos van sin fecha cuando no leí el día del partido decisivo.
5. **Sporting Company «suspendido».** El hueco del proyecto cita sqala.tv (19-06-2026) para una «suspensión provisional» de FCR San Antonio; no pude abrir esa página. La exclusión (Res. 002-LINFA-CD-2026) y la reincorporación (Res. 008-2026-CA-LINFA) sí están leídas. **Revisión 2026-12-19:** la suspensión provisional del 17 al 19 de junio de 2026 (Sporting Company, Defensor José María Arguedas, Valle Sagrado y Nacional de Mollendo) es distinta de la exclusión (Res. 002-LINFA-CD-2026) y de la reposición (Res. 008-2026-CA-LINFA). Las filas 49 y 50 no cambian.
6. **Corazón de León.** Segundo walkover el 2-08-2026 (fecha 9, ante Sporting Company); la nota del 3-08 habla de que quedará eliminado «si se confirma»; no hallé resolución de la LINFA; Wikipedia en inglés dice «automatic relegation». Confianza media. **Revisión 2026-12-19:** confirmado en lo esencial (suspensión del 2-ago en Puerto Maldonado por ausencia de policías, 0-3, segundo walkover); la resolución de la LINFA sigue sin localizarse.
7. **Defensor José María Arguedas.** Solo Futbolperuano (cuatro notas) y el comunicado del club, más Wikipedia; no hallé el texto de la resolución ni otra cabecera. En marzo de 2026 el club anunció su retiro y se retractó (en.wikipedia, con enlaces a Futbolperuano).
8. **Carlos Stein 2026.** La LINFA le impuso descenso automático y tres años fuera de la Liga 3 (Res. 013-LINFA-CD-2026, nota del 11-09-2026); apeló y siguió jugando; terminó 8.º del Grupo 1. Va como `descenso` por posición; la sanción queda aquí. Estado final de la apelación: no consta. **Revisión 2026-12-19:** cerrado: la apelación prosperó (hacia el 25-sep la LINFA dejó sin efecto el descenso y reprogramó sus partidos); bajó por posición. El texto de la resolución de la apelación no se localizó.
9. **Cambios de nombre y de identidad (afectan a V1 y al mapeo de `club_id`):**
   - UCV Moquegua → Deportivo Moquegua (cambio anunciado el 19-12-2024; Futbolperuano 498479 y 486276, vistos en extracto de búsqueda). En el CSV: «UCV Moquegua» (ingreso a Liga 2 2024) y «Deportivo Moquegua» (ascenso de 2025).
   - FCR San Antonio → Sporting Company (en.wikipedia: Sporting Company de Arequipa asume la gestión total de Real San Antonio de Moquegua, enero de 2026). La prensa de junio de 2026 aún escribe «FCR San Antonio» para el mismo equipo. Sin fila propia.
   - Construcción Civil → Ucayali FC (cambio de nombre y sede el 23-04-2026; Tu Diario Huánuco 24-04-2026: «No es el mismo club en sentido estricto» pero ocupa su plaza). Sin fila propia.
   - Juventud Alfa → Valle Sagrado FC (Futbolperuano: «ex Juventud Alfa»; el proyecto se adquirió a Juventud Alfa de Pisac). Sin fila propia.
   - Alto Rendimiento (JVM) + Corazón de León → «Corazón de León - AR» (fusión de febrero de 2026). Sin fila propia.
   - Estas cuatro últimas aparecerán como entradas y salidas sin explicar en la Liga 3 2026 y necesitan mapeo manual.
10. **Casos vistos y no registrados** (siguieron compitiendo o no tengo fuente suficiente): UDA suspendida por la LINFA el 30-05-2026 (Oficio 089-2026-GG-LINFA-2026) por incumplir requisitos; Nacional de Mollendo y Valle Sagrado con suspensión transitoria en julio de 2026; deducción de puntos a UTC (Liga 1 2026, deudas); licencia suspendida a CD Moquegua en 2026 (titular de ESPN, no abierto). **Revisión 2026-12-19:** la suspensión de Nacional de Mollendo y Valle Sagrado fue la provisional del 17 al 19 de junio (ver punto 5), no de julio; sigue sin fila propia.
11. **Fuera del alcance pero relacionado:** en enero de 2022 el TAS devolvió a Binacional y a Universidad San Martín a la Liga 1 2022 (es.wikipedia Liga1_2022, «Devuelto por resolución»); eso no mueve ninguna plantilla de 2022 a 2026.
12. **Ingresos de Liga 3 y de Liga 2 desde Copa Perú:** solo Wikipedia (es y en) más extractos de búsqueda; confianza media. No abrí los reglamentos de la Copa Perú ni del Torneo de Reservas. Comerciantes FC (ingreso a Liga 2 2023) se apoya en una sola página. **Revisión 2026-12-19:** Comerciantes FC confirmado en 2022; el resto de los ingresos desde la Copa Perú sigue sin verificar (pendiente, igual que los reglamentos de la Copa Perú 2024).
13. **Fin de temporada 2026:** las filas de ascensos y descensos de Liga 1, 2 y 3 de 2026 se apoyan en Wikipedia (revisiones de 2026-12-15) y prensa del 2026-10 al 2026-12; la Liga 3 2026 terminó el 14-12-2026. El octavo descendido de Liga 3 (ADT B) lo da la tabla final de Wikipedia; la prensa del 07-10-2026 aún no lo había definido.
14. **Partido de Liga 3 2025 con «Juan Pablo II College»** (mencionado en el documento de estructura): ese club jugaba la Liga 1 2025; no figura entre los 37 de la Liga 3 2025 de ninguna Wikipedia. Parece un error de origen; no investigado. **Revisión 2026-12-19:** cerrado: era Universitario 3-0 Juan Pablo II College de la Liga 1 2025, ya excluido de la Liga 3 en `competiciones_partidos.csv`.
15. **Liga 1 2025, tercer descenso:** Wikipedia cuenta tres descensos (Ayacucho FC, Alianza Universidad, Binacional «descalificado»); el CSV registra los dos deportivos como `descenso` y Binacional como `expulsion`.

## Fuentes más usadas

es.wikipedia (Liga1/Liga2/Liga3 2022-2026), en.wikipedia (2025 Liga 1, 2024 Liga 2, 2025 y 2026 Liga 3), Futbolperuano.com, La República, Infobae, ESPN, RPP, Depor, Ovación, Andina, Diario Correo, Diario El Pueblo, Caretas, Libero, El Peruano.

