# Definición del campeonato: las llaves finales («Grand Final»)

Cómo se definió el campeón nacional de la Liga 1 cada año de los datos (2022 a 2026), de dónde sale cada regla y cómo la usa el simulador. Revisado el 2026-11-29 con prensa y enciclopedia; las bases oficiales de cada año no se pudieron abrir (ver «Lo que no está confirmado»).

## Regla común

El campeón es quien gana el Apertura **y** el Clausura. Si son equipos distintos, una fase final de llaves a ida y vuelta lo decide:

- Clasifican el ganador de cada torneo corto, solo si terminó entre los primeros de la tabla acumulada, y los **dos mejores de la acumulada**.
- Un ganador de torneo que además es uno de los dos mejores de la acumulada pasa **directo a la final**; si lo son los dos, no hay semifinales.
- Cada llave se juega a ida y vuelta: gana quien suma más **puntos** en los dos partidos, luego la **diferencia de gol** y, si sigue igual, los **penales** (sin alargue). Antes de 2023 se habría jugado un tercer partido; no hizo falta.
- Si un mismo equipo gana los dos torneos es campeón sin jugar. Desde 2025 la fase final se juega igual, pero **por el subcampeonato y los cupos a la Libertadores**: tercero contra cuarto de la acumulada («Fase 1») y el ganador contra el segundo («Fase 2»).
- El mejor ubicado en la acumulada juega la **vuelta en casa**. Así fue en las seis llaves que hay en los datos; el simulador lo usa para los partidos que aún no tienen fecha.

## Año por año

| Año | Ganador Apertura | Ganador Clausura | Acumulada (1.º y 2.º) | Qué pasó | Campeón |
| --- | --- | --- | --- | --- | --- |
| 2022 | Melgar | Alianza Lima | Sporting Cristal 79, Alianza Lima 77 | Alianza Lima (Clausura y 2.º) pasó directo a la final. Semifinal: Melgar 2–0 y 2–0 a Sporting Cristal (4–0). Final: Melgar 1–0 y Alianza Lima 2–0; empate en puntos y gana Alianza por diferencia de gol (2–1) | Alianza Lima |
| 2023 | Alianza Lima | Universitario | Alianza Lima 79, Universitario 73 | Los dos ganadores eran los dos mejores: final directa, Universitario 1–1 y 2–0 | Universitario |
| 2024 | Universitario | Universitario | Universitario 77, Sporting Cristal 74 | Ganó los dos torneos: campeón sin llaves | Universitario |
| 2025 | Universitario | Universitario | Universitario 79, Cusco FC 70 | Ganó los dos torneos: campeón sin llaves. Llave por el subcampeonato: Fase 1 Sporting Cristal 1–1 y 3–3 con Alianza Lima (penales 5–4), Fase 2 Cusco FC 2–1 a Sporting Cristal (1–0 y 0–2) | Universitario |
| 2026 | Alianza Lima | Sport Huancayo | Alianza Lima 72, Universitario 61 | Alianza Lima (Apertura y 1.º) pasa directo a la final; semifinal Sport Huancayo contra Universitario (primer partido en Huancayo) | por definir |

En 2022 el título lo decidió la diferencia de gol, y en la Fase 1 de 2025 los penales.

Tope de la acumulada para que un ganador de torneo clasifique: **8** en 2022 (enciclopedia), **7** en 2023 y 2024 (nota de prensa sobre las bases de 2024: «mismo sistema que 2023»), **7** en 2025 (se asume; ninguna fuente lo dice, y ese año no importó) y **7** en 2026 (prensa; la enciclopedia dice 8). Solo cambia el resultado si un ganador de torneo termina justo octavo.

## Lo que se ve en la fuente de datos

Los partidos de las llaves son los que la fuente llama «Primera Division, Grand Final»: 2022 (4 partidos), 2023 (2), 2025 (4) y ninguno en 2024. En 2026 todavía no están en los datos (último partido cargado: 22 de noviembre). Tres cosas a tener en cuenta:

- La numeración de fecha de la fuente no ordena nada (en 2022 la final trae el 1 y la semifinal el 2): las llaves se arman por pareja de equipos.
- Un partido que se define por penales trae el **marcador con los penales sumados** (7–8) y el del tiempo reglamentario en `resultado_final` (3 – 3). El bundle los separa en `final_matches` (`home_score`/`away_score` y `pens_home`/`pens_away`). Sin `resultado_final` el marcador se toma tal cual.
- Los partidos «Relegation/Promotion Playoffs» (promoción) no son parte de esto y no entran.

## Cómo lo usa el simulador

Pantalla: `/simulador?season=AAAA&torneo=Llaves` («Llaves finales» en el selector de torneo). API: `GET /v1/seasons/{temporada}/final-stage?h=llave.partido:goles-goles`.

- **Quién clasifica y cómo se cruzan** sale de las tablas (ganadores y acumulada) y de las reglas del año (`gronestats/analysis/final_stage.py`). Se comprobó contra 2022, 2023, 2024 y 2025: los diez partidos «Grand Final» caen en la llave que le toca a cada uno y los campeones coinciden.
- **Lo jugado es un hecho; lo que falta se simula** con el Elo con altitud de los torneos (`gronestats/analysis/final_simulation.py`): misma incertidumbre de rating, mismo reparto de la diferencia de gol, 3.000 simulaciones. Los penales son una moneda al aire.
- **Hipótesis:** se puede elegir 1, X o 2 en cualquier partido cuyos dos equipos ya se conocen, incluso uno ya jugado (para ver qué habría pasado). La final se abre cuando la semifinal queda decidida.
- Cada llave solo existe cuando los dos torneos terminaron; antes la pantalla dice que todavía no hay llaves.
- Para 2026, cuando se corra `update-matchday` y entren los partidos de las llaves, la pantalla los toma sola.

## Lo que no está confirmado

- Las bases oficiales de la Liga 1 de cada año no se abrieron: las reglas salen de prensa (RPP, ESPN, América Deportes) y de la enciclopedia. El tope de 7 u 8, el de 2025 y la regla de localía de las llaves que aún no tienen fecha están marcados arriba como supuestos.
- Las fechas de las llaves de 2026 que no están en los datos (segundo partido de la semifinal el 4 de diciembre, final el 8 y el 13) salen solo de la enciclopedia y no se usan en ningún cálculo.
- Años anteriores a 2022 no están en los datos y por eso no se cubren.

## Fuentes consultadas

- Wikipedia (EN), temporadas 2022, 2023, 2025 y 2026 de la Liga 1 de Perú: formato, tablas y resultados de las llaves.
- RPP, «¿Cómo se define el campeón de la Liga1 2023?» y «Liga1 2024: ¿cómo se jugará el torneo?».
- ESPN Deportes, «Así es el formato de la Liga 1 2025» y las notas sobre la definición de 2025.
- América Deportes, «Formato definido: así se jugará el torneo peruano 2026».
