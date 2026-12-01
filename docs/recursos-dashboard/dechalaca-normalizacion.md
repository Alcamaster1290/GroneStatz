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

## Marcadores verificados

El marcador sale del titular de la ficha, y el titular puede estar equivocado: «Cantolao 2 - Santos FC 1» era en realidad 1-2 (la hoja, la descripción de la ficha y Wikipedia coinciden) y «Cantolao 6 - 0 Binacional» era 8-0. Cuando se verifica el resultado con otra fuente se anota en `datos-de-apoyo/dechalaca_marcadores_corregidos.csv` (`league, season, match_uid, goles_local, goles_visitante, evidencia`); `scrape` y `reparse` lo aplican, y el partido lleva una nota `marcador corregido` en `parse_notes`.

La otra fuente es Wikipedia o, desde 2022, los datos de SofaScore que ya trae el proyecto (`<temporada>/curated/matches.parquet` y `player_match.parquet`). Solo se corrige cuando esa fuente coincide con los goles que lista la hoja, no por sí sola: así Huancayo-Municipal de 2022 pasó de 2-2 a 2-1 y Alianza Universidad-Cienciano de 2025 de 0-2 a 0-3 (SofaScore, la hoja y, en el primero, el artículo daban lo mismo). Si SofaScore y el titular coinciden y es la hoja la que no lista algún gol (Cusco-Garcilaso de 2024, cuya hoja viene casi vacía), el marcador es correcto y el error se queda como defecto de la hoja.

Para señalar un titular dudoso, el error `goles_vs_marcador` añade que «el titular podría estar equivocado» cuando los goles que cuenta el artículo coinciden con los de la hoja y no con el titular. No hay un aviso aparte por contradecir al artículo: lo lee bien en el 86 % de los partidos y coincide con el titular en el 98 % de esos, pero en todas las discrepancias que quedaban (15 de 1.449) el titular y la hoja estaban de acuerdo, es decir, se equivocaba el artículo (grupos separados con `:`, clubes mal escritos, un gol omitido).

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
