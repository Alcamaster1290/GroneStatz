"""Sede de los partidos: corrige las que el cargador de datos puso con el estadio del equipo visitante.

Cuando SofaScore no trae la sede de un partido, ``data_loader_unprep.fetch_matches`` la completaba con la sede por defecto del local y, si el local tampoco la tenía (Moquegua, FC Cajamarca y
Juan Pablo II en 2026), con la del **visitante**, que nunca es la sede de un partido de local. Resultado: un «local» jugando en el estadio del rival, con su altitud. El cargador ya no
hace ese respaldo, pero el maestro de las temporadas ya descargadas lo conserva, así que aquí se detectan esos partidos y se corrigen con una tabla explícita (``correcciones_sede.csv``).

- **Sospechoso**: la sede del partido no es una de las habituales del local y sí una de las habituales del visitante. La sede habitual de un club en una temporada es cada estadio que
  reúne ``HABITUAL_SHARE`` o más de sus partidos de local.
- **Corrección**: la sede habitual del local (la más frecuente), salvo los cruces que se declaren sin dato porque el local no puede jugar en casa (Juan Pablo II frente a los tres
  grandes): ahí la sede real puede ser otra y se deja vacía en vez de adivinarla.
"""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

import pandas as pd

HABITUAL_SHARE = 0.3  # parte mínima de los partidos de local para que un estadio sea «habitual» de un club
CORRECTION_COLUMNS = ["season", "match_id", "home", "away", "estadio_fuente", "ciudad_fuente", "estadio", "ciudad", "regla"]
RULE_HABITUAL = "sede habitual del local"
RULE_UNKNOWN = "sin dato: el local no juega en casa con ese rival"


def _venue(frame: pd.DataFrame) -> pd.Series:
    return frame["estadio"].fillna("").astype(str) + "|" + frame["ciudad"].fillna("").astype(str)


def habitual_venues(matches: pd.DataFrame) -> dict[tuple[int, int], list[str]]:
    """Por (temporada, club): sus estadios habituales de local («estadio|ciudad»), del más al menos frecuente."""
    frame = matches[matches["estadio"].notna()].assign(sede=lambda f: _venue(f))
    result: dict[tuple[int, int], list[str]] = {}
    for (season, team), games in frame.groupby(["season", "home_id"]):
        counts = games["sede"].value_counts()
        result[(int(season), int(team))] = [venue for venue, count in counts.items() if count / counts.sum() >= HABITUAL_SHARE]
    return result


def suspect_matches(matches: pd.DataFrame) -> pd.DataFrame:
    """Partidos con la sede de un club visitante que no es una sede habitual del local (y el local tiene alguna)."""
    habitual = habitual_venues(matches)
    frame = matches[matches["estadio"].notna()].assign(sede=lambda f: _venue(f))
    keep = []
    for row in frame.itertuples():
        own, rival = habitual.get((int(row.season), int(row.home_id)), []), habitual.get((int(row.season), int(row.away_id)), [])
        keep.append(bool(own) and row.sede not in own and row.sede in rival)
    return frame[keep]


def correction_rows(matches: pd.DataFrame, unknown_pairs: Iterable[tuple[int, int]] = ()) -> pd.DataFrame:
    """La tabla de correcciones de los partidos sospechosos. ``unknown_pairs`` son pares (local, visitante) cuya sede se deja sin dato."""
    unknown = {(int(home), int(away)) for home, away in unknown_pairs}
    habitual = habitual_venues(matches)
    rows = []
    for row in suspect_matches(matches).itertuples():
        if (int(row.home_id), int(row.away_id)) in unknown:
            estadio, ciudad, rule = None, None, RULE_UNKNOWN
        else:
            estadio, ciudad = habitual[(int(row.season), int(row.home_id))][0].split("|", 1)
            rule = RULE_HABITUAL
        rows.append(
            {
                "season": int(row.season), "match_id": int(row.match_id), "home": getattr(row, "home", row.home_id), "away": getattr(row, "away", row.away_id),
                "estadio_fuente": row.estadio, "ciudad_fuente": row.ciudad, "estadio": estadio or None, "ciudad": ciudad or None, "regla": rule,
            }
        )
    return pd.DataFrame(rows, columns=CORRECTION_COLUMNS).sort_values(["season", "match_id"]).reset_index(drop=True)


def load_corrections(path: Path) -> pd.DataFrame:
    """La tabla de correcciones; sin archivo, vacía."""
    if not Path(path).exists():
        return pd.DataFrame(columns=CORRECTION_COLUMNS)
    return pd.read_csv(path, encoding="utf-8-sig")


def apply_corrections(matches: pd.DataFrame, corrections: pd.DataFrame) -> pd.DataFrame:
    """Copia de ``matches`` con la sede de cada partido de la tabla reemplazada (vacía si la corrección es «sin dato»). Un partido que no está en ``matches`` se ignora."""
    if corrections.empty:
        return matches
    fixed = matches.copy()
    wanted = corrections.drop_duplicates("match_id").set_index("match_id")
    rows = fixed["match_id"].isin(wanted.index)
    for column in ("estadio", "ciudad"):
        fixed[column] = fixed[column].astype("string")
        fixed.loc[rows, column] = fixed.loc[rows, "match_id"].map(wanted[column].astype("string"))
    return fixed
