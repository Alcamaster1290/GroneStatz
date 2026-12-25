# Despliegue en Vercel: la web y la API

Escrito el **2026-12-15** (tercera versión: con las correcciones de la revisión en frío y sin pyarrow). Estado: el ensamblador de la API está construido y probado en local; **nada se ha desplegado todavía**. Los pasos de Vercel los haces tú (el token de Vercel del asistente es de solo lectura). Lo que no pude comprobar está en la sección 13, «No verificado»; léela antes de dar nada por hecho.

El punto que más importa: **el tamaño de la función**. Con las dependencias que la API importa hoy (scipy, numpy, duckdb, pandas) la función pesaría unos **328 MB** (estimado, no medido en Vercel) de los 500 MB permitidos. Con pyarrow, que se quitó el 2026-12-15, eran 469 MB. 328 MB sigue por encima de los 225 MiB (≈236 MB), el umbral a partir del cual, según el revisor, Vercel pasa a un modo en beta. Los detalles, y lo que se sabe y no se sabe, están en la sección 5.

## 1. Cómo encajan las piezas

Son **dos proyectos de Vercel**, cada uno con su dirección:

```
navegador
   │  pide páginas
   ▼
Proyecto WEB  (Next.js, carpeta web/)          ← se construye desde el repo de GitHub
   │  al armar cada página llama a la API desde el servidor:
   │  GET {GRONESTATS_API_URL}/v1/seasons/2026/league-table ...
   ▼
Proyecto API  (Python 3.12, FastAPI)           ← se despliega desde tu PC con la CLI de Vercel
   └─ lleva DENTRO los datos del release actual (parquet) y las imágenes

navegador ──► {GRONESTATS_PUBLIC_API_URL}/assets/teams/2311.png   (escudos y fotos: las pide el navegador directamente a la API)
```

Por qué así: los datos no están en git, así que no hay forma de que Vercel los construya desde el repo. La API se arma en tu PC con el release que acabas de generar, y la CLI sube esa carpeta. La web no lleva datos: cada jornada solo cambia la API.

Un ejemplo concreto: el sábado reprocesas, sale el release `20261215_225052`, armas `.vercel-api/` y lo subes. Desde ese momento `GET https://<tu-api>.vercel.app/v1/release` responde `20261215_225052` y la web (sin tocarla) muestra los datos nuevos.

## 2. Un comando arma la API

Desde la raíz del repo:

```powershell
py -3.11 scripts/build_vercel_api.py --out .vercel-api --smoke
```

| Opción | Qué hace |
|---|---|
| `--out CARPETA` | Dónde armar (por omisión `.vercel-api`). Se **borra y se recrea** en cada ejecución, salvo su `.vercel/` (el enlace con el proyecto de Vercel: así no hay que volver a enlazar cada jornada). |
| `--liga1-release ID` / `--competitions-release ID` | Publicar un release concreto en vez del que apunta `current/manifest.json` (sirve para volver atrás con datos, ver §9). |
| `--smoke` | Después de armar, prueba la API ensamblada (§4). |
| `--smoke-only` | Solo prueba una salida ya armada. |
| `--budget-mb N` | Límite de tamaño en MB (por omisión 500, el de Vercel para una función Python). Advierte al pasar del 80 % y sale con código 3 al pasar del límite (§5). |
| `--all-images` | Copia enteras las carpetas `players/` y `teams/` en vez de solo lo que citan los releases. |
| `--liga1-dir`, `--competitions-dir`, `--fixtures`, `--images-dir` | Cambian de dónde se leen los datos (las pruebas los usan con datos de juguete). |

Códigos de salida: `0` bien; `1` falta algo o no cumple el esquema (el mensaje dice qué); `2` la prueba de humo falló; `3` el tamaño estimado pasa del límite. Con 2 o 3, **no despliegues**.

### Qué contiene la salida

```
.vercel-api/
  app.py  vercel.json  requirements.txt  .python-version  .vercelignore      ← de deploy/vercel-api/
  gronestats/                 solo los módulos que la API puede llegar a importar (35 el 2026-12-15)
  data/liga1/current/manifest.json          el puntero (archivo real, no enlace)
  data/liga1/releases/<id>/                 el release actual: 38 tablas parquet + manifest.json
  data/competiciones/current/manifest.json
  data/competiciones/releases/<id>/         Liga 2 y 3: 15 tablas (la de `player_ids` es opcional) + manifest.json
  data/upcoming/                            fixtures.parquet (+ fixtures_espn.parquet y manual.csv si existen)
  images/players/  images/teams/            solo las fotos y escudos que citan esos releases
```

Cómo se decidió cada cosa, con un ejemplo:

- **Código.** No se copia el paquete `gronestats` entero (trae scrapers, dashboard, datos…). El ensamblador lee el código de `gronestats/api/app.py` y sigue todos los `import`, incluidos los que están *dentro de una función*. Ejemplo: `queries.team_compare_seasons` importa `analysis.season_compare` solo cuando llega una petición; importar `gronestats.api.app` y mirar qué se cargó no lo vería, leer el código sí. El cierre se recalcula en cada ejecución: cuando el 2026-12-15 apareció `web_bundle/parquet_io.py` en el repo, entró solo (de 34 a 35 módulos).
- **Releases.** Solo el actual, como carpeta real (Vercel no garantiza symlinks ni junctions; el ensamblador comprueba al final que no haya ninguno). En `gronestats/data/Liga 1 Peru/web/releases/` hay 52 releases (644 MB el día que lo medí); a Vercel va uno. Solo se copian las tablas del esquema: `stints_pendientes.csv`, que está en `current/`, la API no lo lee y se queda fuera.
- **Imágenes.** La API solo sirve `players/` y `teams/`. De 1427 fotos se llevan las 1170 que citan la tabla `players` de Liga 1 (1117) y la tabla `player_ids` de competiciones con confianza `alta` (53 más, de Liga 2; 23.6 MB en vez de 33.9 MB; cifras calculadas con `plan_images` el 2026-12-22, sin rearmar `.vercel-api/`); de 73 escudos, los 73 que usan los equipos de Liga 1 y de competiciones (incluido `crest_id` de las filiales).
- **Dependencias.** Si el código importa un paquete que `requirements.txt` no trae, el ensamblador se detiene y lo dice. Ya sirvió: `requirements-web.txt` **no lista `scipy`**, pero `gronestats.web_bundle.schema → analysis.lines` lo importa al arrancar; el de despliegue sí lo lista.
- **Validación antes de borrar.** Release inexistente, tabla o columna que falta, clave repetida, release de competiciones en borrador, `fixtures.parquet` ilegible: error con el motivo y la salida anterior queda intacta. Reutiliza `validate_bundle`, `check_release` y `Upcoming`, no reimplementa nada.
- **No borra lo que no es suyo.** Si `--out` apunta a una carpeta con cosas que no son una salida anterior (no tiene el archivo `.gronestats-vercel-api`), se niega; tampoco acepta el repo ni carpetas del proyecto.

### Medido con los datos reales (este PC, 2026-12-16)

| Parte | Tamaño |
|---|---|
| Código (`gronestats/`, 36 módulos) | 0.6 MB |
| Release de Liga 1 | 16.0 MB |
| Release de competiciones | 0.8 MB |
| Partidos programados | < 0.1 MB |
| Imágenes (73 escudos, 1170 fotos) | 26.0 MB |
| **Total de `.vercel-api/`** | **43.3 MB** (42.4 MB medidos con 1117 fotos, más 0.9 MB de las 53 de Liga 2) |

## 3. Python y dependencias

Vercel ofrece Python **3.12 (por omisión), 3.13, 3.14 y 3.15**; **no ofrece 3.11**, que es el que usas en local. Se fijó **3.12** (`.python-version`) por esto:

- `duckdb==0.10.2` (la versión que pide `requirements-web.txt`) tiene rueda `cp312` para Linux x86_64 (18.2 MB comprimida) y **no tiene** rueda `cp313`. Con 3.13 habría que subir DuckDB, y la suite está probada con 0.10.2.
- Las demás versiones son las de `requirements-ci.txt`, que es con lo que el proyecto pasa su suite (`pandas==2.3.1`, `numpy==2.3.2`, `scipy==1.16.1`, `fastapi==0.165.0`), más `starlette==1.10.0` y `pydantic==2.14.4`, que son las que había instaladas al probar. Una prueba comprueba que el despliegue y la CI no se separen. Las dependencias pequeñas que `requirements.txt` no fija (anyio, idna, pytz…) las resolverá Vercel a su última versión.
- **`pyarrow` no va.** La API lee esquemas, columnas y claves de los parquet con DuckDB (`gronestats/web_bundle/parquet_io.py`) y ya no importa pyarrow. Lo único que aún lo importa es el constructor de competiciones (`competitions_validate`, desde `competitions_build`), que corre en tu PC y no entra en el despliegue. La prueba de humo bloquea pyarrow para que, si alguna vez se cuela un `import pyarrow` en el cierre, falle ahí y no en Vercel (§4).
- Comprobé en PyPI (solo metadatos, sin instalar) que duckdb, pandas, numpy, scipy y pydantic-core tienen rueda `cp312` para Linux x86_64, y que `fastapi 0.165.0` y `starlette 1.10.0` piden Python ≥ 3.11 (starlette es una rueda de Python puro).
- No van `uvicorn` (Vercel pone su propio servidor) ni `httpx` (solo lo usan las pruebas).

**Lo que no se pudo hacer:** probar con Python 3.12. No está instalado aquí; las pruebas corrieron en 3.11.5 con las mismas versiones de librerías. Ver §13.

## 4. La prueba de humo

`--smoke` (y el test de pytest) hace esto sobre la carpeta ensamblada:

1. Lanza un Python nuevo con `cwd` en la salida, sin `PYTHONPATH`, sin variables `GRONESTATS_*` de tu shell, sin la raíz del repo en `sys.path` y sin instalaciones editables. **Bloquea pyarrow**: un buscador de módulos lanza `ModuleNotFoundError` para `pyarrow` y `pyarrow.*`.
2. Carga `app.py` por su ruta (como haría Vercel) y comprueba que `app.py` fijó las cuatro variables dentro de la salida y que **todos** los módulos `gronestats.*` cargados salen de la salida.
3. Con `TestClient`: `/v1/status` (200); la tabla de liga de la temporada más reciente; posiciones; el detalle de un partido jugado y sus tramos; jugadores con foto; **una imagen** (escudo y foto, 200 y `image/*`); `compare-seasons` (carga un módulo importado dentro de una función); Liga 2/3 (`/v1/competiciones`, la temporada y sus partidos); `/v1/movimientos` de la temporada más reciente de Liga 1 (200 y sus seis grupos); para Liga 1 y para competiciones, un segundo GET con `If-None-Match` del ETag que devuelve **304**; `POST /internal/reload`, que debe dar **404 o 405** (§10); y al final, que pyarrow no se llegó a cargar.

Prueba de que no es decorativa: los tests parten de una copia de la salida y la rompen de seis maneras: borran `team_tables.py` (se importa al arrancar), borran `season_compare.py` (solo dentro de una función), repiten el primer caso con `PYTHONPATH` apuntando al repo (donde el módulo sí existe), quitan de `app.py` la línea que elimina `/internal/reload`, añaden un `import pyarrow` a un módulo que se carga al arrancar y otro a uno que solo se carga al atender `compare-seasons`. Las seis veces la prueba de humo falla, y falla nombrando el módulo o la comprobación.

Resultado con los datos reales (Liga 1 `20261216_213037`, competiciones `20261206_173910`): 16 comprobaciones OK (2026-12-16). Importar `app.py` y crear la aplicación tardó entre 3.5 y 5.0 s en este PC (varias ejecuciones, disco caliente; una medición anterior, con el disco en frío, dio ~10 s solo en los imports más 1.3 s en crear la aplicación).

## 5. Presupuesto de tamaño

Límite de Vercel para una función Python: **500 MB descomprimido** (documentación de Vercel, página *Vercel Functions Limits*, leída el 2026-12-15).

### Tamaño en Linux

La primera versión de este documento estimó 445 MB para la API con pyarrow escalando lo medido en Windows con el cociente de tamaños de las ruedas. **Esa estimación era corta**: la revisión en frío leyó los tamaños de las ruedas de Linux y dio 469 MB. Aquí uso esos tamaños. Para cada paquete pedí a PyPI el JSON del paquete y, con peticiones `Range` sobre el archivo de la rueda manylinux cp312 x86_64 (o `py3-none-any` si es de Python puro), leí el directorio central del zip y sumé el tamaño descomprimido de todos sus archivos. No descargué ni instalé ninguna rueda. Fecha de lectura: **2026-12-15**.

| Paquete | Instalado en Linux | De ello, archivos `.py` |
|---|---|---|
| scipy 1.16.1 | 115.7 MB | 19.9 MB |
| numpy 2.3.2 | 57.9 MB | 8.2 MB |
| duckdb 0.10.2 | 57.4 MB | 0.2 MB |
| pandas 2.3.1 | 42.5 MB | 20.5 MB |
| otros 16 (pydantic-core 5.4, pydantic 2.0, pytz 1.0, 13 menores 3.4) | 11.8 MB | 4.5 MB |
| **Dependencias** | **285.3 MB** | 53.4 MB |
| Salida `.vercel-api/` (medida) | 42.4 MB | |
| **Total estimado** | **327.7 MB** | |
| Margen sobre 500 MB | 172.3 MB | |

Los 327.7 MB son una **estimación** hecha con la misma fuente (tamaños de rueda de PyPI): **no están medidos en Vercel**. Antes de quitar pyarrow (141.5 MB instalados, 2.6 MB de ellos `.py`) la misma cuenta daba 469.2 MB y un margen de 30.8 MB; la diferencia es exactamente su tamaño.

Contraste con la medición independiente del revisor (mismas ruedas, mismo método): scipy 115.7, pyarrow 141.5, numpy 57.9, pandas 42.5, duckdb 57.4 y 426.9 MB en total con pyarrow. Mis cifras difieren en menos de un 0.1 % en cada una (115.73, 141.48, 57.91, 42.46, 57.38 y 426.77 MB). La tabla vive en `scripts/build_vercel_api.py` (`LINUX_WHEEL_SIZES`, con su fuente y fecha; la fila de pyarrow se conserva para ese contraste) y el ensamblador la usa para el total; un test comprueba que cubre los `requirements.txt` fijados.

Lo que esa suma **no** incluye:

- Los `.pyc`. Según la documentación, Vercel compila los `.py` a bytecode y lo incluye en la función «cuando hay espacio»; el tamaño de ese bytecode no lo medí (los `.py` de las dependencias suman 53.4 MB).
- Las versiones nuevas de las dependencias pequeñas que `requirements.txt` no fija (se usó la versión instalada aquí).
- Cualquier capa o archivo propio del runtime de Vercel.

El script avisa con **ADVERTENCIA** cuando el total estimado pasa de 400 MB (el 80 % del límite) y sale con **código 3** cuando pasa del límite; `--budget-mb` cambia el límite. Hoy no avisa: 327.7 MB.

### El umbral de 225 MiB

Lo que dice la documentación de Vercel (*Vercel Functions Limits*, 2026-12-15):

- El límite normal de una función es 250 MB, y 500 MB para Python.
- Las *funciones grandes* (*large functions*, beta) aceptan paquetes de hasta 5 GB en Node.js, Bun y Python. Exigen *Fluid compute* con *Active CPU*; Fluid compute viene activado por omisión en los proyectos nuevos. Los proyectos nuevos son elegibles por omisión; en los existentes se activa con la variable `VERCEL_SUPPORT_LARGE_FUNCTIONS=1` (con `0` se desactiva, y la variable manda sobre el valor por omisión del proyecto). En un proyecto elegible, solo se usa la beta para las funciones que superan el límite normal.

Lo que dice el revisor, que lo leyó en el código del builder de Python de Vercel (**yo no lo verifiqué y la documentación no menciona este número**): por encima de **225 MiB (≈236 MB)** el builder de Python pasa al modo «hive» (funciones grandes, en beta), y sin un `uv.lock` no hay instalación diferida de las dependencias.

Con 328 MB la API sigue por encima de ese umbral: sin pyarrow cabe con holgura en los 500 MB, pero no baja de los 236 MB, así que lo que se escribió sobre el modo en beta sigue valiendo y no es un plan B para «si no cabe».

Lo que **no se sabe**: cómo se comporta ese modo en la práctica (tiempo de arranque en frío, duración del despliegue, si le sigue aplicando el límite de 500 MB o el de 5 GB), si el proyecto de Alvaro tendrá *Fluid compute* con *Active CPU*, y qué costaría. Tampoco probé si añadir un `uv.lock` cambia algo.

### Cómo ver el tamaño real

En el proyecto de la API, añade la variable de entorno `VERCEL_ANALYZE_BUILD_OUTPUT=1` antes del primer despliegue. Según la documentación, el log de la build lista el tamaño descomprimido de cada función y sus archivos más grandes. Bórrala después.

### `excludeFiles` no sirve aquí

La primera versión de `vercel.json` llevaba `excludeFiles: "**/tests/**"` esperando ahorrar los 38 MB de carpetas `tests/` de las librerías. Se quitó por dos motivos: la salida del ensamblador **no tiene carpetas `tests/`** (hay un test que lo comprueba) y, según el revisor, que lo leyó en el código del builder, `excludeFiles` pasa a `additionalExcludes` y solo filtra el patrón del proyecto, no lo que se instala de `requirements.txt` (la documentación solo dice que el patrón es relativo a la raíz del proyecto). Por eso desaparecieron los «−38 MB» y el escenario de ≈405 MB.

### Propuesta del revisor que queda, **no aplicada**

Es una decisión de Alvaro y toca código de la API; este trabajo no la hace. Según el revisor, **quitar scipy**, con imports perezosos y reescribiendo `gronestats/analysis/season_compare.py:181,203` (`mannwhitneyu` y `norm.pdf/ppf`), llevaría el total de 327.7 a ≈212 MB, **por debajo de los 225 MiB**. Yo solo añado que scipy también lo usan `lines.py` (`sparse`, `binomtest`), `stretches.py:328` y `teammates.py:123` (`t.ppf`), y no comprobé si esas rutas se ejecutan al atender peticiones o solo al construir el bundle; si se ejecutan, habría que reescribirlas también. (La otra parte de la propuesta, quitar pyarrow, ya está aplicada.)

### Otras palancas

- Sacar las imágenes (25 MB) de la función, por ejemplo a Vercel Blob; la documentación recomienda servir los archivos estáticos desde `public/` o un almacenamiento externo. Obliga a cambiar cómo la API arma las URLs de `/assets`.
- Dejar la API en otro sitio (el diseño original ya hablaba de un VPS con Compose y Caddy).

## 6. La protección de despliegues (el punto delicado)

Vercel protege por omisión las URLs de los proyectos. La web llama a la API **de servidor a servidor**, sin sesión de Vercel; si esa llamada cae en una URL protegida, la API responde **401** en vez de datos, y cada página de la web falla con «La API respondió 401 en /v1/release» (es el mensaje de `web/lib/api.ts`).

Qué protege cada ajuste (documentación de Vercel, página *Deployment Protection*):

| Ajuste del proyecto API | Qué queda protegido |
|---|---|
| **Standard Protection** (recomendado por Vercel) | Todo **menos los dominios de producción**. Los despliegues de preview y las URLs propias de cada despliegue (`gronestats-api-abc123.vercel.app`) quedan protegidos. |
| **All Deployments** | Todo, también el dominio de producción. La web recibiría 401. |

El **primer despliegue de un proyecto nuevo es siempre de producción**, aunque no pongas `--prod` (documentación de `vercel deploy`). Consecuencias para esto: con *Standard Protection* la URL de producción nace pública; los despliegues siguientes sin `--prod` serán *previews* y quedarán protegidos; y a la web hay que darle la URL de producción, no la de un despliegue concreto.

Cómo saber en qué caso estás: desde una terminal, sin sesión, `curl -i https://<tu-api>.vercel.app/v1/status`. Un 200 con JSON, bien; un 401, está protegida.

**Opción A (recomendada): que el dominio de producción de la API sea público.** En el proyecto API: *Settings → Deployment Protection*. Deja *Standard Protection* y usa **siempre el dominio de producción** (`https://<tu-api>.vercel.app` o tu dominio propio) en las dos variables de la web, nunca la URL de un despliegue concreto; o bien desactiva *Vercel Authentication* en ese proyecto. Es un caso razonable: la API es de solo lectura, sirve datos públicos de fútbol y **el navegador tiene que poder pedirle las fotos y los escudos** sin iniciar sesión.

**Opción B: el bypass de Vercel («Protection Bypass for Automation»).** En el proyecto API, *Deployment Protection → Protection Bypass for Automation* genera un secreto; quien lo manda en la cabecera `x-vercel-protection-bypass: <secreto>` salta la protección. Dos límites, importantes:

- **La web no manda esa cabecera hoy.** `getJson` en `web/lib/api.ts` hace `fetch(url, { cache: "no-store", next: { tags: ["release"] } })`, sin cabeceras. Usar el bypass exige añadirla en la web (leyendo el secreto de una variable de entorno de la web). No lo hice: la web está fuera de esta pieza.
- **No arregla las imágenes.** Las fotos y los escudos los pide el navegador (`<img src=…>`), que no puede mandar el secreto. Con la API protegida, la web mostraría los datos pero no las imágenes.

Por eso el bypass solo sirve para probar *previews* protegidos. Para comprobar un preview a mano, sin tocar nada: `vercel curl /v1/status --deployment <url-del-preview>` (la CLI se encarga del bypass).

## 7. Primera vez, paso a paso (lo haces tú)

**Una sola vez en tu PC**

```powershell
npm i -g vercel          # la CLI (necesita Node)
vercel login
```

**API**

```powershell
# 1. armar y probar (desde la raíz del repo); si sale con código 2 o 3, no sigas
py -3.11 scripts/build_vercel_api.py --out .vercel-api --smoke

# 2. enlazar con un proyecto nuevo de Vercel (por ejemplo "gronestats-api"); deja vacío el Root Directory
vercel link --cwd .vercel-api
```

Antes del primer despliegue, en el proyecto (*Settings → Environment Variables*): `VERCEL_ANALYZE_BUILD_OUTPUT=1`, para ver el tamaño real (§5). No hace falta ninguna otra variable: `app.py` fija las rutas solo.

```powershell
# 3. primer despliegue: como el proyecto es nuevo, es de PRODUCCIÓN aunque no pongas --prod
vercel deploy --cwd .vercel-api
```

Mira en el log de la build el tamaño de la función (§5) y que no falle por tamaño. Si la build falla, nada queda publicado. Si pasa, **la API ya está en producción**, aunque la web todavía no apunta a ella, así que nadie la usa aún. Comprueba:

```powershell
curl https://<tu-api>.vercel.app/v1/release       # 200 con el release_id de lo que armaste; 401 = protegida, ver §6
```

Si la URL te devuelve 401, aplica la Opción A de §6. Los despliegues siguientes ya distinguen: `vercel deploy --cwd .vercel-api` crea un *preview* (protegido con *Standard Protection*; se prueba con `vercel curl /v1/status --deployment <url>`) y `vercel deploy --cwd .vercel-api --prod` actualiza producción.

Si el comando se queja de demasiados archivos (son ~1300), existe `vercel deploy --archive=tgz` (la documentación lo recomienda para miles de archivos; no lo probé).

**Web**

Opción recomendada: desde vercel.com, *Add New → Project*, importa el repo de GitHub y en **Root Directory** pon `web` (Vercel detecta Next.js). La rama de producción es la que tengas configurada (hoy el trabajo está en `feat/web-v1`; o la fusionas a `main`, o cambias la rama de producción). Variables de entorno, en *Production* y *Preview*:

| Variable | Valor | Para qué |
|---|---|---|
| `GRONESTATS_API_URL` | `https://<tu-api>.vercel.app` | La usa el servidor de Next para pedir los datos. Sin barra final: el código concatena `{URL}/v1/...`. |
| `GRONESTATS_PUBLIC_API_URL` | `https://<tu-api>.vercel.app` | La URL que recibe el **navegador** para fotos y escudos (`web/lib/api.ts`, función `asset`). En Vercel es la misma que la anterior; en Docker eran distintas (red interna frente a dirección pública). |

Si prefieres la CLI: `cd web`, `vercel link` y `vercel deploy --prod` **dejando vacío el Root Directory** del proyecto (si lo pones en `web` y despliegas desde dentro de `web/`, la CLI puede buscar `web/web`; es un comportamiento que recuerdo de la CLI y no pude comprobar aquí).

Comprueba la web: abre la portada, mira que salgan escudos y fotos, y abre `/estado`: debe mostrar el mismo `release_id` que imprimió el ensamblador.

## 8. Cada jornada

```powershell
# 1. datos al día (lo de siempre: /update-matchday o tu pipeline) y bundles de servicio nuevos
py -3.11 -m gronestats.processing.espn_upcoming            # opcional: fechas de las llaves de Liga 1
py -3.11 -m gronestats.web_bundle.build                    # Liga 1: crea releases/<id> y actualiza current
py -3.11 -m gronestats.web_bundle.competitions_build       # Liga 2 y 3, solo si cambiaron

# 2. armar y probar la API con el release nuevo (si sale con código 2 o 3: no despliegues)
py -3.11 scripts/build_vercel_api.py --out .vercel-api --smoke

# 3. publicar
vercel deploy --cwd .vercel-api --prod

# 4. comprobar que Vercel sirve el release nuevo
curl https://<tu-api>.vercel.app/v1/release
```

Si en el paso 1 tu pipeline ya construyó los bundles, salta esas dos líneas. Si la prueba de humo falla, **no despliegues**: el mensaje dice qué comprobación falló.

### ¿Hay que avisar a la web?

Lo que leí en el código (no lo ejecuté en Vercel):

- `web/lib/api.ts` pide cada dato con `fetch(…, { cache: "no-store", next: { tags: ["release"] } })`, y `web/app/layout.tsx` declara `export const dynamic = "force-dynamic"`. Con `no-store` y página dinámica, Next **no guarda esas respuestas ni las páginas**: la etiqueta `release` está puesta, pero no hay nada guardado que invalidar. Cada visita vuelve a preguntarle a la API.
- En todo `web/` **no hay ninguna llamada a `revalidateTag` ni a `revalidatePath`**. El documento de diseño (`docs/superpowers/specs/2026-11-26-gronestats-web-design.md`, línea 92) preveía cachear las páginas y revalidar por etiqueta cuando el script de despliegue avisara de un release nuevo; eso no está implementado.
- Consecuencia: **tras desplegar la API no hay que redesplegar ni revalidar la web.** El dato nuevo aparece en la siguiente visita. (Esto vale mientras no cambie el código de la web.)
- Si algún día se activa el caché de páginas, la etiqueta `release` se invalida con `revalidateTag("release")` desde una ruta de la web que hoy no existe; mientras tanto, la alternativa es redesplegar la web.

## 9. Volver atrás

**Con Vercel (rápido):**

```powershell
vercel rollback                          # al despliegue de producción anterior
vercel rollback <url-de-un-despliegue>   # a uno concreto
vercel promote <url-de-un-despliegue>    # promover cualquier despliegue a producción
```

En el plan Hobby, según la documentación de la CLI, `rollback` solo permite volver **al despliegue de producción inmediatamente anterior**. Tras un rollback, la documentación de *Instant Rollback* dice que se desactiva la asignación automática del dominio de producción a los despliegues nuevos hasta que hagas `vercel promote <despliegue>`; si después de volver atrás vas a subir otra jornada, acuérdate.

**Con datos (no depende del plan), pero con un límite:** los releases viejos siguen en tu PC (`releases/<id>`). Rearma con uno anterior y vuelve a desplegar:

```powershell
py -3.11 scripts/build_vercel_api.py --out .vercel-api --liga1-release 20261206_173625 --smoke
vercel deploy --cwd .vercel-api --prod
```

El límite: **solo sirven los releases que validan con el esquema de hoy**. El esquema subió a **1.20.0** el 2026-12-16 (tablas `club_seasons` y `club_movements`, los movimientos de clubes): medido ese día con `validate_bundle` (Liga 1) y `check_release` (competiciones), de **57 releases de Liga 1 solo 4 validan** (el más antiguo, `20261216_101316`; cada reconstrucción del día añadió uno válido) y de 36 de competiciones validan 17 (el más antiguo, `20261204_124511`). Antes de ese cambio (esquema 1.19, 2026-12-15) eran 9 de 52. Los demás fallan porque les faltan tablas o columnas que el esquema de hoy exige. Con uno que no valida, el ensamblador se niega y dice qué tabla falla; no hay forma de volver más atrás con datos sin reconstruir ese release. **Cada cambio de esquema recorta esa lista**: si necesitas poder volver a un release, conserva el `.vercel-api/` de la jornada o rehaz el release con `py -3.11 -m gronestats.web_bundle.build`.

Un rollback de Vercel vuelve también al **código** de aquel despliegue; rearmar con otro `--liga1-release` cambia solo los datos.

**Competiciones, esquema 1.3.0 (2026-12-18):** la tabla `matches` ganó `home_pens` y `away_pens` (la tanda de penales) y la API nueva **exige** esas columnas: un release de competiciones anterior (1.2.0) ya no se abre con el código nuevo (404 «competiciones no disponibles» al arrancar o 409 en `/internal/reload`), y por eso volver atrás con `--competitions-release` solo sirve con releases 1.3.0 o posteriores. El código viejo sí abre un release 1.3.0, porque solo añade columnas. **Orden al desplegar:** primero reconstruir el paquete (`competitions_build`) y armar `.vercel-api`, después reiniciar la API o desplegar; nunca el código nuevo sobre un `current` viejo. `.vercel-api/` es una copia generada y no se actualiza sola: regenérala con `scripts/build_vercel_api.py`.

**Competiciones, esquema 1.6.0 (2026-12-21):** la tabla `lineups` ganó `seq` (el lugar de cada jugador en la lista de su club en la ficha; con él la API calcula `est_x` y `est_y`, el XI estimado de Liga 2 y 3) y, como en 1.3.0, la API nueva **exige** la columna: un release 1.5.0 ya no se abre con el código nuevo y el código viejo sí abre uno 1.6.0. **Mismo orden al desplegar:** primero reconstruir el paquete de competiciones y armar `.vercel-api`, después reiniciar la API o desplegar. La tabla del estimador (`gronestats/analysis/xi_estimate.py::XI_TABLE`) se recalcula con `py -3.11 scripts/fit_xi_estimate.py --check`.

## 10. Qué hay en `vercel.json` y en `app.py`, y por qué

```json
{ "functions": { "app.py": { "maxDuration": 60 } } }
```

- **`maxDuration: 60`.** Medí 25 rutas sobre la salida real (3 llamadas cada una, en este PC con Windows, 2026-12-15, con la caché de disco caliente), repetido en 5 ejecuciones. La más lenta fue `compare-seasons` con `n_boot=20000`: 0.76–0.93 s (1.49 s en una medición anterior con el PC cargado por otra suite, y 1.23 s según el revisor). Siguen `peers` 0.30–0.43 s (revisor 0.31–0.42), `history` 0.15–0.19 s (revisor 0.16–0.24) y `simulator` con `n=20000` 0.16–0.20 s (revisor 0.22); el resto de las 25 rutas, 0.11 s o menos. Con *Fluid compute* la documentación da 300 s por omisión y como máximo en Hobby; 60 s es un tope más corto a propósito, muy por encima de cualquiera de esas rutas, y es el valor del ejemplo de FastAPI de la documentación. La clave es `app.py` porque la documentación pide indexar `functions` por el archivo de entrada.
- **Sin `excludeFiles`** (§5). **Sin `headers`, a propósito.** La API ya pone `ETag` (por release y por URL) y `Cache-Control: public, max-age=60, stale-while-revalidate=600`, y responde 304 a `If-None-Match`. Una regla de cabeceras en `vercel.json` podría pisar o duplicar eso. Además, según la documentación de Vercel, el CDN guarda respuestas de funciones cuando llevan `s-maxage` (o `CDN-Cache-Control`); el `Cache-Control` de la API no lo trae, así que **probablemente cada petición ejecuta la función** (no verificado). Si algún día hace falta cachear en el CDN, la forma correcta es que la API envíe `s-maxage` (con el ETag por release no hay riesgo de datos viejos), no una regla paralela en `vercel.json`.
- **`.python-version` = `3.12`**, **`requirements.txt`** con versiones fijas y sin pyarrow, **`.vercelignore`** (`__pycache__`, `*.pyc`, el archivo marcador).
- **`app.py`.** Fija con `os.environ.setdefault` las cuatro variables (`GRONESTATS_WEB_BUNDLE`, `GRONESTATS_COMPETITIONS_BUNDLE`, `GRONESTATS_UPCOMING_FIXTURES`, `GRONESTATS_IMAGES_DIR`) hacia rutas relativas a su propio archivo, añade su carpeta a `sys.path` y expone `app = create_app()`. `setdefault` deja que una variable ya definida gane: sirve para probar otro release, no hace falta en Vercel.
- **`app.py` quita `POST /internal/reload`.** Justo después de `create_app()` filtra esa ruta de `app.router.routes`, sin tocar `gronestats/api/app.py`. Motivo: la API la protege solo mirando `request.client.host`, y la lista de IP locales incluye `"testclient"`; detrás del proxy de Vercel no se sabe qué IP ve ASGI, y si fuera `127.0.0.1` cualquiera podría lanzar la recarga. En Vercel no sirve para nada, porque cada cambio de datos es un despliegue nuevo. La prueba de humo comprueba que `POST /internal/reload` responde 404 (o 405) sobre la salida ensamblada y hay un test que lo rompe a propósito: sin esa línea, `TestClient` (que llega como `testclient`) recargaría el release y la comprobación falla.

## 11. Qué se publica

Todo lo que hay en `.vercel-api/` se sube a Vercel con `vercel deploy`, y lo que la API sirve (JSON de las tablas, imágenes en `/assets`) es público si la URL de producción lo es (§6). Medí el contenido de la salida real el 2026-12-15:

**Imágenes** (1190 archivos: 726 PNG, 270 JPG, 194 WebP). No modifiqué ninguna. Metadatos que viajan con ellas:

| Metadato | Cuántas imágenes |
|---|---|
| XMP que menciona Canva (con el nombre de autor de una cuenta de Canva) | 120 PNG (el revisor contó 119; yo conté los archivos cuyo XMP nombra a Canva, sin separar el campo de autor) |
| `Software` = paint.net (varias versiones; las más frecuentes, 4.2.4 y 4.1.5) | 214 JPG |
| EXIF `Artist` | 8: 3 con el mismo nombre de pila (el que halló el revisor), 4 con nombre y apellido de fotógrafos distintos y 1 con un alias (el revisor solo contó las 3 primeras) |
| Bloque GPS en el EXIF | 4 JPG, que traen solo el número de versión; ninguna lleva latitud ni longitud |

Quitar esos metadatos o dejarlos es decisión de Alvaro; no probé ninguna herramienta para limpiarlos.

**Texto y datos.** Busqué en todo lo que no es imagen rutas locales (`C:\Users`, `/Users/`), `.env`, claves y tokens:

- No hay rutas locales ni archivos `.env`. La coincidencia con `.env` es `os.environ` en `app.py`.
- Aparece el nombre de pila del autor, «Alvaro», en comentarios de código de `lines.py` y `title_race.py`, y como ejemplo en el texto de ayuda de una función de `queries.py`. También es parte del nombre de un técnico en `coach_matches.parquet` de competiciones: es un dato deportivo, no el autor.
- «token» aparece como nombre de variable en el código; no hay claves ni secretos.
- Los parquet llevan solo el metadato `pandas` del esquema (sin rutas ni nombres) y `created_by: parquet-cpp-arrow 21.0.0`. La búsqueda de texto *dentro* de los datos de los parquet no es concluyente porque van comprimidos.
- Los `manifest.json` no llevan rutas locales. El de Liga 1: `release_id`, fechas de construcción y de los datos, el registro de descargas (`ledger`), los modelos, las pasadas de minutos (`stints`) y el conteo de filas por tabla. El de competiciones, además: la fuente (DeChalaca), los huecos conocidos, los avisos y los nombres de los CSV de apoyo que usó (`inputs`) con un hash corto de cada uno, y rutas relativas de archivos de origen (p. ej. `…/2023/cards.parquet`).

## 12. Mantenimiento

- **Se añade un `import` nuevo en la API:** el cierre lo recoge solo al volver a armar.
- **Se importa un paquete de terceros nuevo:** el ensamblador falla con «faltan dependencias en el requirements.txt de despliegue». Añádelo en `deploy/vercel-api/requirements.txt` y en `requirements-ci.txt` con la misma versión (un test comprueba que no se separen) y añade su fila en `LINUX_WHEEL_SIZES` (un test y el propio ensamblador avisan si falta o si la versión no coincide). Para leer una fila: pide a PyPI el JSON del paquete, busca la rueda manylinux cp312 x86_64 (o `py3-none-any`), lee el directorio central del zip (por ejemplo con `zipfile.ZipFile` sobre peticiones `Range`) y suma `file_size` de todos los archivos.
- **Alguien reintroduce pyarrow en el código de la API:** la prueba de humo falla («bloqueado en la prueba de humo»). Si de verdad hace falta, ponlo en `requirements.txt`, quita `pyarrow` de `SMOKE_BLOCKED` en el script, y mira el total (§5: +141.5 MB).
- **Cambia el esquema de un bundle:** `validate_bundle` / `check_release` lo detectan al armar, antes de borrar nada.
- **Pruebas:** `py -3.11 -m pytest tests/test_build_vercel_api.py -q` (datos de juguete, de 40 a 75 s según la carga del PC; incluye las pruebas de humo sobre una salida ensamblada).
- `.vercel-api/` y `.vercel/` están en `.gitignore`.

## 13. No verificado

Nada de esto lo pude comprobar; está ordenado de más a menos peligroso para el primer despliegue.

1. **Que todo instale y arranque en Vercel.** Nunca se desplegó. Las pruebas corrieron en **Python 3.11.5 / Windows**; Vercel usará 3.12 / Linux, que no tengo instalado. Las ruedas `cp312` existen (miradas en PyPI), pero no instalé nada.
2. **El tamaño real de la función en Linux.** 327.7 MB sale de leer el tamaño descomprimido de las ruedas (el revisor y yo coincidimos en menos de un 0.1 % en las cinco grandes) más los 42.4 MB medidos de la salida, pero no incluye los `.pyc` que Vercel compila «cuando hay espacio» (53.4 MB de `.py` en las dependencias), las versiones nuevas de las dependencias que no se fijan, ni nada propio del runtime. Margen: 172.3 MB sobre 500 MB. El primer despliegue con `VERCEL_ANALYZE_BUILD_OUTPUT=1` lo dirá.
3. **El modo de más de 225 MiB.** Es un dato del revisor, leído en el código del builder; no lo verifiqué y la documentación no lo menciona. Con 328 MB la API está por encima. Tampoco sé cómo se comporta en la práctica (arranque en frío, duración del despliegue, qué límite aplica allí), ni si el proyecto de Alvaro tendrá *Fluid compute* con *Active CPU*.
4. **Que `excludeFiles` no filtre las dependencias.** También es un dato del revisor (el código del builder lo convierte en `additionalExcludes`); la documentación solo dice que el patrón es relativo a la raíz del proyecto. Por eso se quitó de `vercel.json`.
5. **Qué IP ve ASGI detrás del proxy de Vercel.** No lo sé; por eso `app.py` quita `POST /internal/reload` en vez de fiarse de la comprobación de IP de la API. Comprobé que la ruta no existe en la salida ensamblada (404), no que Vercel la deje de servir por otro camino.
6. **La memoria.** Pico de *working set* de Windows tras 75 llamadas a 25 rutas, con pyarrow: 309 y 316 MB en dos ejecuciones; sin pyarrow, 278 MB en dos ejecuciones (177–178 MB justo tras arrancar), y 359 MB tras 18 peticiones según el revisor (con pyarrow). Es una medición de Windows, no de Vercel ni de Linux. La documentación da 2 GB / 1 vCPU por función en Hobby.
7. **El límite de 9 releases para volver atrás con datos** (§9). Es el resultado de validar los 52 releases con el esquema del 2026-12-15; cambia con cada cambio de esquema.
8. **Tu plan de Vercel** (Hobby o Pro): rollback a cualquier despliegue (Hobby: solo al anterior, según la CLI) y que se pueda desactivar *Vercel Authentication* en tu plan.
9. **Arranque en frío en Vercel.** En este PC, importar `app.py` y crear la aplicación (importar pandas, scipy y duckdb, validar 38 tablas y abrir DuckDB sobre 16 MB de parquet) tarda de 3.5 a 5 s con disco caliente y ~10 s en frío. En Vercel no está medido.
10. **DuckDB en un sistema de archivos de solo lectura.** El código no escribe nada, y DuckDB en memoria no debería necesitar escribir (el lector de parquet viene incorporado; no carga extensiones), pero no lo probé en Vercel. Ahora DuckDB también lee los esquemas y las claves (antes lo hacía pyarrow), lo que sí cubre la prueba de humo en local.
11. **Si Vercel convierte `/assets/...` en archivos del CDN.** La documentación dice que los `app.mount(..., StaticFiles(...))` se promueven al CDN al construir. Aquí el montaje ocurre dentro de `create_app()`, con rutas calculadas; no sé si Vercel lo detecta. Si lo detecta, las imágenes se sirven desde el CDN (siguen dentro de la función, que las necesita para saber qué escudos existen). Si no, las sirve la función. Ambos casos funcionan.
12. **El ETag y el 304 tras el CDN de Vercel.** Los comprobé con `TestClient` contra la aplicación, no a través de Vercel.
13. **Que la web se comporte como lo leí** (sin caché de páginas): lo deduje del código; no vi la web corriendo en Vercel.
14. **La respuesta exacta de una API protegida** (el 401) y el efecto en la web: se explica con lo que dice la documentación y el código de `getJson`, sin probarlo. Tampoco comprobé que `<tu-api>.vercel.app` cuente como «dominio de producción» (público con *Standard Protection*); la documentación habla de dominios de producción en general. Si te devuelve 401, usa la Opción A de §6 apagando *Vercel Authentication*.
15. **`vercel link` / `deploy` con la carpeta `.vercel-api`**: los comandos salen de la documentación de la CLI; no ejecuté `vercel`. Tampoco que ~1300 archivos pasen sin `--archive=tgz`, ni que el primer despliegue sea de producción (lo dice la documentación de `vercel deploy`).
16. **El comportamiento de Root Directory = `web` al desplegar con la CLI desde dentro de `web/`** (§7).
17. **Región de las funciones** y su efecto en la latencia web → API: no se tocó (ambos proyectos usan la que Vercel elija por omisión; la documentación dice `iad1`).

Hallazgos de paso que no toqué (fuera de mis archivos): `requirements-web.txt` no lista `scipy` aunque la API lo importa al arrancar (y sigue listando pyarrow, que la API ya no necesita), y el diseño de la web habla de revalidar por etiqueta algo que el código no hace.

## 14. Qué cambió respecto a las versiones anteriores

- **pyarrow ya no se despliega** (2026-12-15): `requirements.txt` lo quita, el cierre del código ya no lo importa y la prueba de humo lo bloquea. El total estimado pasó de 469.2 a 327.7 MB (§5).
- El tamaño dejó de ser una estimación escalada desde Windows (≈445 MB, corta) y pasó a salir de las ruedas de Linux leídas en PyPI. El objetivo de 250 MB se retiró: no lo alcanza ni la propuesta que queda (§5).
- Se quitó `excludeFiles` de `vercel.json`, y con él los «−38 MB» y el escenario de ≈405 MB.
- El umbral de 225 MiB y las funciones grandes se describen como lo que son (§5), sin «depende de tu plan».
- El primer despliegue es de producción, no de *preview* (§6 y §7).
- `app.py` quita `POST /internal/reload` y la prueba de humo lo comprueba (§10).
- El ensamblador avisa a partir de 400 MB, sale con código 3 al pasar el límite y acepta `--budget-mb`.
- Latencias, memoria, límite de releases para volver atrás y la sección «Qué se publica» (§9, §10, §11, §13).
