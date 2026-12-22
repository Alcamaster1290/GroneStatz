# Pestañas «Clubes» y «Jugadores» en Liga 2 y Liga 3 — contrato y plan

> **Para quien construye:** este documento es la ÚNICA fuente del contrato entre la API y la web. Si algo no encaja con los datos reales, no lo cambies por tu cuenta: dilo en tu informe y lo resuelve quien integra. Ejecutan: un constructor de la API, un constructor de la web (en paralelo, sin pisarse archivos), un crítico en frío después; el asistente integra, reinicia la API y verifica en el navegador.

**Objetivo.** Liga 2 y 3 hoy tienen Tabla, Partidos, Estadísticas de Torneo y Estado. Liga 1 tiene además Jugadores y páginas de equipo. Se añaden dos pestañas a la barra de Liga 2 y 3: **Clubes** (índice de los clubes de la temporada, con enlace a la página de cada club, que ya existe) y **Jugadores** (lista de la temporada con búsqueda, filtros y orden, y una ficha por jugador).

**Fuera de alcance (no lo hagas):** fotos de jugadores (no hay ids numéricos en Liga 2 y 3), comparador, simulador, Score Perú, edad y nacionalidad (no hay dato), posiciones, cualquier cambio en Liga 1, cualquier tabla nueva en el paquete de competiciones (todo se calcula con las tablas actuales: **no hay reconstrucción del paquete**, solo reiniciar la API).

## 1. Decisiones de diseño (cerradas)

1. **Identidad del jugador:** la pareja `(player_key, club_key)` dentro de una liga, igual que en Estadísticas de Torneo. `player_key` es el nombre normalizado, apellido primero y sin tildes (p. ej. `catashunga junior`); no hay documento de identidad, así que dos personas con el mismo nombre en clubes distintos son dos jugadores. La ficha lo dice (§3.3 `same_name`).
2. **Mismas cifras que Estadísticas de Torneo.** La lista usa el MISMO marco de datos que esas tablas (`player_tables.competition_player_frame`, con su memoria por release), no una segunda lógica. Partidos, titularidades, minutos, goles, autogoles, amarillas y rojas son idénticos; una prueba lo exige. Los minutos son estimados con la ficha (90 por partido sin el añadido; expulsado sin minuto de salida cuenta hasta el final) y se dice en la nota (`COMP_MINUTES_NOTE`).
3. **Nota media.** `lineups.rating` (la nota por jugador de la ficha, en la escala `SCALE` de `competitions.py`) promediada sobre los partidos jugados que la traen; siempre con su `rating_n`. Nunca se rellena una nota que falta.
4. **Cada temporada es una vista.** La pestaña respeta el año elegido arriba. La ficha lista además las otras temporadas del mismo jugador-club en esa liga.
5. **Sin fuentes en textos públicos.** Ningún texto de la web ni de la API nombra SofaScore, DeChalaca ni Transfermarkt.
6. **Versión móvil: NO se verifica** (regla del dueño: se hace una sola vez al final, con el sitio desplegado y con usuarios). Se puede escribir CSS responsivo con criterio, sin medirlo en móvil.

## 2. Contrato de la API (`/v1/competiciones/{liga}/{temporada}/…`)

`liga` ∈ `liga-2`, `liga-3` (el `Liga` enum existente). Errores como el resto del router: `NotFound` → 404, `Invalid` → 422. Los clubes se devuelven con `release.club(key)` (clave, nombre, color, escudo), igual que en `club_view`.

### 2.1 `GET /clubes`
```json
{ "liga": "liga-2", "season": 2026, "nota_escala": "<SCALE>",
  "clubs": [ {
    "club": {"key": "...", "name": "...", "color": "...", "crest": "..."},
    "groups": [ {"phase": "...", "phase_name": "...", "group": "...", "name": "...", "pos": 3, "pj": 18, "pts": 30, "gf": 28, "gc": 20, "dg": 8} ],
    "record": {"pj": 22, "g": 10, "e": 5, "p": 7, "gf": 33, "gc": 25, "pts": 35},
    "players_used": 27,
    "top_scorer": {"player_key": "...", "player": "...", "goals": 9},
    "yellow": 41, "red": 3
  } ] }
```
- `groups[]` trae además `kind`, `pg`, `pe`, `pp`, `adj_pts` y `adj_note` (los mismos campos que `club_view`, para que la igualdad sea exacta); la web puede ignorarlos. `nota_escala` en estas tres rutas vale «nota de la ficha (0-20)» (sin nombrar la fuente).
- Orden: por nombre del club sin tildes. `record` y `groups` salen de las MISMAS reglas que `club_view` (no una versión distinta): una prueba compara cada club con `club_view`. `top_scorer` es `null` si nadie marcó (los autogoles no cuentan). Se calcula en bloque (no llames a `club_view` club por club).

### 2.2 `GET /jugadores`
Parámetros (todos opcionales): `q` (≤ 40 caracteres, busca sin tildes ni mayúsculas dentro del nombre), `club` (club_key), `orden` ∈ `minutos|partidos|titularidades|goles|amarillas|rojas|nota|nombre` (por omisión `minutos`), `dir` ∈ `asc|desc` (por omisión `desc`, salvo `nombre` que es `asc`), `min_minutos` (entero 0 a 5000, por omisión 0), `pagina` (1 a 100000, por omisión 1; una mayor que la última devuelve la lista vacía), `limite` (1 a 100, por omisión 50). Un valor fuera de rango o desconocido → `Invalid` (422), nunca se corrige en silencio; un `club` que no juega esa temporada → 404.
```json
{ "liga": "liga-2", "season": 2026, "nota_escala": "<SCALE>",
  "filters": {"q": "", "club": null, "orden": "minutos", "dir": "desc", "min_minutos": 0},
  "page": {"page": 1, "limit": 50, "total": 541, "pages": 11},
  "clubs": [ {"key": "...", "name": "..."} ],
  "players": [ {
    "key": "catashunga junior", "name": "Catashunga Junior",
    "club": {"key": "...", "name": "...", "color": "...", "crest": "..."},
    "shirt": 9, "matches": 20, "starts": 18, "minutes": 1650, "goals": 7, "own_goals": 0,
    "yellow": 3, "red": 0, "rating_avg": 6.4, "rating_n": 17 } ],
  "notes": ["…minutos estimados…", "…un jugador es la pareja jugador-club…"] }
```
- `clubs` = los clubes de esa temporada (para el selector), por nombre. `players` = solo quien jugó al menos un partido (`matches > 0`); `total` cuenta los que pasan los filtros. `shirt` = el dorsal más usado esa temporada (empate: el más reciente), `null` si no hay. Una `q` sin letras ni cifras (solo símbolos) no coincide con nadie: total 0. Empates de orden: luego `nombre`, luego `club`, para que la paginación sea estable. `nota` ordena con los nulos al final en los dos sentidos. Las notas (`notes`) reutilizan `player_tables.COMP_NOTES`/`COMP_MINUTES_NOTE` donde apliquen.

### 2.3 `GET /jugadores/{club}/{player_key}`
```json
{ "liga": "liga-2", "season": 2026, "nota_escala": "<SCALE>",
  "player": {"key": "catashunga junior", "name": "Catashunga Junior"}, "club": {...}, "shirt": 9,
  "summary": {"matches": 20, "starts": 18, "minutes": 1650, "goals": 7, "own_goals": 0, "yellow": 3, "red": 0, "rating_avg": 6.4, "rating_n": 17, "points_on": 31, "ppm": 1.55},
  "matches": [ {
    "slug": "…", "date": "2026-03-01", "phase": "…", "group": "…", "condition": "local|visita",
    "rival": {...club...}, "gf": 2, "gc": 1, "result": "G|E|P|null", "walkover": false,
    "starter": true, "minutes": 90, "minute_in": null, "minute_out": null, "rating": 6.8,
    "goals": [ {"minute": 34, "own_goal": false} ], "cards": [ {"kind": "amarilla", "minute": 60} ] } ],
  "seasons": [ {"season": 2025, "current": false, "matches": 12, "starts": 9, "minutes": 880, "goals": 2, "yellow": 1, "red": 0, "rating_avg": 6.1, "rating_n": 10} ],
  "same_name": [ {"club": {...}, "season": 2024, "matches": 5, "minutes": 300} ],
  "notes": ["…"] }
```
- `matches`: solo los partidos que jugó, por fecha ascendente (sin fecha, al final). `rival`, `gf`, `gc`, `result`: como en la fila de `club_view` (lo jugado en cancha). `goals`/`cards` del jugador en ese partido (el autogol lleva `own_goal: true` y NO suma a `summary.goals`). `seasons`: todas las temporadas de esa liga en que el par aparece, ascendente, con `current` marcando la pedida. `same_name`: el mismo `player_key` en OTROS clubes de la misma liga (cualquier temporada), máximo 10, con una nota en `notes` que diga que pueden ser homónimos. 404 si el par no jugó esa temporada. `player_key` llega en la ruta decodificado (puede traer espacios).

## 3. Contrato de la web

Rutas (Next las reescribe de `/liga-2/…` a `/competicion/liga-2/…`, ya está en `next.config.mjs`): carpeta `web/app/competicion/[liga]/[temporada]/`.

| Ruta pública | Archivo | Qué muestra |
|---|---|---|
| `/liga-2/2026/clubes` | `clubes/page.tsx` (nuevo; `clubes/[club]/page.tsx` ya existe) | Tabla de clubes (§3.1) |
| `/liga-2/2026/jugadores` | `jugadores/page.tsx` | Lista con filtros y paginación (§3.2) |
| `/liga-2/2026/jugadores/{club}/{jugador}` | `jugadores/[club]/[jugador]/page.tsx` | Ficha (§3.3); `{jugador}` es el `player_key` con `encodeURIComponent` |

**3.1 Clubes.** Tabla (no tarjetas): Club (escudo y nombre, enlace a `clubes/{club}`), posición en cada grupo («3.º · Grupo A»; varias si jugó fases), PJ, G-E-P, GF-GC, Pts, Jugadores usados, Goleador (nombre y goles; enlace a su ficha), Amarillas y Rojas. Se ordena en el servidor con `?orden=` (`nombre` por omisión, `pts`, `gf`, `gc`, `jugadores`, `amarillas`) y `?dir=`; las cabeceras son enlaces con `aria-sort`. Una función pura y probada hace el orden y valida el parámetro (valor desconocido: se ignora y se usa el de omisión).

**3.2 Jugadores.** Formulario GET (`q`, `club`, `min_minutos` con opciones 0 / 90 / 450 / 900, `orden`, `dir`) con las clases `.field` y `.btn` existentes y `KeepScrollForms`; el resultado se renderiza en el servidor. Tabla: #, Jugador (avatar de iniciales o dorsal con el color del club, nombre enlazado a la ficha), Club (escudo y nombre), PJ, Tit., Min., Goles, Amarillas, Rojas, Nota (media y entre paréntesis la n). Cabeceras ordenables como enlaces con `aria-sort`; paginación «Anterior / Siguiente» con «Página x de y» y «N jugadores»; cuenta de resultados dicha en texto; estado vacío claro («Ningún jugador coincide…», con enlace para limpiar los filtros). Las notas de la API se muestran debajo, y la nota de la escala de la nota media.

**3.3 Ficha.** Encabezado (avatar, nombre, club enlazado con escudo, temporada, dorsal), resumen en cifras (PJ, Tit., Min., Goles, Amarillas, Rojas, Nota media con n), «Partido a partido» (fecha, rival enlazado al partido `/{liga}/{temporada}/partidos/{slug}`, resultado, Titular o Suplente, minutos con «entró al min. X / salió al min. Y», nota, goles y tarjetas con su minuto), «Otras temporadas» (si hay más de una, con enlace a cada una), «Mismo nombre en otros clubes» (si hay, con la nota de que pueden ser homónimos) y enlaces de vuelta a la lista y al club.

**3.4 Navegación** (`web/lib/nav.ts`, `competitionNavItems`): el orden queda **Tabla, Partidos, Clubes, Jugadores, Estadísticas de Torneo, Estado de los datos**. «Clubes» está activa en `/clubes` y en la página de un club; «Jugadores», en la lista y en la ficha; las demás como hoy. Los enlaces llevan la misma temporada que ya llevan Partidos y Estadísticas (incluida la regla de la vista previa de 2027). Actualiza sus pruebas.

**3.5 Calidad.** Todo en español. Componentes de servidor salvo lo estrictamente interactivo (nada de estado de cliente para lo que sea un enlace o un GET). Tablas con `<caption>` (puede ser `sr-only`), `scope` en las cabeceras y foco visible (la regla global ya lo da). Sin colores fijos: solo los tokens de `globals.css` (no edites `globals.css`: `tokens.test.ts` lo lee). El avatar sin foto es de iniciales (o dorsal) con el color del club y un texto que garantice contraste ≥ 4,5:1 en claro y oscuro. Ningún texto nombra las fuentes.

## 4. Aceptación (se mide, no se opina)

- **API:** pruebas nuevas en `tests/test_api_competitions_players.py` (con las fixtures de las pruebas de competiciones): cada parámetro y cada error; paginación estable; `total` correcto con filtros; el orden `nota` con nulos; la ficha de un jugador con goles, autogol, tarjeta y suplencia; 404 de un par que no jugó; y **igualdad con Estadísticas de Torneo** (partidos, titularidades, minutos, goles, amarillas y rojas de cada jugador de la lista son los del marco compartido) y **igualdad de `record` y `groups` de cada club con `club_view`**. Las pruebas existentes de `player_tables` y de competiciones siguen pasando sin tocarlas.
- **Web:** `npx tsc --noEmit` limpio y `npx jest` completo verde, con pruebas nuevas de: el orden y la validación de parámetros de Clubes, la construcción de las consultas y enlaces de Jugadores (incluida la ida y vuelta del `player_key` con espacios por la URL), el marcado de cada página con datos de ejemplo (`renderToStaticMarkup`), y la navegación.
- **Integración (la hace el asistente):** con el paquete real: Liga 2 2026 con la misma cantidad de jugadores que las tablas de Estadísticas, una ficha real revisada contra su lista de partidos, 0 escudos rotos, sin desbordes a 1280 px, temas claro y oscuro con 0 textos bajo AA, `scripts/check_links.py` en 0 y 0 menciones de fuentes en el HTML.

## 5. Tareas

- [ ] **API1** (constructor de la API). Módulo nuevo `gronestats/api/competition_players.py` con las tres vistas puras (`clubs_view`, `players_view`, `player_view`) y sus rutas registradas en `competitions.router`; si hace falta exponer el marco compartido de `player_tables`, una refactorización mínima que no cambie sus tablas. Pruebas de §4.
- [ ] **WEB1** (constructor de la web). Tipos en `web/lib/competitionTypes.ts`, utilidades puras en `web/lib/competitionPlayers.ts` (+ pruebas), componentes en `web/components/competitions/`, las tres páginas y la navegación (§3). Trabaja contra el contrato de §2 con datos de ejemplo tipados; NO arranques ni reinicies servidores.
- [ ] **INT** (asistente). Reinicio de la API, verificación con el paquete real y en el navegador, `check_links.py`.
- [ ] **CRIT** (otro agente, en frío, con la rúbrica de §4).

## 6. Ampliación: fotos de los jugadores de Liga 2 (contrato)

**Objetivo.** Mostrar la foto del jugador en la lista y en la ficha de Jugadores de Liga 2 cuando se conoce su id de SofaScore con confianza alta y la foto está en `gronestats/images/players/`. Liga 3 no tiene ids todavía (el diseño no la excluye: cuando tenga filas en la tabla de ids, se muestran igual). Sin id o sin archivo: el avatar de dorsal o iniciales de hoy.

**Origen de los ids.** `docs/recursos-dashboard/datos-de-apoyo/competiciones_jugadores_ids.csv` (columnas `liga, season, club_key, player_key, player, sofascore_player_id, evidence, incidents, confidence`; la genera `scripts/ids_jugadores_competiciones.py` y se describe en `gronestats/analysis/competition_player_ids.py`). `confidence` es `alta` (gol o tarjeta alineados por minuto con nombre compatible; contra los ids de Liga 1 acierta el 98 %) o `media` (cambios o nombre; 91 %). **Solo `alta` se muestra.**

**Paquete de competiciones: esquema 1.7.0** (cambio compatible: solo añade). Tabla nueva `player_ids`, clave `(liga, season, club_key, player_key)`: `liga` texto, `season` entero, `club_key` texto, `player_key` texto, `player_id` entero (el id de SofaScore), `confidence` texto (`alta` o `media`). La construye `competitions_build` leyendo el CSV de la carpeta de apoyo (`--support-dir`, como los otros CSV); si el CSV no existe, la tabla sale vacía y el release es válido. El constructor deja fuera las filas cuyo `(liga, season, club_key, player_key)` no tiene alineación en el paquete y las cuenta en `manifest.warnings` («Liga 2 2026: ids de jugador sin alineación en el paquete, dejados fuera: N (competiciones_jugadores_ids.csv)»). «Alineación» es una fila de `lineups` de esa liga, temporada, club y jugador, jugara o no (el id se infirió de la lista de la ficha y la API solo enseña la foto de quien tiene partidos); así constructor y validador piden lo mismo. Una fila mala del CSV (id que no es entero positivo, confianza que no es `alta` ni `media`, liga desconocida, clave en blanco o repetida: se conserva la primera) se deja fuera y es un problema del ensamblado, como en los demás CSV de apoyo: error en estricto, aviso en borrador. El digest del CSV queda en `manifest.inputs`. Validación (`competitions_validate`, errores también en borrador): clave única, `player_id` entero positivo, `confidence` en {alta, media}, y cada fila con su alineación; el validador exige la tabla (el constructor siempre la escribe, vacía si no hay CSV).

**API** (`competition_players.py` y `competitions_store.py`): `CompetitionRelease` expone las fotos como ya expone los escudos (los archivos de `<images_dir>/players` por id, con su extensión real) y una vista `photo_of(liga, season, club_key, player_key)`; la API usa SOLO ids de confianza `alta` y SOLO si el archivo existe (nunca una URL a un archivo que no está). La URL es la misma forma que usa Liga 1: `/assets/players/<id>.<ext>`. Si un id tiene varios archivos gana el último por nombre (`.webp` sobre `.png` sobre `.jpg`, sin distinguir mayúsculas), que es lo que Liga 1 elige hoy; está en `competitions_store.player_photo_files`, que usa también el empaquetado. `player_ids` es la única tabla OPCIONAL para quien lee (`competitions_schema.OPTIONAL_COMPETITION_TABLES`): un release 1.6.0 sin `player_ids.parquet` se abre y se sirve igual, con todas las fotos en `null` (la API y `build_vercel_api` no lo rechazan); si el archivo está, se comprueba como las demás tablas. La foto sale de un diccionario armado al abrir el release, no de una consulta por fila. Campos nuevos, siempre presentes y `null` si no hay: `players[].photo` en `/jugadores` y `photo` en la ficha (junto a `shirt`). Nada más cambia en las respuestas.

**Empaquetado para Vercel** (`scripts/build_vercel_api.py`, `plan_images`): además de las fotos que cita Liga 1, copia las de `player_ids` con confianza `alta` cuyo archivo existe, para que el sitio desplegado no pierda las fotos; con prueba.

**Web:** `PlayerAvatar` acepta `photo?: string | null`; con foto muestra una imagen redonda (`object-cover`, `object-position` arriba para que se vea la cara, `loading="lazy"`, ancho y alto fijos, `alt` vacío porque el nombre va al lado), y sin foto, lo de hoy. La lista y la ficha le pasan `photo`. Los tipos `CompPlayerRow` y `CompPlayerView` ganan `photo?: string | null`. La URL de la imagen se arma como la de los escudos y las fotos de Liga 1 (`publicAssetUrl` o lo que ya usen).

**Aceptación:** la API devuelve `photo` para los jugadores de Liga 2 con id `alta` y foto en disco, `null` para los demás (incluida toda Liga 3), y nunca una foto de confianza `media`; el paquete 1.7.0 valida y un release 1.6.0 sin la tabla sigue sin romper nada que no lo necesite (documenta qué pasa); el empaquetado de Vercel incluye las fotos; la web muestra la foto con y sin ella; sin nombres de fuentes en ningún texto.
