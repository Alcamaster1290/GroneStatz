"""Arqueros: tiros al arco recibidos, goles recibidos y % de paradas, con y sin penales.

Existe para contestar «¿paró peor el arquero X este año?» sin rehacer a mano la atribución de los tiros. El release no dice qué arquero estaba en cancha en cada tiro,
así que solo se atribuye con certeza: el partido **completo** de un equipo con **un único arquero** (posición ``G`` con minutos en ``player_match``), 90 minutos o más
y con tiros en ``shot_events``. Los demás partidos se cuentan aparte (``excluded_matches``) y su motivo queda en la tabla por partido; nunca se reparten.

Reglas:
- Tiro al arco recibido = tiro del rival con ``shot_type`` ``save`` (parada) o ``goal``. ``miss``, ``post``, ``block`` y ``blocked-off-line`` (lo saca un defensor en la línea)
  no son tiros al arco. La tanda de penales (``situation == 'shootout'``) no cuenta. Los autogoles no son tiros: ``goals_against`` puede ser menor que los goles del marcador.
- Penal = ``situation == 'penalty'``; ``np_*`` son las mismas cifras sin penales. Los penales recibidos, parados y convertidos van aparte (un penal desviado no es tiro al arco).
- Partido anulado, sin marcador o adjudicado sin jugarse: no existe para esta tabla. Sin partidos atribuibles, las cifras son nulas (no cero).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from gronestats.analysis.match_status import is_administrative, is_annulled

FULL_MATCH_MINUTES = 90
ON_TARGET = ("save", "goal")
KEEPER_POSITION = "G"

GOALKEEPER_MATCH_COLUMNS = (
    "season", "match_id", "team_id", "player_id", "minutes", "keepers", "full_match", "exclusion",
    "shots_on_target_against", "goals_against", "saves", "np_shots_on_target_against", "np_goals_against", "np_saves",
    "pens_faced", "pens_saved", "pens_scored", "saves_provider",
)
GOALKEEPER_SEASON_COLUMNS = (
    "season", "player_id", "team_id", "matches", "minutes", "full_matches", "excluded_matches",
    "shots_on_target_against", "goals_against", "saves", "save_pct",
    "np_shots_on_target_against", "np_goals_against", "np_saves", "np_save_pct",
    "pens_faced", "pens_saved", "pens_scored", "saves_provider",
)
_COUNTS = (
    "shots_on_target_against", "goals_against", "saves", "np_shots_on_target_against", "np_goals_against", "np_saves", "pens_faced", "pens_saved", "pens_scored", "saves_provider",
)


def _played(matches: pd.DataFrame) -> pd.DataFrame:
    status = matches["status"] if "status" in matches.columns else pd.Series(pd.NA, index=matches.index)
    keep = matches["home_score"].notna() & matches["away_score"].notna() & ~is_annulled(status) & ~is_administrative(status)
    return matches.loc[keep, ["season", "match_id", "home_id", "away_id"]]


def _against(shots: pd.DataFrame, played: pd.DataFrame) -> pd.DataFrame:
    """Tiros recibidos por (temporada, partido, equipo que defiende): el tirador es el rival."""
    shots = shots[shots["situation"].astype("string") != "shootout"]
    sides = pd.concat([played.rename(columns={"home_id": "team_id", "away_id": "defender"}), played.rename(columns={"away_id": "team_id", "home_id": "defender"})])
    shots = shots.merge(sides[["season", "match_id", "team_id", "defender"]], on=["season", "match_id", "team_id"], how="inner")
    kind = shots["shot_type"].astype("string")
    penalty = shots["situation"].astype("string") == "penalty"
    on_target, goal, save = kind.isin(ON_TARGET), kind == "goal", kind == "save"
    frame = pd.DataFrame({
        "season": shots["season"], "match_id": shots["match_id"], "team_id": shots["defender"],
        "shots_on_target_against": on_target, "goals_against": goal, "saves": save,
        "np_shots_on_target_against": on_target & ~penalty, "np_goals_against": goal & ~penalty, "np_saves": save & ~penalty,
        "pens_faced": penalty, "pens_saved": penalty & save, "pens_scored": penalty & goal,
    })
    return frame.groupby(["season", "match_id", "team_id"], as_index=False).sum()


def goalkeeper_match_table(player_match: pd.DataFrame, shot_events: pd.DataFrame, matches: pd.DataFrame) -> pd.DataFrame:
    """Una fila por arquero y partido jugado, con lo recibido solo si el partido es atribuible (``exclusion`` nulo); si no, el motivo y las cifras nulas."""
    played = _played(matches)
    keepers = player_match[(player_match["position"].astype("string") == KEEPER_POSITION) & (player_match["minutesplayed"].fillna(0) > 0)]
    keepers = keepers.merge(played[["season", "match_id"]], on=["season", "match_id"], how="inner")
    rows = keepers[["season", "match_id", "team_id", "player_id"]].assign(minutes=keepers["minutesplayed"].astype(float), saves_provider=keepers["saves"].astype(float))
    rows["keepers"] = rows.groupby(["season", "match_id", "team_id"])["player_id"].transform("size")
    with_shots = shot_events[shot_events["situation"].astype("string") != "shootout"][["season", "match_id"]].drop_duplicates().assign(_has=True)
    rows = rows.merge(with_shots, on=["season", "match_id"], how="left")
    has = rows.pop("_has").notna()
    rows["exclusion"] = np.select(
        [rows["keepers"] > 1, ~has, rows["minutes"] < FULL_MATCH_MINUTES], ["dos o más arqueros", "partido sin tiros en el release", "menos de 90 minutos"], default=""
    )
    rows["exclusion"] = rows["exclusion"].replace("", pd.NA).astype("string")
    rows["full_match"] = rows["exclusion"].isna()
    received = _against(shot_events, played)
    rows = rows.merge(received, on=["season", "match_id", "team_id"], how="left")
    for column in _COUNTS:
        if column != "saves_provider":
            rows[column] = rows[column].fillna(0)   # partido con tiros y sin tiros del rival al arco: 0 recibidos
        rows[column] = rows[column].where(rows["full_match"]).astype("Int64")
    return rows[list(GOALKEEPER_MATCH_COLUMNS)].sort_values(["season", "match_id", "team_id", "player_id"]).reset_index(drop=True)


def goalkeeper_season_table(player_match: pd.DataFrame, shot_events: pd.DataFrame, matches: pd.DataFrame) -> pd.DataFrame:
    """Por (temporada, arquero, equipo): partidos y minutos jugados como arquero, partidos completos atribuidos y excluidos, y lo recibido en los completos.

    ``save_pct`` = paradas / tiros al arco recibidos (con penales); ``np_save_pct`` lo mismo sin penales. Nulo si no hubo tiros al arco atribuibles."""
    per_match = goalkeeper_match_table(player_match, shot_events, matches)
    if per_match.empty:
        return pd.DataFrame(columns=list(GOALKEEPER_SEASON_COLUMNS))
    grouped = per_match.groupby(["season", "player_id", "team_id"])
    table = grouped.agg(matches=("match_id", "size"), minutes=("minutes", "sum"), full_matches=("full_match", "sum")).reset_index()
    sums = grouped[list(_COUNTS)].sum(min_count=1).reset_index()
    table = table.merge(sums, on=["season", "player_id", "team_id"], how="left")
    table["excluded_matches"] = table["matches"] - table["full_matches"]
    for column in (*_COUNTS, "minutes"):
        table[column] = table[column].round().astype("Int64")
    table["save_pct"] = (table["saves"].astype(float) / table["shots_on_target_against"].astype(float).replace(0, np.nan)).astype(float)
    table["np_save_pct"] = (table["np_saves"].astype(float) / table["np_shots_on_target_against"].astype(float).replace(0, np.nan)).astype(float)
    table[["matches", "full_matches", "excluded_matches"]] = table[["matches", "full_matches", "excluded_matches"]].astype(int)
    return table[list(GOALKEEPER_SEASON_COLUMNS)].sort_values(["season", "team_id", "player_id"]).reset_index(drop=True)
