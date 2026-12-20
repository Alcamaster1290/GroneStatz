# Resultados administrativos sin motivo documentado (`partidos_motivos.csv`)

Escrito el 2026-12-19. `partidos_motivos.csv` lleva el motivo y la fuente de 78 resultados administrativos (72 walkovers de Liga 2 y 3, 5 partidos anulados de Binacional y el Ayacucho-Comerciantes Unidos adjudicado, en Liga 1).
Estos 13 partidos son resultados administrativos que **todavía no tienen motivo ni fuente en el repo**: su `result_note` queda vacío y cada constructor los cuenta en su informe de «sin motivo documentado» (el release no se detiene).
Una línea por partido, con lo que haría falta para cerrarlo; al agregar la fila al CSV, el partido sale de esta lista (la prueba `tests/test_partidos_motivos_reales.py` exige que la lista y el CSV coincidan).

## Liga 2 y 3 (7)

- `2025-04-26-diablos-rojos-de-juliaca-cienciano-b` (liga-3 2025, Grupo 4, 0-3): lo pierde Diablos Rojos de Juliaca. Falta la fuente que diga por qué; podría ser el walkover de la fecha 1 que cuenta Wikipedia (nota DIA: «fechas 1 y 18»), sin confirmar. Hace falta la nota de prensa de esa fecha.
- `2025-04-27-union-huaral-centro-social-pariacoto` (liga-3 2025, Grupo 2, 3-0): lo pierde Centro Social Pariacoto. En el repo no hay nada sobre este walkover (solo su ingreso desde la Copa Perú). Hace falta la nota de la fecha y el motivo (no presentación, falta de jugadores o sanción).
- `2025-06-11-fbc-melgar-b-diablos-rojos-de-juliaca` (liga-3 2025, Grupo 4, 0-3): en los datos lo pierde FBC Melgar B como local. Pero Futbolperuano del 11-06-2025, que `competiciones_huecos.csv` cita para los walkovers de Diablos Rojos, podría referirse a un walkover de Diablos Rojos ese día, lo que invertiría el marcador. Hace falta esa nota para saber quién no se presentó y si el 0-3 está al revés.
- `2026-08-16-centro-social-pariacoto-pacifico-fc` (liga-3 2026, Grupo 2, 0-3, sin hoja): lo pierde Centro Social Pariacoto como local. Sin motivo en el repo. Hace falta la nota de la fecha y, si hubo resolución de la LINFA, su número.
- `2026-10-10-deportivo-ucrania-municipal-de-pangoa` (liga-3 2026, Grupo 3, 3-0): lo pierde Municipal de Pangoa. Sin motivo en el repo. Hace falta la nota de la fecha o la resolución de la LINFA.
- `2026-10-10-juventus-huamachuco-carlos-stein` (liga-3 2026, Grupo 1, 0-3): lo pierde Juventus de Huamachuco. `movimientos-de-clubes-fuentes.md` (fila 54) solo dice que perdió por walkover ante Carlos Stein y Juventud Cautivo después de descender por posición, y que no consta resolución de la LINFA. Hace falta la causa del walkover.
- `2026-10-17-juventus-huamachuco-juventud-cautivo` (liga-3 2026, Grupo 1, 0-3): lo pierde Juventus de Huamachuco; es el otro walkover de la fila 54. Mismo pendiente: la causa del walkover y, si existe, la resolución de la LINFA.

## Liga 1 (6): fecha 3 del Apertura 2023 (del 3 al 7 de febrero de 2023)

Resultados administrativos 3-0 sin partido jugado (SofaScore los marca `canceled` o `postponed`, sin repetición; ver `plan-datos-faltantes.md`, sección 10). El repo no guarda por qué la federación los resolvió así.

- `11018862` (postponed): Sporting Cristal 3-0 Alianza Lima. Falta la nota de prensa o la resolución de la FPF que diga por qué no se jugó y a quién se lo adjudicó.
- `11018863` (canceled): Deportivo Garcilaso 3-0 Deportivo Binacional. Falta la nota de prensa o la resolución de la FPF que diga por qué no se jugó y a quién se lo adjudicó.
- `11018866` (postponed): UTC 3-0 Cienciano. Falta la nota de prensa o la resolución de la FPF que diga por qué no se jugó y a quién se lo adjudicó.
- `11018869` (canceled): Atlético Grau 3-0 Melgar. Falta la nota de prensa o la resolución de la FPF que diga por qué no se jugó y a quién se lo adjudicó.
- `11018870` (canceled): Cusco FC 0-3 Sport Huancayo. Falta la nota de prensa o la resolución de la FPF que diga por qué no se jugó y a quién se lo adjudicó.
- `11034403` (postponed): Deportivo Municipal 0-3 Carlos A. Mannucci. Falta la nota de prensa o la resolución de la FPF que diga por qué no se jugó y a quién se lo adjudicó.

## Fuera de esta lista (no se tocaron)

Carlos Stein 0-3 Juventud Cautivo (2026-05-31) y Llacuabamba–Alianza Universidad (2024, sin fecha) no están marcados como walkover en los datos; Grau–Municipal y Mannucci–Municipal del Clausura 2023 no tienen marcador. Se revisan aparte.
