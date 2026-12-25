# Movimientos de clubes: ascensos, descensos, retiros, expulsiones y reposiciones

Escrito el 2026-12-16. Diseño aprobado por Alvaro el mismo día (enfoque híbrido: tabla con fuente y validador). Siguiente paso: su revisión de este documento y luego el plan de implementación.

## 1. Qué se quiere

Que la web muestre con claridad, entre ligas y a lo largo de los años:

- qué clubes **ascendieron** y cuáles **descendieron**;
- cuáles fueron **repuestos** (jugaron en una liga que no ganaron en la cancha), **retirados**, **expulsados** o **descalificados a mitad de torneo**;
- y que el **calendario de partidos de cada torneo** cuente qué pasó con los cruces de esos clubes en vez de dejarlos desaparecer o parecer pendientes.

## 2. Alcance

Dentro: todo lo que hoy está en la web: Liga 1 2022-2026, Liga 2 2023-2026 y Liga 3 2025-2026. Para explicar quién entró en el primer año de cada liga, la tabla de movimientos puede incluir filas del año anterior (por ejemplo, los ascensos de Liga 2 2022 que explican la plantilla de Liga 1 2023), aunque esa temporada no tenga página.

Fuera de esta entrega: los próximos partidos (`fixtures`), una página propia de «línea de años por liga» (la trayectoria dentro de la ficha de cada club sí entra), la Copa Perú y la promoción de ascenso (siguen pendientes aparte; hasta entonces los clubes que vienen o van a ellas se registran con origen o destino «fuera»).

## 3. Lo medido antes de diseñar (2026-12-16)

- **Clubes entre ligas.** El bundle de competiciones trae el id de SofaScore (`team_id`) de **66 de los 70 clubes** de Liga 2 y 3. Ese id es la llave para seguir a un club de una liga a otra. Los 4 sin id se resuelven a mano.
- **Plantillas de Liga 1** (clubes con algún partido): 19, 19, 18, 19 y 18 en 2022 a 2026. Lo que se deduce por diferencia entre años ya cuenta casos reales, por ejemplo Binacional: sale tras 2023, vuelve en 2025 y no está en 2026. También marca entradas que no se explican con los datos del proyecto (por ejemplo Deportivo Garcilaso en 2023): son justo lo que el validador debe pedir que se verifique, no algo que se publique.
- **Estado de los partidos de Liga 1.** La columna `status` de la tabla `matches` del bundle web está vacía en 2024 y casi toda en 2025 (solo traen estado 5 partidos anulados de Binacional y 1 adjudicado); en 2022, 2023 y 2026 sí está. Es una inconsistencia que el calendario debe corregir.
- **Liga 2 y 3.** La tabla `matches` marca `walkover` en 79 partidos (Liga 2: 4, 10, 0 y 18 en 2023 a 2026; Liga 3: 20 y 27 en 2025 y 2026) y `has_sheet` falso en 79 más. Los cruces que nunca se jugaron porque el club salió no existen como filas: solo se cuentan en `groups.n_expected` (el documento de estructura estima 120 partidos que faltan en las 9 temporadas de Liga 2 y 3).
- **Hechos ya documentados con fuente** en `docs/recursos-dashboard/ligas-2-y-3-estructura-wikipedia.md` y `datos-de-apoyo/competiciones_huecos.csv`: ascensos y descensos de Liga 2 de 2020 a 2026, los descensos administrativos de Juan Aurich y Unión Huaral (2024), FC San Marcos retirado (2026), Rauker FC y Diablos Rojos (2025), Corazón de León descalificado (2026), Defensor Arguedas y Sporting Company excluidos por la LINFA (2026), la licencia revocada a Deportivo Municipal (2024) y Alfonso Ugarte (2023, walkovers). Las líneas marcadas «[resumen]» en ese documento **no están verificadas** y no pasan a la tabla sin comprobarse.

## 4. Datos

### 4.1 `club_seasons` (derivada, en el bundle)
Una fila por club, liga y temporada: `liga`, `season`, `club_id` (el `team_id` de SofaScore, o el `club_key` si falta), `name`, `n_matches`, `first_date`, `last_date`. Sale de los partidos de Liga 1 y de las plantillas por grupo de Liga 2 y 3. Un mapa manual (`datos-de-apoyo/club_identidad.csv`: `club_key`, `club_id`, `nota`) resuelve los clubes sin `team_id` y los que cambiaron de nombre y de identificador entre años (por ejemplo UCV Moquegua → Deportivo Moquegua), para que el club se siga entre temporadas.

### 4.2 `movimientos_clubes.csv` (a mano, con fuente, en `docs/recursos-dashboard/datos-de-apoyo/`)
Una fila por movimiento:

| columna | contenido |
|---|---|
| `club_id` | como en 4.1 |
| `liga` | liga en la que ocurre el hecho (`liga-1`, `liga-2`, `liga-3`) |
| `temporada` | edición del movimiento: la que el club deja (`fin_de_temporada`, `a_mitad_de_torneo`), la que **no juega** (`antes_del_torneo`) o su primera en la liga de destino (`reposicion`, `ingreso`, que además explican su salida de la liga de origen) |
| `tipo` | `ascenso`, `descenso`, `descenso_administrativo`, `reposicion`, `retiro`, `expulsion`, `descalificacion`, `licencia_revocada`, `ingreso` (entra desde fuera de las tres ligas) |
| `momento` | `antes_del_torneo`, `a_mitad_de_torneo`, `fin_de_temporada` |
| `fecha` | la del hecho, o vacía si no consta |
| `desde_liga`, `hacia_liga` | `liga-1`, `liga-2`, `liga-3` o `fuera` |
| `motivo` | texto corto y neutral, apto para mostrarse en la web |
| `partidos_afectados` | cruces que cambian de estado por este movimiento (ver 6) |
| `fuentes` | al menos una, con enlace y fecha de consulta |
| `confianza` | `alta` (fuente oficial o dos fuentes independientes), `media` (una fuente fiable) o `baja` |

Definiciones: **reposicion** = el club juega en una liga que no ganó en la cancha por una decisión administrativa o por la baja de otro; **retiro** = el club deja el torneo por voluntad propia; **expulsion** = lo saca el organizador (LINFA, LFP, FPF); **descalificacion** = sale por aplicar una regla (por ejemplo, el segundo walkover); **licencia_revocada** = pierde la licencia y, con ella, su lugar.

### 4.3 Validador
Cruza 4.1 con 4.2 y escribe sus resultados en el bundle:

- **V1**: todo club que está en una liga un año y no al siguiente (o al revés) debe tener un movimiento; si no, aparece como **«sin explicar»** en `known_gaps` y nunca se calla.
- **V2**: un `ascenso` o `descenso` debe verse en la liga destino al año siguiente.
- **V3**: un `retiro`, `expulsion`, `descalificacion` o `licencia_revocada` no ocurre al fin de la temporada, cita los partidos afectados si es a mitad de torneo, y su `fecha` cae dentro de la temporada de la liga (entre su primer y su último partido registrados).
- **V4**: toda fila tiene motivo, fuente y confianza (si falta una, es error) y el motivo no nombra la fuente de los datos de la web. La web muestra `alta` y `media`; `baja` se queda fuera y entra en `known_gaps`.
- **V5**: cada `club_id` existe; no hay filas duplicadas.
- **V6**: los partidos citados como anulados o adjudicados existen en `resultados_oficiales.csv` o `competiciones_partidos.csv`.

Un fallo de V2 a V6 impide publicar el release; V1 solo avisa. El validador solo corre cuando existe `movimientos_clubes.csv`.

## 5. API

- `GET /v1/movimientos?liga=&season=`: los movimientos de esa liga y temporada, agrupados en subieron, bajaron, salieron durante el torneo y repuestos; cada uno con club, motivo, fecha y los cruces afectados.
- `GET /v1/clubs/{club_id}/trayectoria`: sus años en cada liga, en orden, con los movimientos entre ellos.
- Cada partido de las listas existentes gana `calendar_status` (ver 6). El motivo lo une la web con los movimientos (por `partidos_afectados`, o por club y temporada); la API no cruza los dos bundles.

Los textos de la API no nombran la fuente de datos (decisión ya tomada para la web pública).

## 6. Calendario de partidos

Estado único para todas las ligas y temporadas: `played`, `awarded` (W.O. o 3-0 de oficio), `annulled` y `postponed`.

- **Liga 1:** `calendar_status` se deriva en la API del estado y del marcador (2024 y 2025 no traen `status`: con marcador, `played`); el `status` crudo no se reescribe.
- **Liga 2 y 3:** `walkover` pasa a `awarded`. Los partidos que un club retirado o descalificado no jugó **ya existen como filas** (`add_walkovers` en `competitions_build.py`: victoria 3-0 del rival, sin ficha y sin fecha), así que no se crean filas nuevas. Lo que se añade es el motivo: la web une cada W.O. con el movimiento del club. Los cruces sin W.O. que nadie suma (por ejemplo Binacional–Municipal 2024) siguen como huecos explicados en `competiciones_huecos.csv`.
- **No cambia** la forma de calcular las tablas de posiciones (ya incluyen anulados, adjudicados y sanciones); solo se explican en pantalla.

## 7. Web

- **Bloque «Movimientos» por liga y temporada**: subieron, bajaron, salieron durante el torneo y repuestos; cada club con su motivo y su fecha.
- **Insignias en las tablas y en las fichas de club**: ▲ subió, ▼ bajó, ✖ salió durante el torneo, ↺ repuesto, con texto accesible y sin depender solo del color.
- **Ficha del club**: su trayectoria por años y ligas, con los movimientos entre ellos.
- **Listas de partidos**: los cruces `awarded` y `annulled` se ven con su estado y, si un movimiento los explica, su motivo («3-0 de oficio: el club se retiró el 14-07»).
- Nada de lo público nombra la fuente de los datos. Las fuentes de cada movimiento viven en el CSV y en los documentos.

## 8. Verificación de los hechos

Un agente investigador verifica cada fila contra Wikipedia en español e inglés y prensa, y anota fuente y confianza; otro agente, distinto, la revisa en frío con la tabla y una rúbrica escrita antes. Casos de oro que deben quedar bien contados, cada uno con su prueba: Binacional (2025: vuelta a Liga 1, salida a mitad del Clausura, 5 partidos anulados), Juan Aurich y Unión Huaral (2024, descenso administrativo), Deportivo Municipal (2024, licencia revocada), Alfonso Ugarte (2023, walkovers), Rauker FC (2025), FC San Marcos, Corazón de León, Defensor Arguedas y Sporting Company (2026).

## 9. Pruebas

- Pytest del validador (cada regla con un caso que pasa y uno que falla), de las tablas derivadas y de los endpoints sobre un bundle de juguete.
- Pruebas de los casos de oro sobre los datos reales.
- Jest de la presentación y de los textos (ninguno nombra la fuente; `scripts/check_links.py` ya lo vigila).
- Medición en navegador a 390, 768 y 1280 px de ancho (posiciones, anchos y desbordes en el DOM) de las tablas con insignias, del bloque y de la lista de partidos.
- Suite completa de Python y de Jest antes de cada commit.

## 10. Fases y reparto

1. **Hechos:** investigador + revisor en frío → `movimientos_clubes.csv`.
2. **Datos y API:** `club_seasons`, validador, estados de partido, endpoints, esquema del bundle.
3. **Web:** bloque, insignias, ficha y lista de partidos.
4. **Cierre:** crítico en frío sobre el conjunto, suite completa, medición en navegador y commits por partes.

Las fases 2 y 3 dependen de la 1 solo para los datos reales; se desarrollan con un CSV de juguete en paralelo.

## 11. Riesgos y lo que no está verificado

- La fuente principal es Wikipedia; las líneas «[resumen]» del documento de estructura hay que comprobarlas. Algunos hechos solo tendrán confianza `media`.
- Las entradas inexplicadas de Liga 1 (por ejemplo Deportivo Garcilaso en 2023) pueden ser un cambio de id entre temporadas y no un movimiento real: se comprueba antes de publicar.
- Los 4 clubes de Liga 2 y 3 sin `team_id` hay que mapearlos a mano.
- Unir cada W.O. o partido anulado con su movimiento depende de que `partidos_afectados` cite bien el cruce (`slug` en Liga 2 y 3, `match_id` en Liga 1).
- No se mide aún cómo se ven hoy estos casos en la web; es lo primero que se hace en la fase 3, antes de cambiar nada.
