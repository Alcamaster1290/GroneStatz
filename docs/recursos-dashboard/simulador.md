# Simulador del torneo

Hecho el **2026-11-28**. Código: `gronestats/analysis/scenario.py` (estado del torneo y simulación), `gronestats/api/queries.py` (`simulator`, `parse_hypotheses`), `web/app/simulador/page.tsx`, `web/components/{ScenarioTeams,ScenarioMatches,AutoSubmit}.tsx` y `web/lib/simulator.ts`. Pruebas: `tests/test_scenario.py`, `tests/test_api_simulator.py`, `web/lib/simulator.test.ts` y las comprobaciones de `scripts/smoke_web.py` y `scripts/check_links.py`.

Reutiliza el Elo con altitud y el Monte Carlo de [`importancia-y-probabilidad.md`](importancia-y-probabilidad.md) (K 20, ventaja de local 70, 60 puntos Elo por cada 1.000 m, σ de rating 120, 3.000 simulaciones) y lo vuelve interactivo: «¿y si ese partido terminaba distinto?».

## Qué hace (`/simulador?season=&torneo=&fecha=&real=&m<partido>=`)

1. Eliges temporada, torneo (Apertura o Clausura) y **desde qué fecha** simular (de «antes del torneo» a la última). Lo jugado hasta esa fecha es el estado; lo demás se simula.
2. De cada partido que falta eliges **1** (gana el local), **X** (empate) o **2** (gana la visita), como en una quiniela; lo que no eliges lo simula el Elo. Debajo de cada partido se ve su probabilidad de 1, X y 2 según el Elo y, si el torneo ya terminó, el resultado real.
3. La tabla muestra por equipo la probabilidad de campeonar **con la flecha del cambio frente a la base** (simular todo con el Elo, mismos números aleatorios), la de podio, los puntos finales esperados con el 80 % central, y en un torneo terminado la tabla real.
4. **Partir de los resultados reales**: fija cada partido que faltaba a su marcador real. Así el torneo termina como terminó y cambiar un solo partido responde «¿qué habría pasado si…?».
5. Cada cambio recalcula la página sin recargarla (≈200 ms) y deja el escenario en la URL, que se puede compartir. Sin JavaScript el formulario funciona con el botón «Simular».

La fecha por omisión es la actual si el torneo está en curso, y cuatro fechas antes del final si ya terminó (en los de 17 o 19 fechas, la 13 o la 15). Se llega desde la tabla de la liga, la ficha del equipo, el detalle de un partido («Simular el torneo desde antes de este partido», con los resultados reales como base) y el encabezado.

## Reglas

- **Estado en la fecha F.** Un partido está jugado si su fecha de torneo es menor o igual que F y tiene marcador. Un aplazado sin marcador sigue por jugar. Los ratings son los del Elo partido a partido hasta ese punto: todo lo anterior al torneo más lo jugado de él; no cambian durante lo simulado (como en `title_race`). Un partido adjudicado suma puntos y no mueve el Elo.
- **Hipótesis.** `m<partido>=L|E|V` fija el marcador mínimo 1–0, 0–0 o 0–1 (la API acepta cualquier `partido:goles-goles`). Un partido ya jugado en esa fecha se ignora y la pantalla lo avisa, de modo que cambiar la fecha no rompe un enlace.
- **Base y escenario comparten números aleatorios** (ratings con σ, tiradas y desempates): la diferencia entre ambos es el efecto de las hipótesis, no ruido. La semilla es fija, así que la misma petición da siempre lo mismo.
- **Desempate.** Puntos, diferencia de gol y azar. Si todo lo que queda está fijado (por ejemplo, con los resultados reales) la tabla es una sola y se desempata también por goles a favor, como la oficial.
- **Sanciones de puntos.** No se modelan hacia adelante (`title_race` tampoco), pero las de un torneo terminado, que ya son un hecho, se derivan de la tabla oficial y se suman a los puntos finales (UTC, −5 en el Apertura y el Clausura 2026). La pantalla las rotula.
- **Solo Apertura y Clausura.** El campeón del año sale de una final que el bundle no tiene; el descenso y las copas dependen de la acumulada y de reglas que tampoco están en los datos.

## Verificación (datos reales, 2022-2026)

- Los ratings que calcula la API coinciden con los de `title_probability` en los 10 torneos (diferencia máxima 0,049 puntos Elo, el redondeo a un decimal).
- Con `real=true` desde antes del torneo, **los puntos y los puestos reproducen la tabla oficial en los 10 torneos**, sanciones y desempates incluidos. Antes de añadir las sanciones y los goles a favor fallaban los puntos de uno y los puestos de tres torneos: empates exactos en puntos y diferencia de gol que la tabla oficial resuelve por goles a favor.
- Sin hipótesis, la base es idéntica a `title_race._title_probabilities` con la misma semilla (prueba con tolerancia 1e-12).
- Ejemplo (Clausura 2026 tras la fecha 13): Universitario 42,6 % de campeonar; si pierde 2–0 con Atlético Grau baja a 19,0 % (−23,6 pp) y Alianza Lima sube de 14,1 % a 21,1 %. El campeón real, Sport Huancayo, tenía 15,2 %.
- Tiempo de respuesta: 40 ms con 3.000 simulaciones y 100 ms con 10.000 (rango admitido, 500 a 20.000).

## Límites

- Es una estimación: no ve lesiones, plantillas ni suspensiones, y σ = 120 se calibró con 10 torneos.
- Con 3.000 simulaciones el error de una probabilidad cercana al 50 % es de unos ±0,9 puntos; una cifra pequeña (por debajo de 1 %) no distingue bien un 0,1 % de un 0,3 %.
- Un resultado elegido vale como un gol de diferencia; para otro marcador hay que usar la API (`h=partido:3-0`).
- Los equipos nuevos arrancan con rating 1450 (2022 es calentamiento): las probabilidades de 2022 son poco informativas.
- Cada simulación fija los ratings: no hay «racha» dentro de lo simulado.

## Llaves finales (2026-11-29)
El selector de torneo tiene una tercera opción, «Llaves finales» (`torneo=Llaves`): quién clasificó a la fase final de fin de año, cada llave con sus partidos y la probabilidad de cada equipo de llegar a la final y de ser campeón. Lo jugado es un hecho, lo que falta se simula con el mismo Elo y se puede elegir 1, X o 2 en cualquier partido con equipos conocidos (`k_<llave>_<partido>=L|E|V`, por ejemplo `k_semi1_2=L`). Reglas por año, fuentes y supuestos: [definicion-del-campeonato.md](definicion-del-campeonato.md). API: `GET /v1/seasons/{temporada}/final-stage`.
