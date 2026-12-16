# Movimientos de clubes Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Que la web muestre qué clubes ascendieron, descendieron, fueron repuestos, retirados, expulsados o descalificados entre Liga 1, 2 y 3, y que las listas de partidos expliquen los cruces afectados.

**Architecture:** Un módulo puro `gronestats/analysis/club_movements.py` (estado de partido, plantilla por temporada, validador). Un CSV a mano con fuente (`movimientos_clubes.csv`) que el constructor del bundle web valida contra las plantillas y publica como dos tablas nuevas (`club_seasons`, `club_movements`). La API sirve esas tablas y añade `calendar_status` a las listas de partidos; la web une cada W.O. o partido anulado con su movimiento por `partidos_afectados`.

**Tech Stack:** Python 3.11 (pandas, DuckDB 0.10.2, FastAPI, pytest), Next.js 14 + TypeScript + Tailwind (Jest).

Spec: `docs/superpowers/specs/2026-12-16-movimientos-de-clubes-design.md`. **Ajuste al spec ya aplicado:** para Liga 2 y 3 no se crean filas «no jugado»; `add_walkovers` (`competitions_build.py:535`) ya genera como W.O. 3-0 los partidos de clubes retirados o descalificados. Los estados son `played`, `awarded`, `annulled`, `postponed`.

**Reglas de esta sesión (obligatorias):** Windows, `py -3.11` (nunca `-I`); no uses `git stash`; haz `git add` solo de rutas concretas (la carpeta `gronestats/data` tiene cientos de archivos generados); no empujes; los mensajes de commit terminan con `Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>`; ningún texto público nombra la fuente de los datos; evita heredocs `python -` (se cuelgan).

---

## Estructura de archivos

| Archivo | Responsabilidad |
|---|---|
| `gronestats/analysis/club_movements.py` (nuevo) | Constantes, `normalize_calendar_status`, `build_club_seasons`, `load_movements`, `public_movements`, `validate_movements`, `movement_group`. Sin I/O salvo `load_movements`. |
| `tests/test_club_movements.py` (nuevo) | Pruebas del módulo anterior. |
| `docs/recursos-dashboard/datos-de-apoyo/movimientos_clubes.csv` (nuevo) | Los movimientos, con fuente y confianza. |
| `gronestats/web_bundle/schema.py` | Tablas `club_seasons` y `club_movements`; `SCHEMA_VERSION` 1.20.0. |
| `gronestats/web_bundle/build.py` | `build_club_tables` y su llamada en `build_web_bundle`; `--competitions-dir`. |
| `tests/test_build_club_tables.py` (nuevo) | Pruebas de `build_club_tables`. |
| `gronestats/api/queries.py`, `gronestats/api/app.py` | `movements`, `club_trajectory`, endpoints y `calendar_status` en el catálogo de Liga 1. |
| `gronestats/api/competitions.py` | `calendar_status` en las listas de partidos de Liga 2 y 3. |
| `tests/test_api_movements.py` (nuevo) | Pruebas de los endpoints. |
| `web/lib/movements.ts` + `web/lib/movements.test.ts` (nuevos) | Tipos y funciones puras de la web. |
| `web/components/MovementBadge.tsx`, `MovementsBlock.tsx`, `CalendarStatus.tsx` (nuevos) | Presentación. |
| páginas y tablas existentes | Cableado (Task 8). |

---

### Task 1: Estado de calendario de un partido

**Files:**
- Create: `gronestats/analysis/club_movements.py`
- Create: `tests/test_club_movements.py`

- [ ] **Step 1: Escribe la prueba que falla**

```python
"""Movimientos de clubes: `gronestats/analysis/club_movements.py`."""

from __future__ import annotations

import pandas as pd
import pytest

from gronestats.analysis.club_movements import normalize_calendar_status


@pytest.mark.parametrize(
    "status, home, away, walkover, expected",
    [
        ("annulled", 1, 0, False, "annulled"),
        ("Annulled", None, None, False, "annulled"),
        ("awarded", 3, 0, False, "awarded"),
        (None, 3, 0, True, "awarded"),
        ("postponed", 3, 0, False, "awarded"),
        ("canceled", 3, 0, False, "awarded"),
        ("postponed", None, None, False, "postponed"),
        ("finished", 2, 1, False, "played"),
        (None, 2, 1, False, "played"),
        (float("nan"), 0, 0, False, "played"),
        ("finished", None, None, False, "postponed"),
    ],
)
def test_calendar_status_is_the_same_word_for_every_league_and_season(status, home, away, walkover, expected) -> None:
    assert normalize_calendar_status(status, home, away, walkover) == expected
```

- [ ] **Step 2: Verifica que falla**

Run: `py -3.11 -m pytest tests/test_club_movements.py -q -p no:cacheprovider`
Expected: error de recolección `ModuleNotFoundError: No module named 'gronestats.analysis.club_movements'`.

- [ ] **Step 3: Crea el módulo con las constantes y la función**

```python
"""Ascensos, descensos, retiros, expulsiones y reposiciones de clubes entre Liga 1, 2 y 3: plantilla por temporada, validación de los movimientos y estado de cada partido en el calendario."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd

LIGAS = ("liga-1", "liga-2", "liga-3")
DESTINOS = (*LIGAS, "fuera")
LEVEL_TYPES = ("ascenso", "descenso", "descenso_administrativo")  # cambian de liga al terminar la temporada
ENTRY_TYPES = ("reposicion", "ingreso")  # entran a una liga que no ganaron en la cancha, o desde fuera de las tres
MID_TOURNAMENT = ("retiro", "expulsion", "descalificacion", "licencia_revocada")  # salen con el torneo en marcha
EXIT_TYPES = LEVEL_TYPES + MID_TOURNAMENT
MOVEMENT_TYPES = LEVEL_TYPES + ENTRY_TYPES + MID_TOURNAMENT
MOMENTS = ("antes_del_torneo", "a_mitad_de_torneo", "fin_de_temporada")
CONFIDENCE = ("alta", "media", "baja")
PUBLIC_CONFIDENCE = ("alta", "media")  # la web no muestra `baja`
CALENDAR_STATUSES = ("played", "awarded", "annulled", "postponed")
CSV_COLUMNS = ("club_id", "liga", "temporada", "tipo", "momento", "fecha", "desde_liga", "hacia_liga", "motivo", "partidos_afectados", "fuentes", "confianza")
MOVEMENT_TABLE_COLUMNS = ("club_id", "liga", "season", "tipo", "momento", "fecha", "desde_liga", "hacia_liga", "motivo", "partidos_afectados", "confianza")
SEASON_COLUMNS = ("liga", "season", "club_id", "club_key", "team_id", "name", "n_matches", "first_date", "last_date")
GAP_COLUMNS = ("season", "kind", "scope", "reason", "source")


def normalize_calendar_status(status: object, home_score: object, away_score: object, walkover: bool = False) -> str:
    """Una sola palabra por partido para todas las ligas: jugado, adjudicado (W.O. o resultado administrativo), anulado o aplazado."""
    text = "" if status is None or (not isinstance(status, str) and pd.isna(status)) else str(status).strip().lower()
    has_score = not (pd.isna(home_score) or pd.isna(away_score))
    if text == "annulled":
        return "annulled"
    if walkover or text == "awarded" or (text in ("postponed", "canceled") and has_score):
        return "awarded"
    if not has_score:
        return "postponed"
    return "played"
```

- [ ] **Step 4: Verifica que pasa**

Run: `py -3.11 -m pytest tests/test_club_movements.py -q -p no:cacheprovider`
Expected: `11 passed`.

- [ ] **Step 5: Commit**

```bash
git add gronestats/analysis/club_movements.py tests/test_club_movements.py
git commit -m "feat(movimientos): estado único de partido para el calendario" -m "Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>"
```

---

### Task 2: Plantilla de cada liga por temporada (`club_seasons`)

**Files:**
- Modify: `gronestats/analysis/club_movements.py` (añadir al final)
- Modify: `tests/test_club_movements.py` (añadir al final)

- [ ] **Step 1: Añade las pruebas que fallan**

```python
from gronestats.analysis.club_movements import build_club_seasons


def test_liga_1_clubs_get_one_row_per_season_with_their_dates() -> None:
    matches = pd.DataFrame({"season": [2025, 2025, 2026], "home_id": [1, 2, 1], "away_id": [2, 3, 3], "date": pd.to_datetime(["2025-02-01", "2025-02-08", "2026-02-01"])})
    teams = pd.DataFrame({"team_id": [1, 2, 3], "name": ["Alfa", "Beta", "Gama"]})

    frame = build_club_seasons(matches, teams)

    row = frame[(frame["season"] == 2025) & (frame["club_id"] == "2")].iloc[0]
    assert (row["liga"], row["name"], row["n_matches"], row["first_date"], row["last_date"]) == ("liga-1", "Beta", 2, "2025-02-01", "2025-02-08")
    assert set(frame[frame["season"] == 2026]["club_id"]) == {"1", "3"}


def test_a_competition_club_uses_its_team_id_when_it_has_one_and_its_key_when_not() -> None:
    group_teams = pd.DataFrame({"liga": ["liga-2"] * 3, "season": [2026] * 3, "phase": ["fase-regional"] * 3, "group_key": ["g1"] * 3, "club_key": ["cusco", "pirata", "nuevo"]})
    teams = pd.DataFrame({"club_key": ["cusco", "pirata", "nuevo"], "name": ["Cusco FC", "Pirata FC", "Club Nuevo"], "team_id": [2301, 5000, pd.NA]})
    matches = pd.DataFrame({"liga": ["liga-2"], "season": [2026], "home_key": ["cusco"], "away_key": ["pirata"], "date": ["2026-03-01"]})
    empty = pd.DataFrame(columns=["season", "home_id", "away_id", "date"])

    frame = build_club_seasons(empty, pd.DataFrame(columns=["team_id", "name"]), matches, teams, group_teams)

    by_key = frame.set_index("club_key")
    assert by_key.loc["cusco", "club_id"] == "2301" and by_key.loc["cusco", "n_matches"] == 1
    assert by_key.loc["nuevo", "club_id"] == "nuevo" and by_key.loc["nuevo", "n_matches"] == 0 and by_key.loc["nuevo", "first_date"] is None


def test_the_same_club_keeps_its_id_when_it_changes_league() -> None:
    liga1 = pd.DataFrame({"season": [2025], "home_id": [2301], "away_id": [7], "date": pd.to_datetime(["2025-03-01"])})
    teams = pd.DataFrame({"team_id": [2301, 7], "name": ["Cusco FC", "Otro"]})
    group_teams = pd.DataFrame({"liga": ["liga-2"], "season": [2022], "phase": ["apertura"], "group_key": ["g"], "club_key": ["cusco"]})
    comp_teams = pd.DataFrame({"club_key": ["cusco"], "name": ["Cusco FC"], "team_id": [2301]})

    frame = build_club_seasons(liga1, teams, None, comp_teams, group_teams)

    assert sorted(frame[frame["club_id"] == "2301"]["liga"]) == ["liga-1", "liga-2"]
```

- [ ] **Step 2: Verifica que fallan**

Run: `py -3.11 -m pytest tests/test_club_movements.py -q -p no:cacheprovider -k "club_seasons or competition_club or same_club"`
Expected: FAIL con `ImportError: cannot import name 'build_club_seasons'`.

- [ ] **Step 3: Implementa**

```python
def _iso(value: object) -> str | None:
    return None if pd.isna(value) else pd.Timestamp(value).strftime("%Y-%m-%d")


def _liga1_rows(matches: pd.DataFrame, teams: pd.DataFrame) -> pd.DataFrame:
    if matches.empty:
        return pd.DataFrame(columns=SEASON_COLUMNS)
    sides = pd.concat(
        [
            matches[["season", "home_id", "date"]].rename(columns={"home_id": "team_id"}),
            matches[["season", "away_id", "date"]].rename(columns={"away_id": "team_id"}),
        ],
        ignore_index=True,
    )
    sides["date"] = pd.to_datetime(sides["date"], errors="coerce")
    grouped = sides.groupby(["season", "team_id"]).agg(n_matches=("date", "size"), first_date=("date", "min"), last_date=("date", "max")).reset_index()
    names = dict(zip(teams["team_id"], teams["name"]))
    grouped["liga"] = "liga-1"
    grouped["club_key"] = None
    grouped["club_id"] = grouped["team_id"].astype(int).astype(str)
    grouped["name"] = grouped["team_id"].map(names)
    grouped["first_date"] = grouped["first_date"].map(_iso)
    grouped["last_date"] = grouped["last_date"].map(_iso)
    return grouped[list(SEASON_COLUMNS)]


def _competition_rows(matches: pd.DataFrame | None, teams: pd.DataFrame, group_teams: pd.DataFrame | None) -> pd.DataFrame:
    if group_teams is None or group_teams.empty:
        return pd.DataFrame(columns=SEASON_COLUMNS)
    members = group_teams[["liga", "season", "club_key"]].drop_duplicates()
    if matches is not None and not matches.empty:
        sides = pd.concat(
            [
                matches[["liga", "season", "home_key", "date"]].rename(columns={"home_key": "club_key"}),
                matches[["liga", "season", "away_key", "date"]].rename(columns={"away_key": "club_key"}),
            ],
            ignore_index=True,
        )
        sides["date"] = pd.to_datetime(sides["date"], errors="coerce")
        stats = sides.groupby(["liga", "season", "club_key"]).agg(n_matches=("date", "size"), first_date=("date", "min"), last_date=("date", "max")).reset_index()
        members = members.merge(stats, how="left", on=["liga", "season", "club_key"])
    else:
        members = members.assign(n_matches=0, first_date=pd.NaT, last_date=pd.NaT)
    members = members.merge(teams[["club_key", "name", "team_id"]], how="left", on="club_key")
    members["n_matches"] = members["n_matches"].fillna(0).astype(int)
    members["team_id"] = members["team_id"].astype("Int64")
    members["club_id"] = [str(int(team)) if pd.notna(team) else key for team, key in zip(members["team_id"], members["club_key"])]
    members["first_date"] = members["first_date"].map(_iso)
    members["last_date"] = members["last_date"].map(_iso)
    return members[list(SEASON_COLUMNS)]


def build_club_seasons(
    liga1_matches: pd.DataFrame, liga1_teams: pd.DataFrame, comp_matches: pd.DataFrame | None = None, comp_teams: pd.DataFrame | None = None, comp_group_teams: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Una fila por club, liga y temporada. El club se identifica por su ``team_id`` (el mismo en las tres ligas) y, si no lo tiene, por su ``club_key``."""
    frames = [_liga1_rows(liga1_matches, liga1_teams)]
    if comp_teams is not None:
        frames.append(_competition_rows(comp_matches, comp_teams, comp_group_teams))
    frames = [frame for frame in frames if len(frame)]
    if not frames:
        return pd.DataFrame(columns=SEASON_COLUMNS)
    result = pd.concat(frames, ignore_index=True)
    result["season"] = result["season"].astype(int)
    result["team_id"] = result["team_id"].astype("Int64")
    return result.sort_values(["liga", "season", "club_id"]).reset_index(drop=True)
```

- [ ] **Step 4: Verifica que pasan**

Run: `py -3.11 -m pytest tests/test_club_movements.py -q -p no:cacheprovider`
Expected: `14 passed`.

- [ ] **Step 5: Commit**

```bash
git add gronestats/analysis/club_movements.py tests/test_club_movements.py
git commit -m "feat(movimientos): plantilla de cada liga por temporada (club_seasons)" -m "Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>"
```

---

### Task 3: Carga de movimientos, validador y grupos de la web

**Files:**
- Modify: `gronestats/analysis/club_movements.py` (añadir al final)
- Modify: `tests/test_club_movements.py` (añadir al final)

- [ ] **Step 1: Añade las pruebas que fallan**

```python
from gronestats.analysis.club_movements import CSV_COLUMNS, load_movements, movement_group, public_movements, validate_movements


def _season_row(liga: str, season: int, club: str, first: str = "2025-02-01", last: str = "2025-11-30") -> dict:
    return {"liga": liga, "season": season, "club_id": club, "club_key": None, "team_id": int(club), "name": f"C{club}", "n_matches": 30, "first_date": first, "last_date": last}


def _seasons() -> pd.DataFrame:
    rows = [_season_row("liga-1", 2025, club) for club in "123"] + [_season_row("liga-1", 2026, club, "2026-02-01", "2026-11-30") for club in "124"]
    rows += [_season_row("liga-2", 2025, club) for club in "45"] + [_season_row("liga-2", 2026, club, "2026-02-01", "2026-11-30") for club in "35"]
    return pd.DataFrame(rows)


def _movement(**changes) -> dict:
    base = {"club_id": "3", "liga": "liga-1", "temporada": 2025, "tipo": "descenso", "momento": "fin_de_temporada", "fecha": "", "desde_liga": "liga-1", "hacia_liga": "liga-2",
            "motivo": "Terminó entre los últimos de la tabla acumulada", "partidos_afectados": "", "fuentes": "https://es.wikipedia.org/wiki/Liga_1_2025_(Perú) (2026-12-16)", "confianza": "alta"}
    return base | changes


def _movements(*rows: dict) -> pd.DataFrame:
    return pd.DataFrame(list(rows), columns=list(CSV_COLUMNS))


def _both_moves() -> pd.DataFrame:
    return _movements(_movement(), _movement(club_id="4", liga="liga-2", tipo="ascenso", desde_liga="liga-2", hacia_liga="liga-1", motivo="Campeón de la Liga 2"))


def test_a_complete_set_of_movements_has_no_errors_and_no_gaps() -> None:
    findings = validate_movements(_seasons(), _both_moves())

    assert findings.errors == [] and findings.gaps == []


def test_every_entry_or_exit_without_a_movement_is_reported_not_hidden() -> None:
    findings = validate_movements(_seasons(), _movements(_movement(club_id="4", liga="liga-2", tipo="ascenso", desde_liga="liga-2", hacia_liga="liga-1")))

    assert findings.errors == []
    assert sorted(gap["scope"] for gap in findings.gaps) == ["liga-1:3", "liga-2:3"]
    assert {gap["kind"] for gap in findings.gaps} == {"movimiento_sin_explicar"}


def test_a_promotion_must_show_up_in_the_destination_league_next_season() -> None:
    seasons = _seasons()
    seasons = seasons[~((seasons["liga"] == "liga-1") & (seasons["season"] == 2026) & (seasons["club_id"] == "4"))]

    findings = validate_movements(seasons, _both_moves())

    assert any("no aparece en liga-1 2026" in error for error in findings.errors)


def test_a_withdrawal_needs_the_affected_matches_and_a_date_inside_the_season() -> None:
    bare = _movements(_movement(club_id="2", tipo="retiro", momento="a_mitad_de_torneo", desde_liga="liga-1", hacia_liga="fuera", partidos_afectados=""))
    early = _movements(_movement(club_id="2", tipo="retiro", momento="a_mitad_de_torneo", hacia_liga="fuera", partidos_afectados="10", fecha="2024-01-01"))

    assert any("debe citar los partidos afectados" in error for error in validate_movements(_seasons(), bare, {"10"}).errors)
    assert any("fuera de la temporada" in error for error in validate_movements(_seasons(), early, {"10"}).errors)


def test_a_withdrawal_cannot_happen_at_the_end_of_the_season() -> None:
    wrong = _movements(_movement(club_id="2", tipo="expulsion", momento="fin_de_temporada", hacia_liga="fuera", partidos_afectados="10"))

    assert any("no ocurre al fin de la temporada" in error for error in validate_movements(_seasons(), wrong, {"10"}).errors)


def test_unknown_values_missing_sources_unknown_clubs_and_repeats_are_errors() -> None:
    rows = _movements(_movement(tipo="inventado"), _movement(club_id="999"), _movement(club_id="1", fuentes="  "), _movement(club_id="1", fuentes="x"), _movement(club_id="1", fuentes="x"))
    errors = validate_movements(_seasons(), rows).errors

    assert any("tipo «inventado»" in error for error in errors)
    assert any("999" in error and "no existe en club_seasons" in error for error in errors)
    assert any("falta fuentes" in error for error in errors)
    assert any("fila repetida" in error for error in errors)


def test_cited_matches_must_exist() -> None:
    rows = _movements(_movement(club_id="2", tipo="retiro", momento="a_mitad_de_torneo", hacia_liga="fuera", partidos_afectados="10; 99"))

    errors = validate_movements(_seasons(), rows, {"10"}).errors

    assert errors == [e for e in errors if "99" in e] and len(errors) == 1


def test_low_confidence_rows_leave_the_public_table_and_become_a_gap() -> None:
    rows = _movements(_movement(), _movement(club_id="4", liga="liga-2", tipo="ascenso", desde_liga="liga-2", hacia_liga="liga-1", confianza="baja"))

    assert list(public_movements(rows)["club_id"]) == ["3"] and "season" in public_movements(rows).columns and "fuentes" not in public_movements(rows).columns
    assert "movimiento_baja_confianza" in {gap["kind"] for gap in validate_movements(_seasons(), rows).gaps}


def test_the_csv_loads_as_text_with_an_integer_season(tmp_path) -> None:
    path = tmp_path / "movimientos_clubes.csv"
    pd.DataFrame([_movement()]).to_csv(path, index=False, encoding="utf-8-sig")

    frame = load_movements(path)

    assert list(frame.columns) == list(CSV_COLUMNS) and frame.loc[0, "temporada"] == 2025 and frame.loc[0, "fecha"] == ""
    with pytest.raises(ValueError, match="faltan columnas"):
        pd.DataFrame({"club_id": ["1"]}).to_csv(path, index=False)
        load_movements(path)


@pytest.mark.parametrize(
    "tipo, row_liga, row_season, hacia, expected",
    [
        ("ascenso", "liga-2", 2025, "liga-1", None),  # visto desde liga-1 2025: aún no llegó
        ("descenso", "liga-1", 2024, "liga-2", None),  # de otro año y hacia otra liga
    ],
)
def test_movement_group_ignores_rows_that_do_not_touch_the_page(tipo, row_liga, row_season, hacia, expected) -> None:
    assert movement_group(tipo, row_liga, row_season, hacia, "liga-1", 2025) is expected


@pytest.mark.parametrize(
    "tipo, row_liga, row_season, hacia, liga, season, expected",
    [
        ("ascenso", "liga-2", 2025, "liga-1", "liga-2", 2025, "ascendieron"),
        ("ascenso", "liga-2", 2025, "liga-1", "liga-1", 2026, "llegaron_por_ascenso"),
        ("descenso", "liga-1", 2025, "liga-2", "liga-1", 2025, "descendieron"),
        ("descenso_administrativo", "liga-1", 2025, "liga-2", "liga-2", 2026, "llegaron_por_descenso"),
        ("retiro", "liga-3", 2026, "fuera", "liga-3", 2026, "salieron_en_torneo"),
        ("reposicion", "liga-1", 2025, "liga-1", "liga-1", 2025, "repuestos"),
    ],
)
def test_movement_group_is_relative_to_the_league_and_season_of_the_page(tipo, row_liga, row_season, hacia, liga, season, expected) -> None:
    assert movement_group(tipo, row_liga, row_season, hacia, liga, season) == expected
```

- [ ] **Step 2: Verifica que fallan**

Run: `py -3.11 -m pytest tests/test_club_movements.py -q -p no:cacheprovider`
Expected: error de recolección `ImportError: cannot import name 'load_movements'`.

- [ ] **Step 3: Implementa**

```python
MOVEMENT_GROUPS = ("ascendieron", "descendieron", "llegaron_por_ascenso", "llegaron_por_descenso", "salieron_en_torneo", "repuestos")


@dataclass(frozen=True)
class Findings:
    errors: list[str]  # bloquean la publicación del release
    gaps: list[dict[str, object]]  # filas de ``known_gaps``: avisan, no bloquean


def load_movements(path: Path) -> pd.DataFrame:
    """El CSV a mano, todo como texto salvo la temporada."""
    frame = pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    missing = [column for column in CSV_COLUMNS if column not in frame.columns]
    if missing:
        raise ValueError(f"{Path(path).name}: faltan columnas {missing}")
    frame = frame[list(CSV_COLUMNS)].copy()
    frame["temporada"] = pd.to_numeric(frame["temporada"], errors="raise").astype(int)
    return frame


def empty_movements_table() -> pd.DataFrame:
    return pd.DataFrame(columns=MOVEMENT_TABLE_COLUMNS)


def public_movements(movements: pd.DataFrame) -> pd.DataFrame:
    """Lo que publica el bundle: solo confianza alta o media, con ``season`` y sin las fuentes (viven en el CSV)."""
    shown = movements[movements["confianza"].isin(PUBLIC_CONFIDENCE)].rename(columns={"temporada": "season"})
    return shown[list(MOVEMENT_TABLE_COLUMNS)].reset_index(drop=True)


def movement_group(tipo: str, row_liga: str, row_season: int, hacia_liga: str, liga: str, season: int) -> str | None:
    """En qué grupo de la página de ``liga`` y ``season`` cae un movimiento (``None`` si no la toca)."""
    if row_liga == liga and row_season == season:
        if tipo == "ascenso":
            return "ascendieron"
        if tipo in ("descenso", "descenso_administrativo"):
            return "descendieron"
        if tipo in MID_TOURNAMENT:
            return "salieron_en_torneo"
    if hacia_liga == liga:
        if tipo in ENTRY_TYPES and row_season == season:
            return "repuestos"
        if tipo == "ascenso" and row_season == season - 1:
            return "llegaron_por_ascenso"
        if tipo in ("descenso", "descenso_administrativo") and row_season == season - 1:
            return "llegaron_por_descenso"
    return None


def _where(row: pd.Series) -> str:
    return f"{row['club_id']} · {row['liga']} {row['temporada']} · {row['tipo']}"


def _presence(seasons: pd.DataFrame) -> dict[tuple[str, int], set[str]]:
    return {(liga, int(season)): set(group["club_id"]) for (liga, season), group in seasons.groupby(["liga", "season"])}


def _row_errors(movements: pd.DataFrame, club_ids: set[str]) -> list[str]:
    errors: list[str] = []
    allowed = {"tipo": MOVEMENT_TYPES, "liga": LIGAS, "momento": MOMENTS, "desde_liga": DESTINOS, "hacia_liga": DESTINOS, "confianza": CONFIDENCE}
    for _, row in movements.iterrows():
        for column, values in allowed.items():
            if row[column] not in values:
                errors.append(f"{_where(row)}: {column} «{row[column]}» no es válido ({', '.join(values)})")
        for column in ("motivo", "fuentes"):
            if not str(row[column]).strip():
                errors.append(f"{_where(row)}: falta {column}")
        if row["club_id"] not in club_ids:
            errors.append(f"{_where(row)}: el club no existe en club_seasons")
    for _, row in movements[movements.duplicated(["club_id", "liga", "temporada", "tipo"], keep="first")].iterrows():
        errors.append(f"{_where(row)}: fila repetida")
    return errors


def _destination_errors(movements: pd.DataFrame, present: dict[tuple[str, int], set[str]]) -> list[str]:
    errors: list[str] = []
    for _, row in movements[movements["tipo"].isin(LEVEL_TYPES) & movements["hacia_liga"].isin(LIGAS)].iterrows():
        target = present.get((row["hacia_liga"], int(row["temporada"]) + 1))
        if target is not None and row["club_id"] not in target:
            errors.append(f"{_where(row)}: no aparece en {row['hacia_liga']} {int(row['temporada']) + 1}")
    return errors


def _mid_tournament_errors(movements: pd.DataFrame, seasons: pd.DataFrame) -> list[str]:
    bounds: dict[tuple[str, int], tuple[str | None, str | None]] = {}
    for (liga, season), group in seasons.groupby(["liga", "season"]):
        firsts = [value for value in group["first_date"] if isinstance(value, str)]
        lasts = [value for value in group["last_date"] if isinstance(value, str)]
        bounds[(liga, int(season))] = (min(firsts) if firsts else None, max(lasts) if lasts else None)
    errors: list[str] = []
    for _, row in movements[movements["tipo"].isin(MID_TOURNAMENT)].iterrows():
        if row["momento"] == "fin_de_temporada":
            errors.append(f"{_where(row)}: un {row['tipo']} no ocurre al fin de la temporada")
        if row["momento"] == "a_mitad_de_torneo" and not str(row["partidos_afectados"]).strip():
            errors.append(f"{_where(row)}: a mitad de torneo debe citar los partidos afectados")
        first, last = bounds.get((row["liga"], int(row["temporada"])), (None, None))
        if row["fecha"] and ((first and row["fecha"] < first) or (last and row["fecha"] > last)):
            errors.append(f"{_where(row)}: la fecha {row['fecha']} cae fuera de la temporada ({first} a {last})")
    return errors


def _reference_errors(movements: pd.DataFrame, known_refs: set[str]) -> list[str]:
    errors: list[str] = []
    for _, row in movements.iterrows():
        for ref in (part.strip() for part in str(row["partidos_afectados"]).split(";") if part.strip()):
            if ref not in known_refs:
                errors.append(f"{_where(row)}: el partido «{ref}» no existe")
    return errors


def _gap(season: int, kind: str, scope: str, reason: str) -> dict[str, object]:
    return {"season": season, "kind": kind, "scope": scope, "reason": reason, "source": ""}


def _unexplained(present: dict[tuple[str, int], set[str]], movements: pd.DataFrame) -> list[dict[str, object]]:
    def exit_explained(club: str, liga: str, season: int) -> bool:
        mask = (movements["club_id"] == club) & (movements["desde_liga"] == liga) & (movements["temporada"] == season) & movements["tipo"].isin(EXIT_TYPES)
        return bool(mask.any())

    def entry_explained(club: str, liga: str, season: int) -> bool:
        by_level = movements["tipo"].isin(LEVEL_TYPES) & (movements["temporada"] == season - 1)
        by_entry = movements["tipo"].isin(ENTRY_TYPES) & (movements["temporada"] == season)
        return bool(((movements["club_id"] == club) & (movements["hacia_liga"] == liga) & (by_level | by_entry)).any())

    gaps: list[dict[str, object]] = []
    for liga in LIGAS:
        years = sorted(season for (name, season) in present if name == liga)
        for before, after in zip(years, years[1:]):
            if after != before + 1:
                continue
            for club in sorted(present[(liga, before)] - present[(liga, after)]):
                if not exit_explained(club, liga, before):
                    gaps.append(_gap(after, "movimiento_sin_explicar", f"{liga}:{club}", f"salió de {liga} tras {before} y ningún movimiento lo explica"))
            for club in sorted(present[(liga, after)] - present[(liga, before)]):
                if not entry_explained(club, liga, after):
                    gaps.append(_gap(after, "movimiento_sin_explicar", f"{liga}:{club}", f"entró a {liga} en {after} y ningún movimiento lo explica"))
    return gaps


def validate_movements(seasons: pd.DataFrame, movements: pd.DataFrame, known_refs: set[str] | None = None) -> Findings:
    """Cruza los movimientos con las plantillas. Errores (bloquean): valores inválidos, destino que no se cumple, retiros sin partidos o fuera de fecha, partidos que no existen.
    Huecos (avisan): entradas y salidas sin movimiento, y movimientos de confianza baja."""
    present = _presence(seasons)
    errors = _row_errors(movements, set(seasons["club_id"])) + _destination_errors(movements, present) + _mid_tournament_errors(movements, seasons)
    if known_refs is not None:
        errors += _reference_errors(movements, known_refs)
    gaps = _unexplained(present, movements)
    for _, row in movements[movements["confianza"] == "baja"].iterrows():
        gaps.append(_gap(int(row["temporada"]), "movimiento_baja_confianza", f"{row['liga']}:{row['club_id']}", f"{row['tipo']} sin confirmar: {row['motivo']}"))
    return Findings(errors, gaps)
```

- [ ] **Step 4: Verifica que pasan**

Run: `py -3.11 -m pytest tests/test_club_movements.py -q -p no:cacheprovider`
Expected: todas pasan (≈ 31).

- [ ] **Step 5: Commit**

```bash
git add gronestats/analysis/club_movements.py tests/test_club_movements.py
git commit -m "feat(movimientos): carga, validador y grupos de los movimientos de clubes" -m "Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>"
```

---

### Task 4: Esquema 1.20.0 y construcción del bundle

**Files:**
- Modify: `gronestats/web_bundle/schema.py:37` (versión) y `:194` (tablas)
- Modify: `gronestats/web_bundle/build.py` (`INT_COLUMNS` línea ~51; nueva función antes de `build_web_bundle` línea ~732; llamada tras `tables["final_matches"] = final_matches` línea ~783; argumento y `main`)
- Create: `tests/test_build_club_tables.py`

- [ ] **Step 1: Escribe la prueba que falla** (`tests/test_build_club_tables.py`)

```python
"""`build_club_tables`: las plantillas y los movimientos que entran al bundle web."""

from __future__ import annotations

import pandas as pd
import pytest

from gronestats.analysis.club_movements import CSV_COLUMNS
from gronestats.web_bundle.build import build_club_tables

MATCH_COLUMNS = ["season", "match_id", "home_id", "away_id", "date"]


def _liga1() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    matches = pd.DataFrame({"season": [2025, 2026], "match_id": [10, 11], "home_id": [1, 1], "away_id": [3, 4], "date": pd.to_datetime(["2025-03-01", "2026-03-01"])})
    finals = pd.DataFrame(columns=MATCH_COLUMNS)
    teams = pd.DataFrame({"team_id": [1, 3, 4], "name": ["Alfa", "Gama", "Delta"]})
    return matches, finals, teams


def _csv(path, *rows: dict) -> None:
    pd.DataFrame(list(rows), columns=list(CSV_COLUMNS)).to_csv(path, index=False, encoding="utf-8-sig")


def _row(**changes) -> dict:
    base = {"club_id": "3", "liga": "liga-1", "temporada": 2025, "tipo": "descenso", "momento": "fin_de_temporada", "fecha": "", "desde_liga": "liga-1", "hacia_liga": "liga-2",
            "motivo": "Último de la tabla acumulada", "partidos_afectados": "", "fuentes": "https://ejemplo.org (2026-12-16)", "confianza": "alta"}
    return base | changes


def test_without_the_csv_the_tables_exist_but_nothing_is_validated(tmp_path) -> None:
    matches, finals, teams = _liga1()

    seasons, movements, gaps = build_club_tables(matches, finals, teams, None, tmp_path / "no-existe.csv")

    assert len(seasons) == 4 and movements.empty and gaps.empty


def test_a_valid_csv_publishes_its_rows_and_reports_what_it_does_not_explain(tmp_path) -> None:
    matches, finals, teams = _liga1()
    path = tmp_path / "movimientos_clubes.csv"
    _csv(path, _row())

    seasons, movements, gaps = build_club_tables(matches, finals, teams, None, path)

    assert list(movements["club_id"]) == ["3"] and list(movements["season"]) == [2025]
    assert [gap["scope"] for gap in gaps.to_dict("records")] == ["liga-1:4"]  # Delta entró en 2026 y nadie lo explica


def test_a_rule_failure_stops_the_release(tmp_path) -> None:
    matches, finals, teams = _liga1()
    path = tmp_path / "movimientos_clubes.csv"
    _csv(path, _row(club_id="999"))

    with pytest.raises(ValueError, match="no cumple las reglas"):
        build_club_tables(matches, finals, teams, None, path)
```

- [ ] **Step 2: Verifica que falla**

Run: `py -3.11 -m pytest tests/test_build_club_tables.py -q -p no:cacheprovider`
Expected: `ImportError: cannot import name 'build_club_tables' from 'gronestats.web_bundle.build'`.

- [ ] **Step 3: Esquema.** En `gronestats/web_bundle/schema.py` cambia `SCHEMA_VERSION = "1.19.0"` por `SCHEMA_VERSION = "1.20.0"` y antes de la línea `    "known_gaps": TableSpec(("season", "kind", "scope", "reason", "source")),` añade:

```python
    # Plantilla de cada liga por temporada (derivada) y movimientos de clubes entre ligas (a mano, con fuente en el CSV): ascensos, descensos, reposiciones, retiros, expulsiones.
    # ``club_id`` es el team_id como texto o, si el club no lo tiene, su club_key. Solo entran los de confianza alta o media.
    "club_seasons": TableSpec(("liga", "season", "club_id", "club_key", "team_id", "name", "n_matches", "first_date", "last_date"), ("liga", "season", "club_id")),
    "club_movements": TableSpec(("club_id", "liga", "season", "tipo", "momento", "fecha", "desde_liga", "hacia_liga", "motivo", "partidos_afectados", "confianza"), ("club_id", "liga", "season", "tipo")),
```

- [ ] **Step 4: Constructor.** En `gronestats/web_bundle/build.py`:

(a) Añade `"n_matches"` al conjunto `INT_COLUMNS` (línea ~51).

(b) Importa arriba, junto a los demás imports del paquete:

```python
from gronestats.analysis.club_movements import build_club_seasons, empty_movements_table, load_movements, public_movements, validate_movements
```

(c) Antes de `def build_web_bundle(` añade:

```python
def build_club_tables(
    matches: pd.DataFrame, final_matches: pd.DataFrame, teams: pd.DataFrame, competitions_dir: Path | None, movements_path: Path,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """``club_seasons``, ``club_movements`` (solo confianza alta o media) y los huecos que deja el validador. Sin ``movimientos_clubes.csv`` las tablas de movimientos van vacías y nada se valida;
    con él, una regla rota (errores) detiene el release."""
    columns = ["season", "match_id", "home_id", "away_id", "date"]
    liga1 = pd.concat([matches[columns], final_matches[columns]], ignore_index=True).drop_duplicates("match_id")
    comp: dict[str, pd.DataFrame] = {}
    if competitions_dir is not None and (Path(competitions_dir) / "group_teams.parquet").exists():
        comp = {name: pd.read_parquet(Path(competitions_dir) / f"{name}.parquet") for name in ("matches", "teams", "group_teams")}
    seasons = build_club_seasons(liga1, teams, comp.get("matches"), comp.get("teams"), comp.get("group_teams"))
    no_gaps = pd.DataFrame(columns=list(TABLES["known_gaps"].columns))
    if not Path(movements_path).exists():
        return seasons, empty_movements_table(), no_gaps
    movements = load_movements(Path(movements_path))
    refs = {str(value) for value in liga1["match_id"]} | ({str(value) for value in comp["matches"]["slug"]} if "matches" in comp else set())
    findings = validate_movements(seasons, movements, refs)
    if findings.errors:
        raise ValueError("movimientos_clubes.csv no cumple las reglas:\n" + "\n".join(findings.errors))
    return seasons, public_movements(movements), pd.DataFrame(findings.gaps, columns=list(TABLES["known_gaps"].columns))
```

(d) En la firma de `build_web_bundle` añade el parámetro `competitions_dir: Path | None = None` (después de `release_id`), y justo después de la línea `    tables["final_matches"] = final_matches` añade:

```python
    club_seasons, club_movements, movement_gaps = build_club_tables(matches, final_matches, tables["teams"], competitions_dir, analytics_dir / "movimientos_clubes.csv")
    tables["club_seasons"], tables["club_movements"] = _typed(club_seasons, "club_seasons"), _typed(club_movements, "club_movements")
    tables["known_gaps"] = _typed(pd.concat([tables["known_gaps"], movement_gaps], ignore_index=True), "known_gaps")
```

(e) En `main()`: junto a los demás `parser.add_argument(...)` añade

```python
    parser.add_argument("--competitions-dir", type=Path, default=root / "data" / "competiciones" / "web" / "current", help="Release de competiciones (plantillas de Liga 2 y 3).")
```

y pasa `competitions_dir=args.competitions_dir` en la llamada a `build_web_bundle(...)` (línea ~845).

- [ ] **Step 5: Verifica**

Run: `py -3.11 -m pytest tests/test_build_club_tables.py tests/test_web_bundle.py -q -p no:cacheprovider`
Expected: todo pasa. Si `tests/test_web_bundle.py` falla por la versión `1.19.0` o por el número de tablas, ejecuta `Grep` de `1.19.0` en `tests/`, `web/` y `docs/recursos-dashboard/` y actualiza solo esas cifras a `1.20.0` y al nuevo número de tablas.

- [ ] **Step 6: Commit**

```bash
git add gronestats/web_bundle/schema.py gronestats/web_bundle/build.py tests/test_build_club_tables.py
git commit -m "feat(bundle): esquema 1.20.0 con club_seasons y club_movements validados" -m "Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>"
```

(Si tocaste otros tests por la versión, añádelos al `git add`.)

---

### Task 5: API (movimientos, trayectoria y `calendar_status`)

**Files:**
- Modify: `gronestats/api/queries.py` (import al inicio; `calendar_status` en el diccionario de `matches_catalog` línea 309; funciones nuevas al final)
- Modify: `gronestats/api/app.py` (dos endpoints, junto a `league_table` línea ~208)
- Modify: `gronestats/api/competitions.py` (`calendar_status` en `_match_row` línea ~56, en la ficha línea ~269 y en la lista de partidos del club línea ~397)
- Create: `tests/test_api_movements.py`

- [ ] **Step 1: Escribe la prueba que falla** (`tests/test_api_movements.py`)

```python
"""`/v1/movimientos`, `/v1/clubs/{id}/trayectoria` y `calendar_status`."""

from __future__ import annotations

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from gronestats.analysis.club_movements import CALENDAR_STATUSES, CSV_COLUMNS
from gronestats.api.app import create_app
from gronestats.web_bundle.build import build_web_bundle
from tests.fixtures.web_inputs import PNG, SEASONS, make_web_inputs


@pytest.fixture(scope="module")
def client(tmp_path_factory: pytest.TempPathFactory) -> TestClient:
    root = tmp_path_factory.mktemp("api_movements")
    inputs = make_web_inputs(root / "inputs")
    row = {"club_id": "3", "liga": "liga-1", "temporada": SEASONS[0], "tipo": "descenso", "momento": "fin_de_temporada", "fecha": "", "desde_liga": "liga-1", "hacia_liga": "liga-2",
           "motivo": "Último de la tabla acumulada", "partidos_afectados": "", "fuentes": "https://ejemplo.org (2026-12-16)", "confianza": "alta"}
    pd.DataFrame([row], columns=list(CSV_COLUMNS)).to_csv(inputs.analytics_dir / "movimientos_clubes.csv", index=False, encoding="utf-8-sig")
    bundle = root / "web"
    build_web_bundle(inputs.data_dir, inputs.analytics_dir, inputs.analytics_dir, bundle, seasons=SEASONS, images_dir=inputs.images_dir)
    images = root / "images"
    (images / "teams").mkdir(parents=True)
    (images / "players").mkdir()
    (images / "teams" / "1.png").write_bytes(PNG)
    return TestClient(create_app(bundle_dir=bundle, images_dir=images, competitions_dir=root / "sin-competiciones"))


def test_the_page_of_the_league_season_groups_the_movement(client: TestClient) -> None:
    body = client.get("/v1/movimientos", params={"liga": "liga-1", "season": SEASONS[0]}).json()

    assert body["count"] == 1 and [item["club_id"] for item in body["groups"]["descendieron"]] == ["3"]
    item = body["groups"]["descendieron"][0]
    assert item["name"] == "Gama" and item["motivo"] == "Último de la tabla acumulada" and item["hacia_liga"] == "liga-2"
    assert all(not body["groups"][key] for key in body["groups"] if key != "descendieron")


def test_the_next_league_sees_the_arrival(client: TestClient) -> None:
    body = client.get("/v1/movimientos", params={"liga": "liga-2", "season": SEASONS[0] + 1}).json()

    assert [item["club_id"] for item in body["groups"]["llegaron_por_descenso"]] == ["3"]


def test_an_unknown_league_is_a_422_and_an_empty_season_is_not_an_error(client: TestClient) -> None:
    assert client.get("/v1/movimientos", params={"liga": "liga-9", "season": 2025}).status_code == 422
    empty = client.get("/v1/movimientos", params={"liga": "liga-1", "season": 1999}).json()
    assert empty["count"] == 0


def test_the_trajectory_lists_the_seasons_and_the_movements_of_a_club(client: TestClient) -> None:
    body = client.get("/v1/clubs/3/trayectoria").json()

    assert body["club_id"] == "3" and body["name"] == "Gama"
    assert [(row["liga"], row["season"]) for row in body["seasons"]] == [("liga-1", season) for season in SEASONS]
    assert [move["tipo"] for move in body["movements"]] == ["descenso"]
    assert client.get("/v1/clubs/no-existe/trayectoria").status_code == 404


def test_every_listed_match_carries_a_calendar_status(client: TestClient) -> None:
    rows = client.get(f"/v1/seasons/{SEASONS[-1]}/matches").json()["rows"]

    assert rows and {row["calendar_status"] for row in rows} <= set(CALENDAR_STATUSES)
```

- [ ] **Step 2: Verifica que falla**

Run: `py -3.11 -m pytest tests/test_api_movements.py -q -p no:cacheprovider`
Expected: FAIL (404 en `/v1/movimientos`, y `KeyError: 'calendar_status'`).

- [ ] **Step 3: `queries.py`.** Añade al bloque de imports de `gronestats.analysis` (junto a `from gronestats.analysis.match_status import ...`):

```python
from gronestats.analysis.club_movements import LIGAS, MOVEMENT_GROUPS, movement_group, normalize_calendar_status
```

En `matches_catalog`, en el diccionario cuyo primer renglón contiene `"date": row["date"], "status": row["status"],`, cambia esa parte por:

```python
"date": row["date"], "status": row["status"], "calendar_status": normalize_calendar_status(row["status"], row["home_score"], row["away_score"]),
```

Al final del archivo añade:

```python
def movements(release: Release, liga: str, season: int) -> dict[str, Any]:
    """Los movimientos que tocan una liga y temporada, en los grupos de ``MOVEMENT_GROUPS`` (salen al terminar esa temporada, llegan para ella o se van con el torneo en marcha)."""
    if liga not in LIGAS:
        raise Invalid(f"liga desconocida: {liga}; disponibles: {', '.join(LIGAS)}")
    frame = release.q(
        "SELECT mv.club_id, mv.liga, mv.season, mv.tipo, mv.momento, mv.fecha, mv.desde_liga, mv.hacia_liga, mv.motivo, mv.partidos_afectados, mv.confianza, "
        "n.name, n.club_key, n.team_id FROM club_movements mv "
        "LEFT JOIN (SELECT club_id, arg_max(name, season) AS name, any_value(club_key) AS club_key, any_value(team_id) AS team_id FROM club_seasons GROUP BY club_id) n ON n.club_id = mv.club_id "
        "WHERE (mv.liga = ? AND mv.season = ?) OR (mv.hacia_liga = ? AND mv.season IN (?, ?)) ORDER BY mv.fecha NULLS LAST, n.name",
        [liga, season, liga, season - 1, season],
    )
    groups: dict[str, list[dict[str, Any]]] = {key: [] for key in MOVEMENT_GROUPS}
    for row in records(frame):
        key = movement_group(row["tipo"], row["liga"], row["season"], row["hacia_liga"], liga, season)
        if key is not None:
            groups[key].append(row)
    return {"release_id": release.release_id, "liga": liga, "season": season, "count": sum(len(items) for items in groups.values()), "groups": groups}


def club_trajectory(release: Release, club_id: str) -> dict[str, Any]:
    """Los años de un club en cada liga y los movimientos entre ellos."""
    seasons = release.q("SELECT liga, season, club_id, club_key, team_id, name, n_matches, first_date, last_date FROM club_seasons WHERE club_id = ? ORDER BY season, liga", [club_id])
    if seasons.empty:
        raise NotFound(f"no existe el club {club_id}")
    moves = release.q(
        "SELECT liga, season, tipo, momento, fecha, desde_liga, hacia_liga, motivo, partidos_afectados FROM club_movements WHERE club_id = ? ORDER BY season, fecha NULLS LAST", [club_id],
    )
    return {"release_id": release.release_id, "club_id": club_id, "name": str(seasons.iloc[-1]["name"]), "seasons": records(seasons), "movements": records(moves)}
```

- [ ] **Step 4: `app.py`.** Antes de `@app.get("/v1/seasons/{season}/altitude")` añade:

```python
    @app.get("/v1/movimientos")
    def movements(liga: str = Query(max_length=10), season: int = Query(ge=1900, le=2100)) -> dict[str, Any]:
        return run(queries.movements, liga, season)

    @app.get("/v1/clubs/{club_id}/trayectoria")
    def club_trajectory(club_id: str) -> dict[str, Any]:
        return run(queries.club_trajectory, club_id)
```

- [ ] **Step 5: `competitions.py`.** Importa `from gronestats.analysis.club_movements import normalize_calendar_status` y añade `"calendar_status"` en los tres diccionarios, cada edición con su ancla única:

  - `_match_row` (línea ~56): cambia `"walkover": bool(row.walkover), "has_sheet": bool(row.has_sheet),` por `"walkover": bool(row.walkover), "calendar_status": normalize_calendar_status(None, row.home_score, row.away_score, bool(row.walkover)), "has_sheet": bool(row.has_sheet),`
  - ficha del partido (línea ~269): cambia `"referee": _py(m.referee), "walkover": bool(m.walkover),` por `"referee": _py(m.referee), "walkover": bool(m.walkover), "calendar_status": normalize_calendar_status(None, m.home_score, m.away_score, bool(m.walkover)),`
  - partidos del club (línea ~397): cambia `"result": result, "walkover": bool(m.walkover),` por `"result": result, "walkover": bool(m.walkover), "calendar_status": normalize_calendar_status(None, m.home_score, m.away_score, bool(m.walkover)),`

  Cada ancla debe coincidir una sola vez; comprueba con `Grep` antes de editar.

- [ ] **Step 6: Verifica**

Run: `py -3.11 -m pytest tests/test_api_movements.py tests/test_api_competitions.py tests/test_api_matches.py -q -p no:cacheprovider`
Expected: todo pasa. Después ejecuta `py -3.11 -m pytest tests/test_api*.py -q -p no:cacheprovider` y confirma 0 fallos.

- [ ] **Step 7: Commit**

```bash
git add gronestats/api/queries.py gronestats/api/app.py gronestats/api/competitions.py tests/test_api_movements.py
git commit -m "feat(api): movimientos de clubes, trayectoria y estado de calendario de cada partido" -m "Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>"
```

---

### Task 6: Los hechos (`movimientos_clubes.csv`)

Esta tarea es de investigación, no de código. La hacen **dos agentes distintos** y el segundo no ve el razonamiento del primero.

**Files:**
- Create: `docs/recursos-dashboard/datos-de-apoyo/movimientos_clubes.csv`
- Create: `docs/recursos-dashboard/movimientos-de-clubes-fuentes.md` (por cada fila, la cita y qué se comprobó)

- [ ] **Step 1: Agente investigador.** Encárgale por cada liga y temporada del alcance (Liga 1 2022-2026, Liga 2 2023-2026, Liga 3 2025-2026, más los movimientos de 2022 que explican las plantillas de 2023) las filas del CSV con las columnas `CSV_COLUMNS` de `club_movements.py`. Reglas: fuentes públicas (Wikipedia en español e inglés, FPF/LFP/LINFA y prensa) leídas por el agente; **no** descargar de sofascore.com ni de dechalaca.com; cada fila con al menos una fuente con enlace y fecha de consulta, y confianza `alta` solo con fuente oficial o dos independientes; lo marcado «[resumen]» en `docs/recursos-dashboard/ligas-2-y-3-estructura-wikipedia.md` se comprueba en la fuente antes de entrar; el `club_id` sale de `club_seasons` (ejecuta `py -3.11 -c` con `build_club_seasons`, o consulta `GET /v1/clubs/{id}/trayectoria` con el bundle construido); los `partidos_afectados` citan `match_id` (Liga 1) o `slug` (Liga 2 y 3) existentes; `motivo` en una frase neutral y sin nombrar la fuente de datos de la web.
- [ ] **Step 2: Casos de oro obligatorios** (cada uno debe estar y con su explicación): Binacional (vuelta a Liga 1 en 2025, salida a mitad del Clausura, 5 partidos anulados), Juan Aurich y Unión Huaral (descenso administrativo antes de la Fase Regional 2024), Deportivo Municipal (licencia revocada, 2024), Alfonso Ugarte (2023, walkovers), Rauker FC (2025), FC San Marcos (2026), Corazón de León, Defensor Arguedas y Sporting Company (2026).
- [ ] **Step 3: Construye el bundle y mide los huecos.** Run: `py -3.11 -m gronestats.web_bundle.build`
  Expected: sale con código 0 (si no, el mensaje lista las reglas rotas: corrige el CSV). Después lista los huecos que quedan con `py -3.11 -c "import pandas as pd; k = pd.read_parquet(r'gronestats/data/Liga 1 Peru/web/current/known_gaps.parquet'); print(k[k['kind'].str.startswith('movimiento')].to_string())"`: cada fila es una entrada o salida sin explicar o un movimiento de confianza baja, y la lista va al informe.
- [ ] **Step 4: Agente revisor en frío.** Distinto del anterior; recibe solo el CSV, `movimientos-de-clubes-fuentes.md` y una rúbrica escrita antes: (1) cada fila tiene fuente abierta y que dice lo que la fila afirma; (2) ninguna `confianza alta` sin fuente oficial o dos independientes; (3) cada caso de oro está y es coherente con `competiciones_huecos.csv` y `resultados_oficiales.csv`; (4) no hay entradas ni salidas sin explicar que debieran estarlo. Informa fila por fila: confirmada, corregida o dudosa. Se itera con sus hallazgos; si tres rondas no mejoran, se informa BLOQUEADO con la evidencia.
- [ ] **Step 5: Commit**

```bash
git add docs/recursos-dashboard/datos-de-apoyo/movimientos_clubes.csv docs/recursos-dashboard/movimientos-de-clubes-fuentes.md
git commit -m "datos: movimientos de clubes entre ligas con su fuente y confianza" -m "Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>"
```

---

### Task 7: Web, funciones puras y componentes

**Files:**
- Create: `web/lib/movements.ts`, `web/lib/movements.test.ts`
- Create: `web/components/MovementBadge.tsx`, `web/components/MovementsBlock.tsx`, `web/components/CalendarStatus.tsx`

- [ ] **Step 1: Escribe la prueba que falla** (`web/lib/movements.test.ts`)

```ts
import { badgeFor, badgesByClub, clubHref, noteForMatch, type MovementItem, type MovementsData } from "./movements";

const item = (changes: Partial<MovementItem>): MovementItem => ({
  club_id: "3", name: "Gama", club_key: null, team_id: 3, liga: "liga-1", season: 2025, tipo: "descenso", momento: "fin_de_temporada", fecha: null,
  desde_liga: "liga-1", hacia_liga: "liga-2", motivo: "Último de la tabla acumulada", partidos_afectados: null, ...changes,
});
const data = (items: MovementItem[]): MovementsData => ({
  liga: "liga-1", season: 2025, count: items.length,
  groups: { ascendieron: [], descendieron: items, llegaron_por_ascenso: [], llegaron_por_descenso: [], salieron_en_torneo: [], repuestos: [] },
});

describe("movements", () => {
  it("cada tipo tiene un símbolo y un texto accesible", () => {
    expect(badgeFor("descenso")).toEqual({ symbol: "▼", label: "Descendió" });
    expect(badgeFor("retiro").symbol).toBe("✖");
    expect(badgeFor("reposicion").label).toBe("Repuesto");
  });

  it("si un club tiene varios movimientos, la insignia es el más grave", () => {
    const badges = badgesByClub(data([item({ tipo: "ascenso" }), item({ tipo: "retiro" })]));
    expect(badges["3"]).toBe("retiro");
    expect(badgesByClub(null)).toEqual({});
  });

  it("une un partido con su movimiento solo por la lista de partidos afectados", () => {
    const moves = data([item({ tipo: "retiro", fecha: "2025-07-14", motivo: "Se retiró del torneo", partidos_afectados: "a; b" })]);
    expect(noteForMatch(moves, "b")).toBe("Retiro: Gama (2025-07-14). Se retiró del torneo");
    expect(noteForMatch(moves, "z")).toBeNull();
    expect(noteForMatch(null, "a")).toBeNull();
  });

  it("enlaza a la ficha de Liga 1 o de la competición según la página", () => {
    expect(clubHref(item({}), "liga-1", 2025)).toBe("/equipos/3-gama?season=2025");
    expect(clubHref(item({ club_key: "gama", team_id: null }), "liga-2", 2025)).toBe("/competicion/liga-2/2025/clubes/gama");
    expect(clubHref(item({ team_id: null, club_key: null }), "liga-1", 2025)).toBeNull();
  });
});
```

- [ ] **Step 2: Verifica que falla**

Run (desde `web/`): `npx jest lib/movements.test.ts`
Expected: FAIL `Cannot find module './movements'`.

- [ ] **Step 3: Implementa `web/lib/movements.ts`**

```ts
import { slug } from "./format"; // relativo: los tests de lib/ no dependen del alias `@/`

export type MovementType = "ascenso" | "descenso" | "descenso_administrativo" | "reposicion" | "retiro" | "expulsion" | "descalificacion" | "licencia_revocada" | "ingreso";
export type CalendarStatusValue = "played" | "awarded" | "annulled" | "postponed";

export type MovementItem = {
  club_id: string; name: string | null; club_key: string | null; team_id: number | null; liga: string; season: number; tipo: MovementType; momento: string;
  fecha: string | null; desde_liga: string; hacia_liga: string; motivo: string; partidos_afectados: string | null;
};

export const GROUP_KEYS = ["ascendieron", "descendieron", "llegaron_por_ascenso", "llegaron_por_descenso", "salieron_en_torneo", "repuestos"] as const;
export type GroupKey = (typeof GROUP_KEYS)[number];
export type MovementsData = { liga: string; season: number; count: number; groups: Record<GroupKey, MovementItem[]> };

export const GROUP_LABELS: Record<GroupKey, string> = {
  ascendieron: "Ascendieron al terminar la temporada",
  descendieron: "Descendieron al terminar la temporada",
  llegaron_por_ascenso: "Llegaron por ascenso",
  llegaron_por_descenso: "Llegaron por descenso",
  salieron_en_torneo: "Salieron durante el torneo",
  repuestos: "Repuestos o admitidos",
};

export const TYPE_LABELS: Record<MovementType, string> = {
  ascenso: "Ascenso", descenso: "Descenso", descenso_administrativo: "Descenso administrativo", reposicion: "Reposición", ingreso: "Ingreso",
  retiro: "Retiro", expulsion: "Expulsión", descalificacion: "Descalificación", licencia_revocada: "Licencia revocada",
};

const BADGES: Record<MovementType, { symbol: string; label: string }> = {
  ascenso: { symbol: "▲", label: "Ascendió" }, descenso: { symbol: "▼", label: "Descendió" }, descenso_administrativo: { symbol: "▼", label: "Descenso administrativo" },
  reposicion: { symbol: "↺", label: "Repuesto" }, ingreso: { symbol: "↺", label: "Ingresó" },
  retiro: { symbol: "✖", label: "Se retiró" }, expulsion: { symbol: "✖", label: "Fue expulsado" }, descalificacion: { symbol: "✖", label: "Fue descalificado" }, licencia_revocada: { symbol: "✖", label: "Perdió la licencia" },
};
const PRIORITY: MovementType[] = ["retiro", "expulsion", "descalificacion", "licencia_revocada", "descenso_administrativo", "descenso", "ascenso", "reposicion", "ingreso"];

export function badgeFor(tipo: MovementType): { symbol: string; label: string } {
  return BADGES[tipo];
}

export function flattenMovements(data: MovementsData | null): MovementItem[] {
  return data === null ? [] : GROUP_KEYS.flatMap((key) => data.groups[key]);
}

/** Una insignia por club para las tablas: gana el movimiento más grave. */
export function badgesByClub(data: MovementsData | null): Record<string, MovementType> {
  const best: Record<string, MovementType> = {};
  for (const entry of flattenMovements(data)) {
    const current = best[entry.club_id];
    if (current === undefined || PRIORITY.indexOf(entry.tipo) < PRIORITY.indexOf(current)) best[entry.club_id] = entry.tipo;
  }
  return best;
}

/** El motivo de un partido anulado o de oficio, solo si algún movimiento lo cita en `partidos_afectados` (id del partido en Liga 1, `slug` en Liga 2 y 3). */
export function noteForMatch(data: MovementsData | null, ref: string): string | null {
  for (const entry of flattenMovements(data)) {
    if ((entry.partidos_afectados ?? "").split(";").map((part) => part.trim()).includes(ref)) {
      return `${TYPE_LABELS[entry.tipo]}${entry.name ? `: ${entry.name}` : ""}${entry.fecha ? ` (${entry.fecha})` : ""}. ${entry.motivo}`;
    }
  }
  return null;
}

/** Ficha del club desde la página de una liga: la de Liga 1 si hay `team_id`, la de la competición si hay `club_key`. */
export function clubHref(entry: MovementItem, pageLiga: string, season: number): string | null {
  if (pageLiga === "liga-1") return entry.team_id === null ? null : `/equipos/${slug(entry.team_id, entry.name ?? "")}?season=${season}`;
  return entry.club_key === null ? null : `/competicion/${pageLiga}/${season}/clubes/${entry.club_key}`;
}
```

Si `slug(3, "Gama")` no devuelve `3-gama`, ajusta SOLO el valor esperado de la prueba al que devuelve `slug` (mira `web/lib/format.ts`): lo que importa es que el enlace use la misma función que el resto de la web.

- [ ] **Step 4: Verifica**

Run (desde `web/`): `npx jest lib/movements.test.ts`
Expected: `4 passed`.

- [ ] **Step 5: Componentes.**

`web/components/MovementBadge.tsx`

```tsx
import { badgeFor, type MovementType } from "@/lib/movements";

/** Insignia de un movimiento con su texto accesible; el símbolo no es lo único que lo dice. */
export default function MovementBadge({ tipo }: { tipo: MovementType }) {
  const { symbol, label } = badgeFor(tipo);
  return (
    <span role="img" aria-label={label} title={label} className="inline-flex shrink-0 items-center rounded border border-line-strong px-1 text-[0.7rem] leading-4 text-muted">
      {symbol}
    </span>
  );
}
```

`web/components/CalendarStatus.tsx`

```tsx
import type { CalendarStatusValue } from "@/lib/movements";

const LABELS: Record<Exclude<CalendarStatusValue, "played">, string> = { awarded: "De oficio", annulled: "Anulado", postponed: "Aplazado" };

/** Estado de un partido que no se jugó con normalidad, con su motivo cuando un movimiento lo explica. Lo jugado no muestra nada. */
export default function CalendarStatus({ status, note }: { status: CalendarStatusValue | undefined; note?: string | null }) {
  if (status === undefined || status === "played") return null;
  return (
    <span className="text-xs text-muted" title={note ?? undefined}>
      {LABELS[status]}
      {note ? <span className="block max-w-prose">{note}</span> : null}
    </span>
  );
}
```

`web/components/MovementsBlock.tsx`

```tsx
import Link from "next/link";
import MovementBadge from "@/components/MovementBadge";
import { formatDate } from "@/lib/format";
import { clubHref, GROUP_KEYS, GROUP_LABELS, type MovementsData } from "@/lib/movements";

/** Quién subió, bajó, llegó, fue repuesto o salió con el torneo en marcha; sin datos o sin movimientos no ocupa lugar. */
export default function MovementsBlock({ data, season }: { data: MovementsData | null; season: number }) {
  if (data === null || data.count === 0) return null;
  const keys = GROUP_KEYS.filter((key) => data.groups[key].length > 0);
  return (
    <section aria-labelledby="movimientos" className="mb-5 rounded-lg border border-line bg-surface p-3">
      <h2 id="movimientos" className="text-base font-semibold">Movimientos de clubes · {season}</h2>
      <div className="mt-2 grid gap-x-6 gap-y-3 sm:grid-cols-2">
        {keys.map((key) => (
          <div key={key}>
            <h3 className="text-sm font-medium text-muted">{GROUP_LABELS[key]}</h3>
            <ul className="mt-1 space-y-1 text-sm">
              {data.groups[key].map((entry) => {
                const href = clubHref(entry, data.liga, season);
                const name = entry.name ?? entry.club_id;
                return (
                  <li key={`${entry.club_id}-${entry.tipo}`}>
                    <MovementBadge tipo={entry.tipo} />{" "}
                    {href ? <Link href={href} className="font-medium hover:underline">{name}</Link> : <span className="font-medium">{name}</span>}
                    {entry.fecha ? <span className="num text-xs text-muted"> · {formatDate(entry.fecha)}</span> : null}
                    <span className="block text-xs text-muted">{entry.motivo}</span>
                  </li>
                );
              })}
            </ul>
          </div>
        ))}
      </div>
    </section>
  );
}
```

- [ ] **Step 6: Verifica tipos**

Run (desde `web/`): `npm run typecheck`
Expected: sin errores.

- [ ] **Step 7: Commit**

```bash
git add web/lib/movements.ts web/lib/movements.test.ts web/components/MovementBadge.tsx web/components/MovementsBlock.tsx web/components/CalendarStatus.tsx
git commit -m "feat(web): insignias, bloque de movimientos y estado de calendario" -m "Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>"
```

---

### Task 8: Web, cableado en páginas y listas

**Files:**
- Modify: `web/app/liga/[season]/[tournament]/page.tsx`
- Modify: `web/components/LeagueTable.tsx`
- Modify: `web/components/MatchesTable.tsx` y las páginas que lo usan
- Modify: `web/app/competicion/[liga]/[temporada]/page.tsx`, `web/app/competicion/[liga]/[temporada]/partidos/page.tsx`
- Modify: `web/components/competitions/CompetitionMatchList.tsx`, `web/lib/competitionTypes.ts`
- Modify: `web/app/equipos/[slug]/page.tsx` (trayectoria)

- [ ] **Step 1: Página de liga (`web/app/liga/[season]/[tournament]/page.tsx`).** Cuatro cambios.
  1. Importa: `import MovementsBlock from "@/components/MovementsBlock";` y `import { badgesByClub, type MovementsData } from "@/lib/movements";`
  2. Cambia `const [standings, table, perMatchTable, { seasons }, pointsRace, odds] = await Promise.all([` por `const [standings, table, perMatchTable, { seasons }, pointsRace, odds, movementsResult] = await Promise.all([`
  3. Después de la línea `    getJsonSafe<TitleOddsData>(\`/v1/seasons/${season}/title-odds\`),` añade `    getJsonSafe<MovementsData>(\`/v1/movimientos?liga=liga-1&season=${season}\`),` y, después del `]);` de ese `Promise.all`, la línea `  const movements = movementsResult.ok ? movementsResult.data : null;`
  4. Ejecuta `Grep` de `</header>` en el archivo: debe haber una sola coincidencia; justo después de ella inserta `      <MovementsBlock data={movements} season={season} />`. En el `<LeagueTable ...>` (busca `<LeagueTable`) añade la propiedad `badges={badgesByClub(movements)}`.

- [ ] **Step 2: `LeagueTable.tsx`.** Acepta `badges?: Record<string, MovementType>` en sus props y, donde se pinta el nombre del club de cada fila (busca `team.name`), añade a continuación:

```tsx
{badges?.[String(row.team.team_id)] ? <MovementBadge tipo={badges[String(row.team.team_id)]} /> : null}
```

con `import MovementBadge from "@/components/MovementBadge";` e `import type { MovementType } from "@/lib/movements";`. Si la variable de la fila no se llama `row`, usa la que use ese archivo.

- [ ] **Step 3: Lista de partidos de Liga 1.** En `web/lib/types.ts` busca el tipo de la fila del catálogo (el que tiene `status` y `home_score`) y añade `calendar_status?: CalendarStatusValue;` con `import type { CalendarStatusValue } from "@/lib/movements";`. En `MatchesTable.tsx` acepta `movements?: MovementsData | null` y, junto al marcador de cada fila, añade `<CalendarStatus status={row.calendar_status} note={noteForMatch(movements ?? null, String(row.match_id))} />`. En cada página que use `<MatchesTable` (`Grep`), pide `getJsonSafe<MovementsData>(\`/v1/movimientos?liga=liga-1&season=${season}\`)` y pásalo.

- [ ] **Step 4: Competiciones (Liga 2 y 3).** En `web/lib/competitionTypes.ts`, dentro de `CompMatchRow`, añade `calendar_status?: CalendarStatusValue;`. En `CompetitionMatchList.tsx` añade la propiedad `movements?: MovementsData | null` y cambia la línea

```tsx
{row.walkover || !row.has_sheet ? <span className="text-xs text-muted">{row.walkover ? "de oficio" : "sin hoja"}</span> : null}
```

por

```tsx
<CalendarStatus status={row.calendar_status} note={noteForMatch(movements ?? null, row.slug)} />
{!row.walkover && !row.has_sheet ? <span className="text-xs text-muted">sin hoja</span> : null}
```

En `web/app/competicion/[liga]/[temporada]/page.tsx` y en `.../partidos/page.tsx`, pide `getJsonSafe<MovementsData>(\`/v1/movimientos?liga=${liga}&season=${temporada}\`)` (usa los nombres de parámetros que ya tenga la página), pasa `movements` a `CompetitionMatchList` y, en la primera, pon `<MovementsBlock data={movements} season={temporada} />` debajo del encabezado.

- [ ] **Step 5: Ficha del club (`web/app/equipos/[slug]/page.tsx`).** Pide `getJsonSafe<ClubTrajectory>(\`/v1/clubs/${team.team_id}/trayectoria\`)` y muestra bajo el encabezado una lista de sus años por liga con sus movimientos. Añade el tipo y el componente:

```ts
// web/lib/movements.ts (añadir)
export type ClubTrajectory = {
  club_id: string; name: string;
  seasons: { liga: string; season: number; name: string | null; n_matches: number }[];
  movements: { liga: string; season: number; tipo: MovementType; fecha: string | null; desde_liga: string; hacia_liga: string; motivo: string }[];
};
```

```tsx
// web/components/ClubTrajectory.tsx
import MovementBadge from "@/components/MovementBadge";
import type { ClubTrajectory as Trajectory } from "@/lib/movements";

const LIGA_NAMES: Record<string, string> = { "liga-1": "Liga 1", "liga-2": "Liga 2", "liga-3": "Liga 3", fuera: "fuera de las ligas" };

export default function ClubTrajectory({ data }: { data: Trajectory | null }) {
  if (data === null || data.seasons.length === 0) return null;
  return (
    <section aria-labelledby="trayectoria" className="mb-5 rounded-lg border border-line bg-surface p-3">
      <h2 id="trayectoria" className="text-base font-semibold">Trayectoria</h2>
      <ol className="mt-2 space-y-1 text-sm">
        {data.seasons.map((row) => (
          <li key={`${row.liga}-${row.season}`}>
            <span className="num font-medium">{row.season}</span> · {LIGA_NAMES[row.liga]} <span className="text-xs text-muted">({row.n_matches} partidos)</span>
            {data.movements.filter((move) => move.liga === row.liga && move.season === row.season).map((move) => (
              <span key={move.tipo} className="block pl-4 text-xs text-muted"><MovementBadge tipo={move.tipo} /> {move.motivo} ({LIGA_NAMES[move.desde_liga]} → {LIGA_NAMES[move.hacia_liga]})</span>
            ))}
          </li>
        ))}
      </ol>
    </section>
  );
}
```

- [ ] **Step 6: Verifica**

Run (desde `web/`): `npm run typecheck` y `npx jest`
Expected: sin errores de tipos y toda la suite de Jest en verde.

- [ ] **Step 7: Commit**

```bash
git add web/app web/components web/lib
git commit -m "feat(web): movimientos y estados de calendario en las páginas de liga, partidos y club" -m "Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>"
```

---

### Task 9: Medición en navegador y comprobaciones de texto

- [ ] **Step 1: Arranca todo.** Reconstruye el bundle con los movimientos reales (`py -3.11 -m gronestats.web_bundle.build`) y levanta la web con `py -3.11 scripts/dev_web.py` (API en 8000, web en 3000). Si hay un `node` viejo en el puerto 3000, ciérralo con `Stop-Process` por puerto antes de reiniciar (`TaskStop` no lo mata).
- [ ] **Step 2: Mide el DOM a 390, 768 y 1280 px** en `/liga/2026/Clausura`, `/liga/2025/Clausura`, `/partidos?season=2025`, `/competicion/liga-2/2026`, `/competicion/liga-3/2026/partidos` y la ficha de Binacional. Para cada ancho comprueba con `scripts/audit_layout.py` (mira su ayuda con `py -3.11 scripts/audit_layout.py --help`) o con JavaScript en el navegador: `document.documentElement.scrollWidth <= document.documentElement.clientWidth` (sin desborde horizontal); el bloque «Movimientos» visible y sin recortes; las insignias de la tabla no solapan el nombre del club (`getBoundingClientRect` del nombre y de la insignia sin intersección); las notas de los partidos de oficio no se salen de su fila. Tema claro y oscuro emulados.
- [ ] **Step 3: Comprobaciones de texto.** Run: `py -3.11 scripts/check_links.py`
  Expected: sin enlaces rotos y sin que ninguna página nombre la fuente de los datos (el script ya lo vigila).
- [ ] **Step 4: Casos de oro en pantalla.** Verifica a ojo y por DOM que se ven: Binacional 2025 (reposición, salida a mitad del Clausura y sus 5 partidos anulados con motivo), Juan Aurich y Unión Huaral (descenso administrativo 2024), FC San Marcos 2026 (retiro), Corazón de León, Defensor Arguedas y Sporting Company (Liga 3 2026). Anota cada uno con su medición.
- [ ] **Step 5: Commit del informe**

```bash
git add docs/recursos-dashboard/movimientos-de-clubes-verificacion.md
git commit -m "docs: verificación en navegador de los movimientos de clubes" -m "Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>"
```

---

### Task 10: El empaquetado de Vercel sigue funcionando

- [ ] **Step 1:** Run: `py -3.11 scripts/build_vercel_api.py --out .vercel-api --smoke`
  Expected: exit 0; el release incluye `club_seasons.parquet` y `club_movements.parquet` (el ensamblador copia las tablas del esquema); el módulo nuevo `gronestats/analysis/club_movements.py` entra en los «módulos de código».
- [ ] **Step 2:** En `scripts/build_vercel_api.py` busca la función que ejecuta las comprobaciones de la prueba de humo (busca `compare-seasons`) y añade una comprobación `GET /v1/movimientos?liga=liga-1&season=<temporada más reciente>` que exige 200 y las seis claves de `groups`; añade su prueba en `tests/test_build_vercel_api.py` siguiendo el patrón de las comprobaciones vecinas.
- [ ] **Step 3:** Run: `py -3.11 -m pytest tests/test_build_vercel_api.py -q -p no:cacheprovider`
  Expected: todas pasan.
- [ ] **Step 4: Commit**

```bash
git add scripts/build_vercel_api.py tests/test_build_vercel_api.py
git commit -m "test(deploy): la prueba de humo del ensamblador cubre /v1/movimientos" -m "Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>"
```

Nota: al subir `SCHEMA_VERSION` los releases anteriores a 1.20.0 dejan de abrirse (les faltan tablas). El rollback por datos de `despliegue-vercel.md` §9 debe decirlo.

---

### Task 11: Cierre

- [ ] **Step 1: Suite completa de Python.** Run: `py -3.11 -m pytest tests -q -p no:cacheprovider --ignore=tests/test_sofascore_results.py`
  Expected: 0 fallos.
- [ ] **Step 2: Web.** Run (desde `web/`): `npm run typecheck`, `npx jest` y `npm run build`. Expected: los tres sin errores.
- [ ] **Step 3: Verificación en un clon limpio.** Crea un worktree temporal de `HEAD` **fuera del repo** (por ejemplo en el directorio temporal de la sesión), ejecuta ahí la suite de Python y quítalo con `git worktree remove` (sin `--force` mientras haya archivos modificados que no entiendas; no crees enlaces a `node_modules`).
- [ ] **Step 4: Crítico en frío.** Un agente distinto de los que construyeron recibe solo el diff de la rama desde el commit de la especificación, la especificación y esta rúbrica: (1) cada requisito de las secciones 1 a 9 del spec tiene código y prueba; (2) ningún texto público nombra la fuente de los datos; (3) el validador bloquea de verdad (rompe el CSV a propósito en una copia y comprueba que el release no se construye); (4) las insignias y notas son accesibles (texto, no solo símbolo ni color); (5) lo no verificado está dicho. Se itera con sus hallazgos; si tres rondas seguidas no mejoran, BLOQUEADO con la evidencia.
- [ ] **Step 5: Informe.** Estado final (HECHO, HECHO CON RESERVAS, BLOQUEADO o FALTA CONTEXTO) con qué se ejecutó de verdad: pruebas, agentes, mediciones y qué quedó sin verificar.

---

## Autorrevisión del plan contra el spec

- **§4.1 `club_seasons`:** Task 2 y 4. **§4.2 CSV:** Task 6. **§4.3 V1-V6:** Task 3 (V1 `_unexplained`, V2 `_destination_errors`, V3 `_mid_tournament_errors`, V4 y V5 `_row_errors`, V6 `_reference_errors`); el bloqueo al publicar es Task 4.
- **§5 API:** Task 5 (`/v1/movimientos`, `/v1/clubs/{id}/trayectoria`, `calendar_status`). El motivo lo une la web (Task 7 `noteForMatch`, Task 8).
- **§6 calendario:** Task 1 (estado único), Task 5 (Liga 1 y competiciones). Sin filas nuevas para Liga 2 y 3 (ajuste ya anotado en el spec y en el encabezado).
- **§7 web:** bloque, insignias, ficha, lista de partidos: Task 7 y 8.
- **§8 verificación de hechos:** Task 6 (investigador y revisor en frío, casos de oro). **§9 pruebas y mediciones:** Tasks 1-5, 7, 9 y 11.
- **Nombres consistentes entre tareas:** `normalize_calendar_status`, `build_club_seasons`, `load_movements`, `public_movements`, `validate_movements`, `movement_group`, `MOVEMENT_GROUPS`, `empty_movements_table`, `build_club_tables`, `queries.movements`, `queries.club_trajectory`; en la web `MovementItem`, `MovementsData`, `GROUP_KEYS`, `badgesByClub`, `noteForMatch`, `clubHref`, `ClubTrajectory`.

## Reparto en agentes (para la ejecución)

1. **Hechos (Task 6):** agente investigador y, después, agente revisor en frío. Corren en paralelo con las Tasks 1-5 usando un CSV de juguete.
2. **Datos y API (Tasks 1-5, 10):** un agente. Archivos propios: `gronestats/**`, `tests/**` de Python, `scripts/build_vercel_api.py`. Prohibido: `web/**`.
3. **Web (Tasks 7-8):** un agente tras la Task 5 (necesita el contrato de la API). Archivos propios: `web/**`. Prohibido: `gronestats/**`. Sin construir ni reiniciar servidores; las mediciones (Task 9) las hace quien integra.
4. **Integra y verifica (Tasks 9 y 11):** yo, al final, más el crítico en frío.
