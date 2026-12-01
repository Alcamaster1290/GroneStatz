# Catálogo de competiciones de DeChalaca

`datos-de-apoyo/dechalaca_catalogo.csv` lista las fases (liga, temporada, fase, URL del índice) que el scraper `gronestats/scrapers/dechalaca` puede descargar con `run scrape --league ... --season ...`. Las columnas son `league, season, phase, url, teams` (`teams` vacío = todos los equipos).

## De dónde salió

Del menú de competiciones que trae cada página de fichas del sitio (se guardó con la página de índice de Liga 3 usada como fixture de pruebas, `tests/fixtures/dechalaca/index_fase_regional.html`). No se pidió nada nuevo a la red para armarlo. `run discover` vuelve a leer ese menú desde el índice general y escribe un catálogo candidato para comparar.

## Cómo se nombran las fases

Los slugs del sitio no siguen un patrón único, así que la clave de fase sale de lo que queda al quitar «ligaN» y el año: `liga-1-2023-clausura` → `clausura`; `liga1-2025` y `liga-1-2023`, que no traen fase, quedan como `general` (por el contexto parecen el Apertura, pero el nombre no lo dice y no se asume). La clave solo etiqueta los archivos; el cruce con el bundle es por fecha y equipos.

## Huecos por confirmar

- Liga 1 `definiciones` de 2021 y 2022 (`definiciones-2021`, `definiciones-2022`): el menú las lista sin prefijo «liga» y se añadieron al catálogo sin poder confirmar la liga desde el menú; el primer `scrape --limit 2` lo confirma (en 2022 deben salir Melgar, Sporting Cristal y Alianza Lima). Las `revalidacion-2021` y `revalidacion-2022` no se añadieron: no son de la definición del campeonato. 2024 no tiene llaves (campeón sin jugar). Liga 1 2026 `definicion` (`liga-1-2026-definición`, con tilde en el enlace), Liga 2 2026 `fase-final` y `definiciones` salen de los menús de los índices descargados después.
- `liga2-definiciones`: el slug no trae año; no se incluyó.
- Liga 3: el menú solo lista 2025 y 2026 (no hay temporadas anteriores). `liga3-definiciones` no trae año en el slug; sus partidos son de octubre de 2025, así que va en 2025 (la de 2026 es `liga3-2026-definiciones-`). Desde 2026-12-01 Liga 3 sale del catálogo con **todos** los equipos; el filtro de Alianza Lima B y Universitario B (`liga3_2025()`) ya no se usa para descargar.
- `liga1-2024-Apertura` y `liga1-2024-apertura` son la misma fase con otra capitalización; se usa la minúscula.
- Los índices de fase paginan de a 50 partidos (`/pagina-2-50`, ...): el scraper recorre todas las páginas. La primera versión (Liga 3) solo leía la página 1; ya se recorren todas (Liga 3 2025: 286 partidos en la fase regional, 47 en la final y 12 en definiciones).
