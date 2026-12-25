# Scraper Liga 3 Perú 2025 — Alianza Lima B / Universitario B

Extrae resultados, goles, alineaciones y tarjetas de los partidos de **Alianza Lima B** y **Universitario B** en la temporada **Liga 3 Perú 2025**, desde las fichas públicas de [dechalaca.com](https://dechalaca.com).

---

## Propósito

El scraper cubre las tres fases del torneo:

| Fase | URL índice |
|---|---|
| `fase-regional` | `dechalaca.com/fichas/liga3-2025-fase-regional` |
| `fase-final` | `dechalaca.com/fichas/liga3-2025-fase-final` |
| `definiciones` | `dechalaca.com/fichas/liga3-definiciones` |

Se filtran únicamente los partidos donde participa alguno de los dos equipos objetivo (la coincidencia se hace por subcadena en el texto visible del enlace: `"alianza lima b"` o `"universitario b"`).

---

## Cómo correr

### Dependencias

```
pip install requests beautifulsoup4 lxml pandas pyarrow
# Solo para el fallback Playwright (fichas sin hoja publicada):
pip install playwright && playwright install chromium
```

### Comando principal

```bash
# Toda competición sale del catálogo docs/recursos-dashboard/datos-de-apoyo/dechalaca_catalogo.csv
# (Liga 1 y 2: 2020-2026; Liga 3: 2025 y 2026; todos los equipos)
python -m gronestats.scrapers.dechalaca.run scrape --league "Liga 3 Peru" --season 2025
python -m gronestats.scrapers.dechalaca.run scrape --league "Liga 1 Peru" --season 2026 --limit 2   # prueba corta
```

El scraper usa su propio User-Agent (`GroneStats-research`), pausa de 1,5 s entre peticiones, reintenta con espera creciente ante 429/5xx, respeta el `robots.txt` y se detiene si el sitio responde 403. Sin `--limit`, descarga todas las fichas de la competición; la caché en disco hace que repetir el comando no vuelva a pedir lo ya descargado.

#### Flags disponibles

| Flag | Descripción |
|---|---|
| `--league`, `--season` | Competición a descargar (obligatorios). |
| `--catalog` | Catálogo CSV distinto del versionado. |
| `--limit N` | Solo los primeros N partidos de cada fase (para probar). |
| `--layer1-only` | Solo descubre partidos y descarga las fichas HTML estáticas (sin sheets, sin staging, sin parquets). Útil para un primer reconocimiento. |
| `--no-build` | Ejecuta todo el pipeline hasta staging pero omite la construcción final de parquets. |
| `--force` | Ignora el caché en disco y re-descarga todo (fichas, sheets e índices). |

---

## Estructura de salida

Los archivos se escriben bajo `gronestats/data/<liga>/<temporada>/dechalaca/` (p. ej. `gronestats/data/Liga 3 Peru/2025/dechalaca/`), en una carpeta propia: en Liga 1 la carpeta de la temporada ya es del pipeline de SofaScore, que usa los mismos nombres (`curated/matches.parquet`, `curated/players.parquet`) y se pisarían.

```
gronestats/data/Liga 3 Peru/2025/dechalaca/
├── raw/
│   ├── index/
│   │   ├── fase-regional.html       # HTML del índice (cacheado)
│   │   ├── fase-final.html
│   │   └── definiciones.html
│   ├── fichas/
│   │   └── <slug>.html              # Artículo estático de cada partido
│   ├── sheets/
│   │   └── <slug>.html              # Google Sheet pubhtml embebido
│   ├── matches_manifest.csv         # Todos los partidos descubiertos
│   ├── errors.csv                   # Errores de descarga/procesamiento
│   └── fallback_needed.csv          # Partidos sin hoja publicada
├── staging/
│   ├── <slug>.json                  # Registro completo por partido
│   └── review_manual.csv            # Anomalías que requieren revisión
└── curated/
    ├── matches.parquet
    ├── goals.parquet
    ├── lineups.parquet
    └── cards.parquet
```

> **Nota:** la carpeta `gronestats/data/` está en `.gitignore` (política de datos publicados). Los datos **no se commitean** al repositorio; se regeneran localmente ejecutando el pipeline.

---

## Parquets y columnas

### `matches.parquet`

| Columna | Tipo | Descripción |
|---|---|---|
| `match_id` | str | Slug único del partido (derivado de la URL) |
| `fase` | str | `fase-regional`, `fase-final` o `definiciones` |
| `fecha` | str | Fecha del partido (del sheet) |
| `local` | str | Nombre del equipo local |
| `visitante` | str | Nombre del equipo visitante |
| `goles_local` | int | Goles del local (del marcador del índice) |
| `goles_visitante` | int | Goles del visitante |
| `arbitro` | str | Árbitro principal |
| `estadio` | str | Estadio |
| `dt_local` | str | Director técnico local |
| `dt_visitante` | str | Director técnico visitante |
| `url` | str | URL de la ficha en dechalaca.com |

### `goals.parquet`

| Columna | Tipo | Descripción |
|---|---|---|
| `match_id` | str | Slug del partido |
| `equipo` | str | Equipo que anotó |
| `jugador` | str | Nombre del goleador |
| `minuto` | str/int | Minuto del gol |

### `lineups.parquet`

| Columna | Tipo | Descripción |
|---|---|---|
| `match_id` | str | Slug del partido |
| `equipo` | str | Equipo |
| `jugador` | str | Nombre del jugador |
| `dorsal` | str/int | Número de camiseta |
| `posicion` | str | Posición (usualmente `None`; el sheet no publica posición por jugador) |
| `es_titular` | bool | `True` si es titular, `False` si es suplente |
| `min_entra` | str/int | Minuto de entrada (suplentes) |
| `min_sale` | str/int | Minuto de salida (titulares sustituidos) |
| `nota` | float | Rating del jugador en escala **0-20** publicado por dechalaca |

### `cards.parquet`

| Columna | Tipo | Descripción |
|---|---|---|
| `match_id` | str | Slug del partido |
| `equipo` | str | Equipo del amonestado |
| `jugador` | str | Nombre del jugador |
| `tipo` | str | `amarilla` o `roja` |
| `minuto` | str/int | Minuto de la tarjeta |

---

## Capa 2: cómo se obtiene la información detallada

El artículo estático de dechalaca publica los datos completos a través de una hoja de cálculo de Google Sheets embebida en la ficha.

Las fichas anteriores a 2025 embeben la hoja con un enlace antiguo (`docs.google.com/spreadsheet/pub?key=<clave>`), que hoy sirve un visor con JavaScript y no la tabla; `extract_sheet_url` lo convierte a `docs.google.com/spreadsheets/d/<clave>/pubhtml`. Si Google devuelve una página sin `<table>`, el partido se registra en `raw/fallback_needed.csv` con el motivo `hoja sin tabla` y esa página no se guarda en la caché.

**Vía primaria (STRUCTURED_DOM):** `ficha_sheet.py` extrae la URL del iframe `pubhtml` del artículo HTML (sin navegador, solo `requests` + `BeautifulSoup`) y luego parsea la tabla HTML de esa hoja para obtener metadatos, goles, alineaciones y tarjetas.

**Fallback (Playwright + visión):** para las fichas raras que no tienen hoja publicada, `lineup_extractor.py` lanza Playwright para renderizar la página y toma un screenshot; los datos se extraen desde la imagen mediante visión. Estos partidos se registran en `raw/fallback_needed.csv`. En la última corrida completa, **el fallback no fue necesario**: los 21 partidos tenían hoja publicada.

---

## Validación

`validate_record` aplica tres verificaciones por partido. Las anomalías **no abortan el lote**; se registran en `staging/review_manual.csv` para revisión humana posterior.

| Check | Descripción |
|---|---|
| Consistencia de goles | `goles_local + goles_visitante == len(goals)` |
| Titulares por equipo | Cada equipo debe tener entre 10 y 11 titulares en la alineación |
| Goleadores en alineación | Cada jugador listado en `goals` debe aparecer en `lineups` |

---

## Resultados de la última corrida

- **21 partidos** scrapeados: 6 fase-regional, 10 fase-final, 5 definiciones.
- **37 goles**, **820 filas de lineups**, **150 tarjetas**.
- Integridad global: suma de marcadores == filas en `goals.parquet` (check OK).
- El fallback de Playwright **no fue necesario**; todos los 21 partidos tenían Google Sheet publicado.

### Limitación conocida

El partido `final-universitario-b-2-juventus-huamachuco-1` está marcado en `review_manual.csv` con la anomalía: solo 9 titulares auto-detectados para Universitario B. La causa es que en algunas fichas de finales el sheet intercala titulares y suplentes sin separador de sección, lo que rompe la heurística "las primeras 11 filas = titulares". El registro es correcto a nivel de datos raw; la clasificación titular/suplente se puede corregir manualmente.
