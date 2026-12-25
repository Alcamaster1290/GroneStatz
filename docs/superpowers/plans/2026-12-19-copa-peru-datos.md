# Datos de Copa Perú para el mayor número de temporadas — plan

> Para quien lo ejecute: usar `superpowers:subagent-driven-development` o `superpowers:executing-plans`. Los pasos llevan casillas (`- [ ]`). Este plan **no se ejecuta todavía**: lo aprobó el usuario el 2026-12-19 como replanificación; la ingesta es una tanda aparte.

**Objetivo.** Que GroneStatz muestre Copa Perú (campeones, y la etapa nacional con partidos y marcadores) para tantas temporadas como las fuentes permitan, sin inventar lo que no existe y sin nombrar a DeChalaca ni a SofaScore en la web.

**Por qué ahora.** ADA Cajabamba, campeón de la Copa Perú 2026, sube a la Liga 2 2027 y el paquete de movimientos no podía representarlo (no tenía historial en ninguna de las tres ligas). El registro de clubes que se crea para ese caso (`clubes_registro.csv`, frente F2 de `2026-12-19`) es la base de este plan.

**Estado de las fuentes (investigado el 2026-12-19; las cifras de partidos son estimaciones de un lector automático y hay que recontarlas con un parser local).**

| Estrato | Años | Qué se puede traer | Fuente | Calidad |
|---|---|---|---|---|
| A | 1967–2026 | Campeón y subcampeón (salvo 1974, 1988–1992 y 2020; 1975 sin ascenso) | tabla de ediciones de es.wikipedia «Copa Perú», contrastada con en.wikipedia y RSSSF (solo ganador) | alta desde 1993; media antes |
| B | 2014–2026 | Etapa nacional completa con fecha, estadio y marcador (≈ 170–215 partidos por año); 2024–2026 con plantillas `{{Partido}}` y `{{Copa}}` | es.wikipedia por la API de MediaWiki; goleadores por prensa | alta |
| C | 1998–2013 | Etapa nacional de octavos a final (≈ 70 marcadores por año); la regional casi sin resultados | es.wikipedia; RSSSF para cruzar (2002 y 2007 comprobadas) | media |
| D | 1993–1997 | Hexagonal y Finalísima (≈ 15 partidos con fecha); regional solo con tablas | es.wikipedia; RSSSF | media-baja |
| E | 1967–1987 | Solo campeón y subcampeón y, en 1967, departamental y regional con marcadores; sin página de temporada en 1975–78, 1980–84 y 1986–92 | es.wikipedia | baja |

Fichas de partido con alineaciones, goles y tarjetas de Copa Perú 2024, 2025 y 2026: las baja **Alvaro** con el `scrape` existente (Claude no abre ese sitio), después de añadir `copa-peru-2024`, `copa-peru-2025` y `copa-peru-2026` al catálogo (`dechalaca_catalogo.csv`). Hoy `gronestats/scrapers/dechalaca/run.py` descarta esas fichas por no ser de las tres ligas.

**Qué se descarta y por qué**
- `zhuraromdev/wikipedia_ai_agent`: solo Wikipedia en inglés, extrae párrafos y no tablas, sin licencia, 4 commits de abril de 2024, `requirements.txt` con más de 250 paquetes. No se usa ni se ejecuta (código de terceros). La API de MediaWiki con un script propio es más barata, determinista y auditable.
- Etapas distrital, provincial y departamental: solo existen en prosa; fuera de alcance.
- Cargar RSSSF en bloque: sin licencia abierta (derechos reservados con permiso de copia citando a los autores). Solo para contrastar y citar.

**Licencia.** Wikipedia es CC BY-SA 4.0: hay que atribuir con enlace a cada página, indicar que se modificó y publicar lo derivado con la misma licencia. Entra una página «Fuentes y licencias» y un pie por temporada («Fuente: es.wikipedia.org/wiki/Copa_Perú_AAAA, CC BY-SA 4.0, consultado AAAA-MM-DD, con cambios»). Se extraen hechos (marcadores, fechas, equipos), no prosa. La web sigue sin nombrar a DeChalaca ni a SofaScore.

## Arquitectura

Copa Perú como **tercera competición** del paquete de competiciones (`gronestats/web_bundle/competitions_schema.py:24`, hoy `LIGAS = {"liga-2": …, "liga-3": …}`), limitada a la **etapa nacional**. Reutiliza fases y grupos (`tabla` y `serie`), las rutas `/v1/competiciones/{liga}/{temporada}` y la web de `web/app/competicion/[liga]/…`. Los clubes aficionados se identifican por el **registro de clubes** (`clubes_registro.csv`: `club_id, nombre, crest_id, fuente, consultado`), con alias para las grafías distintas; el escudo, si no hay, es monograma.

Extracción: script propio y pequeño sobre la API de MediaWiki (`action=query&prop=revisions&rvslots=main` o `action=raw`), con `User-Agent` propio y pausa de 4 s entre peticiones (la idea está en `scratchpad\scripts\dl.py`). Parser de wikitexto con `mwparserfromhell` (**dependencia nueva: confirmar con el usuario antes de añadirla**) y cuatro lectores de plantilla: tabla simple, `{{Partido}}`, `{{Copa}}` y `{{Copa de N clubes}}`, más el módulo `sports table` de 1967. Cada lector tiene prueba con wikitexto real guardado como fixture.

## Tareas (en este orden; cada una termina con sus pruebas y un commit)

- [ ] **T1. Campeones y subcampeones 1967–2026 (estrato A).** Extraer la tabla de ediciones de es.wikipedia; contrastar con en.wikipedia y RSSSF; marcar «no disputado / sin campeón» para 1974, 1988–1992 y 2020 en vez de dejar un hueco. Salida: `docs/recursos-dashboard/datos-de-apoyo/copa_peru_campeones.csv` (temporada, campeón, subcampeón, fuente, consultado, nota). Prueba: 60 filas esperadas, ninguna sin fuente, ningún campeón igual al subcampeón.
- [ ] **T2. Registro de clubes de Copa Perú.** Alta en `clubes_registro.csv` de cada campeón y subcampeón (empezando por ADA Cajabamba y Viargoca), con alias; resolver nombres como «AD Arteaga (Cajabamba)» antes de unificar entidades.
- [ ] **T3. Competición `copa-peru` en el esquema.** Añadir la liga al esquema y al índice con solo la etapa nacional; versión menor del paquete de competiciones. Prueba de esquema y de que `/v1/competiciones` lista la liga solo si hay datos.
- [ ] **T4. Etapa nacional 2024–2026 (estrato B moderno).** Lector `{{Partido}}`/`{{Copa}}`; cruzar con las fichas que baje Alvaro; huecos explicados en `competiciones_huecos.csv`.
- [ ] **T5. Etapa nacional 2014–2023.** Lectores de tabla simple y `{{Copa de N clubes}}`; revisar las incoherencias internas de Wikipedia (p. ej. una semifinal de 2014 con un 5-0 que no cuadra con sus partidos) y cruzar con RSSSF; excepciones en `competiciones_partidos.csv`.
- [ ] **T6. 1998–2013 y 1993–1997 (estratos C y D).** Solo lo que dé una fuente: octavos a final, hexagonal y Finalísima.
- [ ] **T7. Página «Fuentes y licencias» y pie por temporada.** Texto de atribución CC BY-SA 4.0; prueba de humo que verifique que la web no nombra a DeChalaca ni a SofaScore.
- [ ] **T8. Web.** Reutilizar `competicion/[liga]/[temporada]`; selector de liga con Copa Perú; vista previa de 2027 sin datos de Copa Perú (el reglamento 2027 no está publicado).

## Qué no se sabe todavía
- Recuento real de partidos por año (la cifra actual es del lector automático; 2015–2018 y 2021–2023 sin muestrear).
- Cuántos clubes aficionados necesitan alias.
- Si Wikidata tiene propiedades útiles (ganador, fechas) para 1967–2026; solo vi que existen ítems de temporada.
- El formato de Copa Perú 2027: no hay reglamento; el único oficial es el de 2026 (art. 4: el campeón sube a Liga 2 y el subcampeón a Liga 3).

## Fuentes consultadas
- Reglamento Copa Perú 2026: https://fpf.org.pe/wp-content/uploads/2026/06/REGLAMENTO-COPA-PERU-2026.pdf
- Plan de competiciones y talento 2027-2030: https://fpf.org.pe/plan-de-competiciones-y-talento/
- Campeón 2026 (ADA Cajabamba, 3-1 a Viargoca, 29-nov-2026): https://caretas.pe/deportes/de-cajabamba-al-futbol-profesional-el-camino-de-ada-en-la-copa-peru-2026/
- Wikipedia (es): «Copa Perú» y las páginas «Copa Perú AAAA»; RSSSF: `rsssf.org/tablesp/perucuphist.html`.
