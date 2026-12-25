# Torneos continentales en SofaScore: lo que confirmó la sonda

Plan: `docs/superpowers/plans/2026-12-22-torneos-continentales-peru.md` (tarea T0). Las respuestas crudas están en `gronestats/data/continental/raw/sonda/` (git la ignora).

## Primera tanda (2026-12-22, 2 GET, la lanzó Alvaro)

`/unique-tournament/{id}/seasons` de las dos copas. Sin bloqueos.

| Año | Copa Libertadores (384) | Copa Sudamericana (480) |
|---|---|---|
| 2022 | 40174 | 40175 |
| 2023 | 47974 | 47968 |
| 2024 | 57296 | 57297 |
| 2025 | 70083 | 70070 |
| 2026 | 87760 | 87770 |
| 2027 | 111078 | 111081 |

Cada lista trae 19 y 20 temporadas (desde 2005 o antes); solo importan las de 2022 en adelante.

| Hipótesis | Resultado |
|---|---|
| H1 Libertadores = `unique-tournament` 384 | **Confirmada** |
| H2 Sudamericana = `unique-tournament` 480 | **Confirmada** (no estaba en `ScraperFC.comps`) |
| H3 hay 2022-2026 y 2027 aún no existe | **Confirmada para 2022-2026; refutada la segunda parte: la temporada 2027 ya existe** (111078 y 111081). Las fases previas de 2027 se pueden listar ya, incluidos los partidos por jugar |
| H4-H10 (rondas, país del equipo, `customId`, penales, detalle, paginación) | **Pendientes** de la segunda tanda |

Dato nuevo que cambia el diseño: el nombre de la temporada pasa de «Copa Libertadores AAAA» (2022-2024) a «CONMEBOL Libertadores AAAA» (2025 en adelante), y lo mismo en la Sudamericana. **El mapa de fases y cualquier unión deben ir por el id del torneo (384 / 480) y el id de temporada, nunca por el nombre.**

## Segunda tanda (pendiente)

Con `PASO=2` el mismo script pide, por copa, `/season/{id}/rounds` y `/season/{id}/events/last/0` de 2026 (4 GET más). Con eso se cierran H4-H8 y H10. H9 (detalle de la Sudamericana) se confirma con el primer partido de la tanda de descarga (`--limit 1`).

Comando (desde el prompt de Claude Code, para que la ventana de Chrome del scraper quede en tu sesión; no cerrarla):

```
! PASO=2 py -3.11 "C:\Users\Alvaro\AppData\Local\Temp\claude\C--Users-Alvaro\12e9d728-0ea5-4f61-82a3-3a4507dac863\scratchpad\sonda_continental.py"
```

Si esa ruta ya no existe, el código está en el plan, sección 2.2.
