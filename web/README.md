# GroneStats web (v1)

Next.js 14 (App Router, TypeScript, Tailwind) que renderiza en el servidor las pantallas de análisis de la Liga 1 con los datos de la API (`gronestats/api`). Diseño: `docs/superpowers/specs/2026-11-26-gronestats-web-design.md`; plan: `docs/superpowers/plans/2026-11-26-gronestats-web-v1.md`.

## Arrancar todo en local

Desde la raíz del repo, con un solo comando (construye el release si falta, levanta la API y la web y abre el navegador):

```
py -3.11 scripts/dev_web.py
```

Por partes:

```
py -3.11 -m gronestats.web_bundle.build     # release de servicio -> gronestats/data/Liga 1 Peru/web
py -3.11 -m gronestats.api                  # API en 127.0.0.1:8000
cd web && npm install && npm run build && npm run start   # web en 127.0.0.1:3000
py -3.11 scripts/smoke_web.py               # comprueba cada página con datos reales
```

Para desarrollar la web con recarga en caliente: `npm run dev` en lugar de `build` y `start`.

## Pantallas

| Ruta | Contenido |
|---|---|
| `/` | redirige a la liga de la última temporada |
| `/liga/[temporada]/[torneo]` | **animación de la evolución de los puntos por jornada** (barras que suben y bajan de puesto; ▶, pausa, velocidad, barra deslizante y seguir a un equipo), debajo de la tabla y en una sola fila junto al gráfico de **probabilidad de campeonar fecha a fecha** (pestañas Apertura, Clausura y Acumulado; ordenar la tabla no los reinicia); tabla de liga (Apertura, Clausura o Acumulada, tras cada fecha) con estadísticas de equipo (xG, posesión, tiros, tiros al arco, córners, atajadas, faltas, tarjetas), filtros **Condición** (general, local, visitante) y **Valores** (promedio por partido o totales acumulados), orden por cualquier columna (`?cond=&valores=&orden=&dir=`) y probabilidad de campeonar |
| `/comparador/clubes?season=&a=&b=` | dos clubes frente a frente con 51 estadísticas de equipo en 7 grupos (barras de dos lados, puesto en la liga y promedio de la liga); filtros torneo, condición y «lo que hace» o «lo que le hacen» (`&torneo=&cond=&lado=`) |
| `/comparador/jugadores?season=&ids=` | de 2 a 4 jugadores de la misma posición lado a lado: cifras por 90 y percentil de cada uno; buscador para agregar (`&q=`) |
| `/equipos/[slug]?season=&torneo=` | resumen, probabilidad, partido a partido (rival, altitud, xG, formación declarada, importancia), plantel |
| `/jugadores?season=` | líderes de la temporada (goles, asistencias, G+A, xG, tiros al arco, pases clave, atajadas, valoración) y tabla de todos los jugadores con búsqueda, equipo, posición, minutos mínimos, edad, valores (totales o por 90) y orden por columna (`?q=&equipo=&rol=&min=&edad_min=&edad_max=&valores=&orden=&dir=&pag=`) |
| `/jugadores/lista?ids=` | lista corta: los jugadores marcados con ★ (se guardan en el navegador y viajan en la URL, así que se comparten) |
| `/jugadores/[slug]?season=` | ficha: totales, perfil de scouting (percentiles por posición y jugadores parecidos), mapa de tiros con xG, heatmap, historial por temporada |
| `/partidos?season=` | buscador de partidos: marcador, xG, posesión y tiros de cada partido, con filtros de torneo, fecha, equipo (y su rival, condición y resultado), jugados o pendientes, texto y fechas, y un resumen del conjunto (`?torneo=&fecha=&equipo=&rival=&cond=&res=&estado=&q=&desde=&hasta=&orden=&dir=&pag=`) |
| `/partidos/[id]` | ruta, marcador, formaciones, **estadísticas de la transmisión y por grupo (51 de equipo, barras de dos lados), curva de impulso, posiciones promedio de ambos equipos, arqueros con sus atajadas**, tiros de ambos equipos, jugadores, los demás partidos de la fecha y enlaces a los partidos entre ambos y al comparador |
| `/simulador?season=&torneo=&fecha=&real=&m<partido>=` | **simulador del torneo**: desde cualquier fecha de un Apertura o Clausura, fija el resultado de partidos que faltan (1, X o 2; o parte de los resultados reales) y ve cuánto cambia la probabilidad de campeonar, el podio y los puntos finales de cada equipo frente a simular todo con el Elo; recalcula en el momento y el escenario viaja en la URL |
| `/estado` | cobertura de datos, huecos conocidos, modelos y releases |

Definiciones del scouting (rol, percentiles, similitud, qué métricas existen en cada temporada): `docs/recursos-dashboard/scouting-jugadores.md`.

Simulador (reglas, verificación contra las tablas oficiales y límites): `docs/recursos-dashboard/simulador.md`. Comparador (reglas de cálculo y qué hay en cada temporada): `docs/recursos-dashboard/comparador.md`. Carrera de puntos, buscador de partidos y mapa de navegación entre pantallas: `docs/recursos-dashboard/partidos-carrera-y-navegacion.md`.

Todavía «próximamente»: estilo de juego, contextos, compañeros y tarjetas para compartir.

## Variables de entorno (servidor)

| Variable | Por defecto | Para qué |
|---|---|---|
| `GRONESTATS_API_URL` | `http://127.0.0.1:8000` | dirección de la API desde el servidor de Next |
| `GRONESTATS_PUBLIC_API_URL` | la anterior | dirección de la API desde el navegador (fotos y escudos) |
| `NEXT_OUTPUT` | — | `standalone` para construir la imagen de Docker |

## Pruebas

`npm test` (Jest: formato, fechas, slugs, geometría de la cancha, filtros de jugadores, partidos y comparador, lista corta y la animación), `npm run typecheck`, y con la API y la web en marcha `scripts/smoke_web.py` (cada página responde con su contenido) y `scripts/check_links.py` (ningún enlace roto, encabezado completo y enlaces entre pantallas).

## Convenciones del diseño

- Un dato ausente se muestra como «—» o «sin dato», nunca como 0 (las tarjetas, por ejemplo, no vienen en el origen).
- Toda cifra derivada muestra su n; con menos de 6 partidos se atenúa.
- ⚠ solo marca una formación declarada cuyo número de defensas no coincide con el de los 11 titulares.
- El nivel del rival va en texto, no solo en color; los colores de club se mezclan con el color del texto del tema para que no desaparezcan sobre fondo oscuro.
- Coordenadas (`lib/pitch.ts`): en los tiros, `x` es la distancia al arco que se ataca; en el heatmap y las posiciones medias, `x` va en dirección de ataque y `y` = 0 queda abajo (cancha `opta`, el dibujo de Streamlit girado sin espejo).
