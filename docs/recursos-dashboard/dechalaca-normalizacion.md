# Normalización de lo extraído de DeChalaca

Las fichas no traen identificadores: un jugador, un técnico o un partido es texto escrito a mano en una hoja de cálculo. Después de parsear cada ficha, `build_parquets` (con `normalize.py` y `quality.py`) les da claves estables y comprueba que las tablas se relacionen bien. Se corre sola con `scrape` y `reparse`; `reparse` vuelve a procesar lo ya descargado **sin red**.

## Qué se escribe (en `gronestats/data/<liga>/<temporada>/dechalaca/curated/`, fuera de git)

| Archivo | Contenido |
|---|---|
| `matches`, `goals`, `lineups`, `cards` | Las columnas de siempre más `match_uid`; en `matches`, también `fecha_iso`, `dia_semana_ok`, `match_key` las claves y nombres normalizados de los técnicos, `walkover` (resuelto de oficio) y `articulo_goles_local` / `articulo_goles_visitante` (los goles que cuenta el artículo, vacíos si no se pudieron atribuir); en las demás, `player_key` y `jugador_display` |
| `players` | Un jugador por club: clave, nombre mostrado, grafías vistas, dorsales y partidos |
| `coaches` | Un técnico por clave: nombre, grafías, clubes (puede tener varios) y primera y última fecha |
| `quality_report.csv` | Una fila por problema: `severity` (`error` / `warn`), `check`, `match_uid`, `detail` |
| `players_review.csv` | Parejas de jugadores parecidos que NO se unieron solas, con dorsales y partidos como evidencia |

## Claves

- **Partido.** El slug de la ficha no es identidad: puede repetirse entre fases (`match_uid` = fase + slug evita pisar archivos y mezclar tablas) y puede cambiar (`en-vivo-…` pasa a `final-…`). La identidad del partido es `match_key` = fecha ISO + clubes normalizados, y es la que sirve para cruzar con el bundle web.
- **Persona (jugador o técnico).** Clave = las palabras del nombre sin tildes, en minúscula, sin puntuación y ordenadas, de modo que `Gallardo, Giordan`, `Gallardo Giordan` y `Giordan Gallardo` coinciden. Para jugadores la identidad es el par club + clave; un técnico se identifica sin club porque cambia de equipo. El nombre mostrado es la grafía más frecuente (a igualdad, la que lleva tildes) pasada de `Apellido, Nombre` a `Nombre Apellido`.
- **Erratas de letras** (`Whilder` / `Wildher` / `Torrres`) **no se unen solas**: aparecen en `players_review.csv`. Dos grafías que juegan el mismo partido del mismo club son personas distintas y nunca se sugieren. La decisión se anota en `datos-de-apoyo/dechalaca_alias_jugadores.csv` (`club, variante, canonico, evidencia`), y se aplica en la siguiente corrida.

## Alias de jugadores y técnicos (Liga 2 y Liga 3)

`players_review.csv` lista las parejas de grafías de un club que podrían ser la misma persona (nunca las que juegan juntas un partido). `alias_proposals.propose_aliases` decide cuáles se unen solas con una regla de alta precisión y deja el resto en `datos-de-apoyo/dechalaca_alias_jugadores_pendientes.csv`, ordenado por impacto (partidos de las dos variantes). Se une una pareja cuando se cumplen las tres:

1. mismo club y temporada, parecido de las claves >= 0,88;
2. las claves difieren en una sola palabra y la diferencia es una errata tipográfica: letras cambiadas de sitio (`Whilder` / `Wildher`), una letra repetida de más o de menos (`Jeferson` / `Jefferson`), grafía fonética (`h`, `y`/`i`, `k`/`c`, `z`/`s`, `v`/`b`; `Brian` / `Bryan`, `Fabricio` / `Fabrizio`) o una letra interna de más o de menos (`Airthon` / `Airlthon`), esta última solo con un dorsal en común como apoyo (el dorsal nunca decide solo);
3. no coinciden jamás en un partido del mismo equipo, ni siquiera por medio de otro miembro del grupo al que se unirían (ni en ninguna otra temporada ya descargada).

No se unen solos: una letra sustituida por otra (`Rojas` / `Rosas`), una letra de más o de menos en un extremo de la palabra (`Marco` / `Marcos`, `Ángel` / `Ángelo`), varias palabras distintas (`José Mauricio` / `José`) ni lo que no cumple el punto 3. Las uniones entran como filas de `dechalaca_alias_jugadores.csv` con la evidencia en texto. Un alias vale también para un goleador que no sale en ninguna alineación de su club con esa grafía (`attach_player_keys` lo aplica antes de caer a la clave propia).

Los técnicos tienen su propia tabla, `datos-de-apoyo/dechalaca_alias_tecnicos.csv` (`club, variante, canonico, evidencia`): el alias solo vale en los partidos de ese club, porque un técnico se identifica sin club y un homónimo de otro club no debe unirse (`Góngora` / `Guido Góngora` en Corazón de León, Liga 3 2026).

## Nombres de club (Liga 2 y Liga 3)

El sitio escribe un mismo club de varias formas y, como los jugadores se resuelven por el club escrito, sin esto un jugador se parte entre las variantes. `datos-de-apoyo/dechalaca_alias_clubes.csv` (`liga, variante, club, evidencia`) las unifica: `build_parquets` aplica el alias a `local`, `visitante` y al `equipo` de goles, alineaciones y tarjetas antes de resolver jugadores, y el staging conserva lo que escribió el sitio. Los alias de jugadores y los dorsales sin asignar valen con cualquier grafía del club. Cada liga tiene sus filas (`Municipal` es Deportivo Municipal en Liga 2 y 3, pero en Liga 1 no se toca), y un nombre sin alias se deja como viene. El nombre del club es el de Wikipedia; `Los Chankas` reúne `Santa Rosa`, `Chankas` y `Chankas CYC` (el club se renombró el 19-08-2021).

## Marcadores verificados

El marcador sale del titular de la ficha, y el titular puede estar equivocado: «Cantolao 2 - Santos FC 1» era en realidad 1-2 (la hoja, la descripción de la ficha y Wikipedia coinciden) y «Cantolao 6 - 0 Binacional» era 8-0. Cuando se verifica el resultado con otra fuente se anota en `datos-de-apoyo/dechalaca_marcadores_corregidos.csv` (`league, season, match_uid, goles_local, goles_visitante, evidencia`); `scrape` y `reparse` lo aplican, y el partido lleva una nota `marcador corregido` en `parse_notes`.

La otra fuente es Wikipedia o, desde 2022, los datos de SofaScore que ya trae el proyecto (`<temporada>/curated/matches.parquet` y `player_match.parquet`). Solo se corrige cuando esa fuente coincide con los goles que lista la hoja, no por sí sola: así Huancayo-Municipal de 2022 pasó de 2-2 a 2-1 y Alianza Universidad-Cienciano de 2025 de 0-2 a 0-3 (SofaScore, la hoja y, en el primero, el artículo daban lo mismo). Si SofaScore y el titular coinciden y es la hoja la que no lista algún gol (Cusco-Garcilaso de 2024, cuya hoja viene casi vacía), el marcador es correcto y el error se queda como defecto de la hoja.

Para señalar un titular dudoso, el error `goles_vs_marcador` añade que «el titular podría estar equivocado» cuando los goles que cuenta el artículo coinciden con los de la hoja y no con el titular. No hay un aviso aparte por contradecir al artículo: lo lee bien en el 86 % de los partidos y coincide con el titular en el 98 % de esos, pero en todas las discrepancias que quedaban (15 de 1.449) el titular y la hoja estaban de acuerdo, es decir, se equivocaba el artículo (grupos separados con `:`, clubes mal escritos, un gol omitido).

## Correcciones automáticas de la hoja

Justo después de leer cada hoja, `parse_ficha_sheet` corrige defectos que el reporte de calidad ya marcaba como error (`repair.py`, y `_resolve_scorers` en `ficha_sheet.py` para los nombres). Solo actúan cuando la evidencia es unívoca, cada cambio queda en `parse_notes` y en `review_manual.csv` (nada se corrige en silencio) y lo dudoso se deja como estaba para que el reporte lo siga señalando.

| Defecto de la hoja | Corrección | No se toca si |
|---|---|---|
| Nota fuera de 0-20 (133, 21) | se deja vacía: no se adivina la que quiso poner | |
| El mismo jugador dos veces en su club (titular y otra vez en el banco, o la fila copiada) | se conserva la fila que más cuenta (titular o con cambios, luego con nota) y se descarta la repetida con el mismo dorsal o la de banca sin cambios ni nota (una nota indica que jugó) | dos filas que jugaron con dorsales distintos: en Cantolao 2021 `Sánchez, Christián` con el 3 era Arón Sánchez (el 3 de los demás partidos), no una fila repetida de Christian |
| Goleador con nombres de pila de más o de menos (`Rodríguez, Marco Aldair` / `Rodríguez, Aldair`), o con un nombre de pila de las mismas letras en otro orden (`Valera. Áxel` / `Valera, Álex`) | se asocia al jugador de la alineación de su club | hay dos candidatos, el goleador trae una sola palabra o los nombres de pila son otros (`Rojas, Renato` / `Rojas, Fabio`) |
| Gol acreditado a un equipo cuyo goleador juega en el rival | autogol sin marcar si el marcador cuadra con los goles como están; gol del equipo del goleador (anotado en la columna equivocada) si el marcador solo cuadra así | el marcador cuadra de las dos formas o de ninguna |

Lo que NO se corrige solo: quien sale sin haber entrado en el bloque de suplentes. Parece un titular mal ubicado, pero SofaScore lo refutó en 12 de los 13 casos que permite contrastar (2022-2026): la hoja tenía al revés la entrada y la salida de un cambio, o se perdió la entrada del suplente, y ascenderlo daría un titular falso (Cristal 2022: Hohberg «sale» en el 61 y jugó 29 minutos). Esos partidos siguen con 9 o 10 titulares en el reporte hasta revisarlos a mano.

El marcador decide en el último caso, así que depende de que el titular sea el correcto (ver «Marcadores verificados»).

## Comprobaciones (`quality_report.csv`)

Error: equipo que no juega ese partido; goles por equipo distintos del marcador (no solo la suma); goleador o tarjeta de alguien que no está en la alineación del mismo equipo; titulares fuera de 10–11; el mismo jugador dos veces; minutos mayores de 130 o entrada posterior a la salida; nota fuera de 0–20; más de dos amarillas; fecha ilegible; partido repetido en dos fichas; un técnico dirigiendo a dos clubes el mismo día.
Aviso: 10 titulares; cambios cuyas entradas y salidas no cuadran; dorsal repetido en el equipo; día de la semana que no coincide con la fecha; fecha fuera de la temporada (del 1 de enero de la temporada al 31 de marzo del año siguiente: delata una ficha mal etiquetada en el índice, como los dos partidos de mayo de 2026 que dechalaca lista en «Liga1 2025 - Definiciones»); partido sin técnico.

## Cosas que la auditoría encontró en Liga 3 2025

- La tabla de goles se leía como cambios y marcaba a los goleadores como suplentes (3 de 21 partidos con titulares mal).
- Un nombre de la tabla de cambios con errata (`Lucc/a`) perdía el cambio: ahora se asocia por parecido, solo si hay un único candidato en el mismo equipo, y queda anotado en `review_manual.csv`.
- Con partidos sin goles, la leyenda que sigue a los cambios (`Capitán`, `MIN`, `Tarjeta amarilla`) se leía como cambios.
- Un JSON de una versión anterior (nombre con tilde) quedaba junto al nuevo y duplicaba un partido.
- Los índices paginan de a 50 partidos y solo se leía la primera página (ver `dechalaca-catalogo.md`).
- 16 pares de grafías del mismo jugador; 5 se resolvieron con alias y queda 1 por revisar (Mesías, dorsales 12 y 1).
- El dorsal no es único dentro de un equipo (un 18 repetido en la fuente): solo avisa.

## Alias de jugador: candidatos y reglas (2026-12-06)
- **Generador de candidatos:** `gronestats/scrapers/dechalaca/alias_candidates.py` lista los pares que quedan sin resolver (el generador anterior, `alias_proposals`, solo lee `players_review.csv` y pide un parecido de 0,88). Un par es candidato si es del mismo club y liga, comparten al menos una palabra o un parecido de 0,88, tienen el mismo dorsal en alguna temporada común y nunca juegan el mismo partido del club.
- **Clasificación:** A (mismo jugador) exige dorsal compatible en cada temporada común, una variante ortográfica del nombre (letras contiguas cambiadas, letra repetida, grafía fonética, letra interna de más o de menos, hipocorístico de una tabla corta, dos palabras escritas juntas) o un subconjunto exacto del nombre largo, y el veto de SofaScore en Liga 1 (ids distintos u homónimos). B (distinto jugador) es coincidir en un partido o tener dorsales distintos y estables. C (duda) es todo lo demás: **no se aplica**.
- **Pendientes:** los pares en duda se guardan en `dechalaca_alias_jugadores_pendientes.csv`, ordenados por impacto; no se pierden entre rondas.
- **Un alias vale para todas las grafías del club en cada liga** (en Liga 3 «Melgar» es alias de «FBC Melgar B»): por eso una fila de Melgar también actúa en su reserva. `tests/test_dechalaca_alias_chains.py` busca cadenas después de aplicar los alias de club de cada liga.


## Ronda 6 (2026-12-06): dudas de identidad resueltas con SofaScore y borrado por minutos

- **Con SofaScore (solo Liga 1, 2022-2026, partidos cruzados por fecha y alineación):** el dorsal de cada variante en cada partido apunta a un id de SofaScore. Si las dos variantes apuntan al mismo id (≥ 90 % de los cruces, ≥ 3 cruces en total y apellido igual o casi igual) se agrega el alias; 8 filas nuevas en `dechalaca_alias_jugadores.csv` (Castillo, Toledo, Salinas, Da Silva, De la Cruz, Rasmussen, Sosa, Villalta) y 6 alias antiguos reapuntados para no formar cadenas. Guzmán Piero y Guzmán Williams quedan como **distintos** (cada uno apunta a un id propio). Liga 2, Liga 3 y 2020-2021 de Liga 1 no tienen SofaScore local: no se pudo comparar.
- **Borrado:** `dechalaca_jugadores_excluidos.csv` (`liga,club,jugador,minutos,motivo`) lista a los jugadores en duda sin resolver con menos de 90 minutos en total en la liga; `build_parquets` los quita de las alineaciones antes de unir variantes (`drop_excluded_players`). Se exceptúan los que tienen goles o tarjetas (borrarlos dejaría un gol o tarjeta sin jugador). Para deshacer un borrado: quitar la fila y repetir `reparse`.
- Lo que sigue en duda está en `dechalaca_alias_jugadores_pendientes.csv`: pares con las dos variantes sobre 90 minutos o con una protegida por goles o tarjetas.
