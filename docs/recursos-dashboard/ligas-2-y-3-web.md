# Liga 2 y Liga 3 en la web: guía de la funcionalidad

Hecho entre el **2026-12-02 y el 2026-12-03**. Diseño: `docs/superpowers/specs/2026-12-01-ligas-2-y-3-web-design.md`; plan: `docs/superpowers/plans/2026-12-02-ligas-2-y-3-web.md`; estructura oficial de grupos: `ligas-2-y-3-estructura-wikipedia.md`; informe del último borrador: `ligas-2-y-3-borrador-informe.txt`.

## Qué es
Competición, partidos y clubes de **Liga 2 (2023-2026)** y **Liga 3 (2025-2026)**, con un bundle propio (`competiciones`), endpoints `/v1/competiciones/*` y las rutas públicas `/liga-2/...` y `/liga-3/...`. Liga 1 no cambia. Sin fichas de jugador, xG, tiros ni simulador. Los datos salen de los parquets `curated` de la fuente de fichas (carpeta `<liga>/<año>/dechalaca/curated`); **la web no nombra la fuente** (decisión del usuario, 2026-12-03) y la nota de cada jugador se rotula «Nota (0-20)».

## Piezas
| Capa | Dónde |
|---|---|
| Esquema del bundle | `gronestats/web_bundle/competitions_schema.py` (versión 1.0.0, 14 tablas) |
| Estructura (grupos, series, fases) | `gronestats/web_bundle/competitions_structure.py` |
| Constructor | `gronestats/web_bundle/competitions_build.py` (CLI) y `competitions_validate.py` |
| Tramos de técnico | `gronestats/analysis/managers.py` |
| API | `gronestats/api/competitions_store.py`, `competitions.py`, cableado en `app.py` |
| Web | `web/app/competicion/[liga]/...`, `web/components/competitions/`, `web/lib/competitions*.ts` |

## Rutas
- Web pública: `/liga-2`, `/liga-3` (llevan a la **última temporada**), `/liga-N/<temporada>` (tabla), `.../partidos` (lista con filtros GET `fase`, `grupo`, `club`, `desde`, `hasta`, `pag`, `limit`), `.../partidos/AAAA-MM-DD-local-visitante` (ficha), `.../clubes/<club>` y la sección «Liga 2 y Liga 3» de `/estado`. `next.config.mjs` reescribe `/liga-:n(2|3)/:path*` a `/competicion/liga-:n/:path*`; los `Link` usan siempre la URL pública.
- Menú reducido (Tabla, Partidos, Estado de los datos) y selector Liga 1 / Liga 2 / Liga 3.
- API: `/v1/competiciones` (índice; úsala **sin barra final**: con ella responde 307), `/{liga}/{temporada}`, `/partidos`, `/partidos/{slug}`, `/clubes/{club}` y `/estado`. `liga` es `liga-2` o `liga-3` (422 si no); temporada inexistente, 404.

## Construir el bundle
```
py -3.11 -m gronestats.web_bundle.competitions_build --draft --contrast --report-gaps
```
Escribe un release inmutable en `gronestats/data/competiciones/web/releases/<id>/` y lo copia a `current/` (ignorado por git). **Estricto por defecto**: falla si queda un hueco sin explicar, una fila de estructura o de ajustes sin verificar, o un partido fuera de grupo; `--draft` los pasa a avisos y marca `draft: true` en el manifest. Un `--release-id` que ya existe aborta sin tocar nada. Opciones: `--seasons`, `--data-root`, `--support-dir`, `--out`. Después, recargar la API: `POST /internal/reload`.

## CSV de apoyo (versionados, en `docs/recursos-dashboard/datos-de-apoyo/`)
| Archivo | Qué decide |
|---|---|
| `competiciones_estructura.csv` | Grupos, series y fases de cada liga y temporada, sembrados desde Wikipedia; cada fila lleva su evidencia (las que empiezan por «sin verificar» bloquean el modo estricto) |
| `competiciones_partidos.csv` | Acciones por partido (ver abajo): mover a otro grupo, mover a otra liga o excluir |
| `competiciones_ajustes_tabla.csv` | Descuentos y bonificaciones de puntos (Binacional −12 en 2024 y Mannucci −2 en 2025, ambos sin verificar) |
| `competiciones_huecos.csv` | Por qué falta un partido: `retiro`, `descalificacion`, `por_jugar`, `no_disponible_en_origen` (con motivo y evidencia en texto, sin URLs) |

### Acciones por partido (`competiciones_partidos.csv`)
Columnas: `liga, temporada, match_key, fase, grupo, accion, liga_destino, temporada_destino, evidencia`. `liga`, `temporada` y `match_key` identifican el partido **donde la fuente lo archivó**; `accion`, `liga_destino` y `temporada_destino` son opcionales.
- `accion` vacía o `mover`, sin destino: el partido está mal etiquetado dentro de su temporada y va a `fase` y `grupo` (el grupo debe contener a los dos clubes).
- `mover` con `liga_destino` (y `temporada_destino`, por defecto la misma): la fuente lo archivó en otra competición. El partido pasa con sus goles, alineaciones y tarjetas a la liga y temporada destino (su `match_id` se calcula allí y no queda nada en el origen). Con `fase` y `grupo` vacíos se asigna solo. Si el grupo destino no existe o no contiene a los dos clubes, o el origen o el destino no están entre las temporadas cargadas, el constructor da un error claro y el estricto falla.
- `excluir`: el partido no es de ninguna competición del bundle; se descarta con todo lo suyo y no cuenta como fuera de grupo ni como hueco. Exige `evidencia` en texto (sin URLs).
El manifest lleva `match_actions: {moved, excluded}`.

Los alias de clubes salen de `dechalaca_alias_clubes.csv`. Toda corrección manual vive aquí, nunca en el código.

## Variables de entorno de la API
- `GRONESTATS_COMPETITIONS_BUNDLE`: carpeta del bundle (por defecto `gronestats/data/competiciones/web`).
- `GRONESTATS_COMPETITIONS_ALLOW_DRAFT=1`: permite servir un release `draft`. **Sin ella, la API rechaza un borrador** y las rutas de competiciones dan 404 «competiciones no disponibles»; Liga 1 no se ve afectada, pero `POST /internal/reload` responde 409 mientras haya un borrador en `current` y la variable no esté puesta, aunque Liga 1 sí se recargue.
- Despliegue: el `compose` con el segundo bundle llega con el proyecto de entrega (no existe aún; los compose del repo son del Fantasy).

## Reglas de publicación (fase 0)
No se publica un release que no sea estricto. Quedan abiertas, al 2026-12-03:
- **44 huecos sin explicar** (de 69; Corazón de León y Defensor Arguedas, Liga 3 2026 grupo 4, ya se explican con retiro y exclusión) y **153 entradas sin verificar** (151 de estructura y 2 de ajustes).
- Los dos partidos mal archivados ya están resueltos con acciones: Melgar B – Defensor Arguedas (2025-10-12) pasa de Liga 2 2025 a los cuartos 3 de Liga 3 2025, y Universitario B – Juan Pablo II College (2025-10-05) se excluye porque es un partido de la Liga 1 2025.
- Errores de calidad abiertos en alcance: Liga 3 2025 (2) y Liga 3 2026 (24).
- Pendientes de verificación: bonificaciones al pasar de fase, desempate oficial de las tablas, contraste de tablas con Wikipedia, alias de técnicos (Corazón de León sale con «Góngora» y «Guido Góngora» como si fueran dos).

## Conocido y abierto
- El aviso de borrador muestra los avisos del constructor con identificadores internos (por ejemplo «known_gaps: 44 huecos sin_explicar»); conviene redactarlos para el público antes de publicar.
- En las series de un solo partido el agregado se ordena por `club_key`, no por local y visitante, y el texto «Resultado» puede invertir el orden.
- Copa Perú y las promociones de ascenso a Liga 2 y 3 quedan para después de cerrar lo pendiente.

## Verificación
`py -3.11 scripts/smoke_web.py` (incluye el bloque de competiciones, los 404 y que ninguna página nombre una fuente), `scripts/check_links.py` y `scripts/audit_layout.py --only competicion` (4 anchos × 2 temas), más Jest y `tsc`.
