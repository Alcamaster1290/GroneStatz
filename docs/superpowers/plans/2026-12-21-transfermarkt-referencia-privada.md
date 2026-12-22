# Transfermarkt como referencia privada: formaciones, torneos y calidad de datos — plan

> Para quien lo ejecute: usar `superpowers:subagent-driven-development` o `superpowers:executing-plans`. Los pasos llevan casillas (`- [ ]`). Lo aprobó el usuario el 2026-12-21. **Las páginas de Transfermarkt las guarda Alvaro con su navegador; Claude no abre ese sitio** (la herramienta de lectura lo rechaza y no se buscan rodeos) y nunca automatiza nada contra él.

**Objetivo.** Saber qué trae Transfermarkt de Liga 1, 2 y 3 del Perú (formación, posición por jugador, edad y nacionalidad, valores, traspasos, competiciones) y usarlo **solo como patrón privado para medir y calibrar**, para mejorar el XI estimado de Liga 2 y 3 y la calidad de los datos que sí se pueden publicar. No se publica ni se nombra nada copiado de Transfermarkt.

**Por qué ahora.** Liga 2 y 3 no traen posición ni formación y el XI estimado (`gronestats/analysis/xi_estimate.py`) deja a un jugador de campo a 10,9 m de media (55 % a menos de 10 m) sin poder dar la formación; esa cifra se midió en Liga 1, no en Liga 2/3. Edad y nacionalidad solo existen en Liga 1 y los topes de extranjeros y Sub-23/Sub-20 de 2027 (`web/lib/previewSeason.ts`) dependen de ellos.

**Decisiones de Alvaro (2026-12-21).** Uso: solo referencia privada. Obtención: muestra manual suya. Prioridades: formaciones y posiciones en Liga 2/3; edad y nacionalidad; valores de mercado y traspasos («más torneos» no se marcó, pero se explora con la muestra).

**Estado de las fuentes (investigado el 2026-12-21).**

| Hecho | Estado | Evidencia |
|---|---|---|
| Los términos prohíben bots, scraping, otros procesos automáticos y el entrenamiento de IA, y reservan la minería de datos; las bases de datos son suyas (§11.1, §3.2) | verificado en fuentes secundarias | hproxy, issue `fair-football-fee#18`, lista R-package-devel 2018 |
| No hay API ni licencia de datos oficial | verificado en fuentes secundarias | sekin.in, foro 2020 |
| Antibot: AWS WAF (HTTP 202 con `x-amzn-waf-action: challenge`); el scraper de dcaribou habla de DataDome | verificado en fuentes secundarias | hproxy, README del scraper |
| La plataforma tiene formación escrita y posición por jugador | verificado en el modelo de datos de terceros | `game_lineups` (`position`, `number`, `type`) y `games.home_club_formation` de `transfermarkt-datasets` |
| `transfermarkt-datasets` (CC0 sobre la compilación) sirve para Perú | **no**: 65 competiciones sin Perú y actualizaciones pausadas desde julio de 2026 | su README, LICENSE y modelos dbt |
| Valores de mercado de Liga 1 y de Liga 2 (2023) | sí, por la prensa peruana | futbolperuano.com |
| Fichas de Liga 2 y 3 con alineaciones y formación; edad y nacionalidad en plantillas de Liga 2/3; la lista de la página 133 | **sin evidencia: hay que medirlo con la muestra** | ninguna fuente leída da un ejemplo |

**Qué se descarta y por qué**
- Un scraper automático de Transfermarkt: choca con sus términos y con el antibot, y no se sabe si Liga 2/3 tienen los datos.
- `felipeall/transfermarkt-api` y el scraper de dcaribou: código de terceros que no se clona ni se ejecuta (solo se leyeron sus descripciones).
- `transfermarkt-datasets` para Perú: no cubre Perú y está pausado.
- FotMob: sus términos prohíben el scraping y no cubre Liga 2/3. ESPN solo tiene Liga 1 (su Liga 2 está congelada en 2011). Wikipedia no tiene alineaciones.

**Licencia y política de uso.** La muestra es contenido con derechos de terceros: vive en `gronestats/data/transfermarkt/` (ignorada por git y nunca se sube a origin), no se redistribuye y no se cita en la web. Las pruebas usan HTML **sintético** (estructura igual, nombres falsos). Lo que sí se publica son constantes y modelos propios calibrados con la muestra, y datos de fuentes con licencia clara. La web pública no nombra Transfermarkt (guarda en `scripts/check_links.py`, `SOURCE_ANY_PAGE` y `SOURCE_COMPETITIONS`).

**Tensión que hay que tener presente.** Con uso solo privado, edad, nacionalidad, valores y traspasos extraídos de Transfermarkt **no pueden mostrarse en la web**. Para publicarlos haría falta permiso escrito de Transfermarkt o una fuente alternativa con licencia clara. Transfermarkt es el patrón de verdad para medir; las fuentes publicables son otras.

## Qué guarda Alvaro (T2)

Con el navegador normal: «Guardar como… → Página web, solo HTML», en `gronestats/data/transfermarkt/muestra/`, con nombre `NN-descripcion.html` (por ejemplo `01-competiciones-peru.html`). **Mínimo 12 páginas, ideal 24.** Con 2 fichas por liga solo se ve si el dato existe, no con qué frecuencia.
- La lista de competiciones del enlace `transfermarkt.es/wettbewerbe/national/wettbewerbe/133`.
- La página de inicio de Liga 1, de Liga 2 y de Liga 3 (si Transfermarkt no tiene Liga 3, ese ya es un dato).
- Fichas de partido, pestaña de alineaciones: 2 de Liga 1, 4 de Liga 2 (2023, 2025, 2026 y la final de 2026) y 3 o 4 de Liga 3. Anotar el partido de cada una (liga, fecha, equipos).
- La plantilla de un club por liga (p. ej. Alianza Lima, ADA Jaén, Alianza Lima B).
- Perfiles de jugador: un arquero como Emile Franco, un extranjero y un Sub-21.
- La página de traspasos de un club.
Si el sitio muestra un desafío al guardar, lo resuelves tú como persona; no se automatiza nada.

## Arquitectura

Nada se descarga desde el código. Un lector **local** (`scripts/medir_transfermarkt_muestra.py`, BeautifulSoup, que ya es dependencia) mide qué campos hay en cada página guardada y escribe un informe de cobertura y una matriz dato × liga. Si la matriz lo justifica, la Fase 2 calibra el XI estimado con la muestra como verdad y cambia **solo constantes propias** de `xi_estimate.py`. Ninguna tabla del paquete web cambia hasta que exista una fuente publicable (Fase 3). Los ids de Transfermarkt exigirían un puente club + temporada + nombre porque `player_key` es por club.

## Tareas (en este orden; cada una termina con sus pruebas)

- [x] **T1. Guardas.** `gronestats/data/transfermarkt/` en `.gitignore`; «Transfermarkt» en las dos expresiones de `scripts/check_links.py` (`SOURCE_ANY_PAGE`, `SOURCE_COMPETITIONS`) con `tests/test_check_links_sources.py` (13 pruebas, con mutación comprobada); carpeta `muestra/` creada; `git check-ignore` verificado. El rastreador sale limpio (exit 0).
- [ ] **T2. Alvaro guarda la muestra** (lista de arriba).
- [ ] **T3. Lector local de la muestra** (`scripts/medir_transfermarkt_muestra.py`): se escribe **contra la estructura real** de la muestra (no se adivina antes de verla). Por página: formación escrita, posición por titular, coordenadas del dibujo, fecha de nacimiento, nacionalidades, altura, pie, valor, id del jugador, traspasos, entrenador; y la lista de competiciones de Perú con código, nivel y número de clubes. Pruebas con fixtures sintéticos, sin red.
- [ ] **T4. Informe de cobertura y matriz dato × liga** («sí / parcial / no»; «sí» = aparece en al menos 3 de 4 fichas de esa liga) y decisión de seguir o parar con Alvaro.
- [ ] **T5. Formaciones y posiciones (solo si T4 dice que existen en Liga 2/3).** `tm_posiciones.csv` (vocabulario de Transfermarkt → G/D/M/F) y su acuerdo medido con `players.position` de Liga 1; medir por línea cuántos titulares acierta `xi_estimate` en Liga 2/3 y si la formación se puede inferir mejor que el 27 % de Liga 1; si hay mejora, nuevas constantes en `xi_estimate.py` / `scripts/fit_xi_estimate.py` y, solo si la formación inferida es fiable, una «formación probable (estimada)» rotulada.
- [ ] **T6. Edad y nacionalidad con fuentes publicables.** Inventario (la fecha de nacimiento de Liga 1 ya existe en local y no se publica), búsqueda de fuentes con licencia clara para Liga 2/3 (FPF, LFPP, clubes, Wikipedia CC BY-SA), acierto medido contra la muestra, `known_gaps` si no hay fuente y **borrador (no enviado) de solicitud de permiso** a Transfermarkt para que Alvaro decida. Con fuente: tabla `players` en `competitions_schema.py` y versión menor; reconstruir antes de reiniciar la API.
- [ ] **T7. Torneos.** Matriz Transfermarkt ↔ lo que ya hay (Liga 1/2/3) ↔ lo planeado (Copa Perú) ↔ reservas, copas y Liga Femenina, para decidir qué sumar **con sus propias fuentes**.
  - *Estado 2026-12-21:* **catálogo de competiciones de Perú hecho**, solo en la carpeta privada: `gronestats/data/transfermarkt/catalogo_competiciones.csv` (ignorado por git), con nivel, cifras, URL y el cruce con lo que GroneStatz publica (`en_gronestats` sí / parcial / no, equivalencia en palabras y motivo en `notas`). Se regenera desde el TSV guardado a mano con `py -3.11 scripts/catalogo_transfermarkt.py` (sin red; `--entrada` y `--salida` cambian las rutas). Pruebas: `tests/test_catalogo_transfermarkt.py`, con filas sintéticas. Falta el resto de T7: Copa Perú, reservas y Liga Femenina, y la decisión de qué sumar.
- [ ] **T8. Valores de mercado y traspasos: en pausa** tras la puerta del permiso. Alternativa publicable para traspasos: los anexos de fichajes de Wikipedia (CC BY-SA).
- [ ] **T9. Crítico en frío** (un agente que no construyó) sobre el lector y la matriz, antes de decidir.

## Qué no se sabe todavía

- La cobertura real de Liga 2/3 en Transfermarkt: con unas 24 páginas se ve qué campos existen, no el porcentaje exacto.
- Qué competiciones peruanas lista la página 133 (no se pudo leer; se supone Perú).
- Si las posiciones de Transfermarkt (más finas que G/D/M/F) traen coordenadas; si no, la calibración será por línea y no en metros.
- Si el antibot permite a Alvaro guardar las páginas sin fricción.
- Cómo cruzar las filiales «B» (ids distintos) sin confundirlas con su club principal.

## Fuentes consultadas

- `github.com/dcaribou/transfermarkt-datasets` (README, LICENSE CC0, modelos dbt `game_lineups` y `base_games`) y `github.com/dcaribou/transfermarkt-scraper` (README).
- `github.com/felipeall/transfermarkt-api` (solo descripción).
- Términos y antibot según `hproxy.com/blog/proxies-for-transfermarkt`, `github.com/gunnarwrld/fair-football-fee/issues/18`, `stat.ethz.ch/pipermail/r-package-devel/2018q1/002405.html` y `sekin.in`.
- `fotmob.com/tos.txt` y `fotmob.com/robots.txt`.
- Prensa peruana: `futbolperuano.com` (valores de Liga 1 y Liga 2).
- No se pudo leer `transfermarkt.es` ni su `robots.txt` (rechazo de la herramienta, no un 403 del sitio): los términos y el robots se conocen solo por esas fuentes.
