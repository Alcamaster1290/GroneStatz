from __future__ import annotations

import csv
from pathlib import Path

import pandas as pd
import pytest

from gronestats.data_layout import repository_root
from gronestats.web_bundle.competitions_schema import DEFAULT_SEASONS, LIGAS, OPTIONAL_SOURCE_COLUMNS, SOURCE_COLUMNS
from tests.fixtures.competitions_inputs import L2_MATCHES, L3_MATCHES, PENALTY_SEASON, SEASON, make_competition_inputs

NAMES = ("matches", "goals", "lineups", "cards", "coaches")


def _curated(root: Path, liga: str, season: int) -> Path:
    return root / LIGAS[liga] / str(season) / "dechalaca" / "curated"


def _missing_columns(directory: Path) -> dict[str, list[str]]:
    out = {}
    for name in NAMES:
        columns = set(pd.read_parquet(directory / f"{name}.parquet").columns)
        missing = [c for c in SOURCE_COLUMNS[name] if c not in columns]
        if missing:
            out[name] = missing
    return out


def test_el_fixture_cumple_el_contrato_de_origen(tmp_path: Path) -> None:
    inputs = make_competition_inputs(tmp_path)

    for liga in ("liga-2", "liga-3"):
        assert _missing_columns(_curated(inputs.data_root, liga, SEASON)) == {}, liga
    assert len(pd.read_parquet(_curated(inputs.data_root, "liga-2", SEASON) / "matches.parquet")) == L2_MATCHES
    assert len(pd.read_parquet(_curated(inputs.data_root, "liga-3", SEASON) / "matches.parquet")) == L3_MATCHES
    for name in ("competiciones_estructura", "competiciones_partidos", "competiciones_ajustes_tabla", "competiciones_huecos", "dechalaca_alias_clubes"):
        assert (inputs.support_dir / f"{name}.csv").exists(), name


def test_el_fixture_trae_los_casos_dificiles_del_diseno(tmp_path: Path) -> None:
    inputs = make_competition_inputs(tmp_path)
    curated = _curated(inputs.data_root, "liga-2", SEASON)
    matches, goals = pd.read_parquet(curated / "matches.parquet"), pd.read_parquet(curated / "goals.parquet")
    lineups, cards = pd.read_parquet(curated / "lineups.parquet"), pd.read_parquet(curated / "cards.parquet")

    assert matches["walkover"].sum() == 1                                                           # un partido de oficio
    sheetless = set(matches["match_uid"]) - set(lineups["match_uid"])
    assert len(sheetless) == 2                                                                      # el de oficio y uno sin hoja
    assert (goals["equipo"] != goals["equipo_jugador"]).sum() == 1 and goals.loc[goals["es_autogol"], "equipo_jugador"].item() == "Gamma FC"
    assert goals["minuto"].dtype == "float64" and goals["minuto"].isna().sum() == 1                  # minuto float y con un vacío
    assert (cards["tipo"] == "roja").sum() == 1
    alfa = matches[(matches["local"] == "Alfa FC") | (matches["visitante"] == "Alfa FC")].sort_values("fecha_iso")
    coaches = [(r.dt_local_key if r.local == "Alfa FC" else r.dt_visitante_key) for r in alfa.itertuples()]
    assert coaches == ["juan perez"] * 3 + ["ana soto"] * 2 + ["juan perez"] * 3                      # un técnico que vuelve: dos tramos
    quality = pd.read_csv(curated / "quality_report.csv", encoding="utf-8-sig")
    assert (quality["severity"] == "error").sum() == 1 and (quality["severity"] == "warn").sum() == 1

    structure = list(csv.DictReader((inputs.support_dir / "competiciones_estructura.csv").open(encoding="utf-8")))
    assert {"Eta"} == {r["club"] for r in structure if r["club"].startswith("Eta")}                  # se resuelve con el alias
    assert sum(1 for r in structure if r["liga"] == "liga-2" and r["grupo"] == "Grupo 1") == 4        # Delta FC está en el grupo aunque no jugó


def _penalty_problems(directory: Path) -> list[str]:
    """Lo que incumple el curado en las columnas opcionales de penales, si las trae: enteros, juntas o ambas nulas, no negativas y nunca iguales. Sin ellas, nada (son opcionales)."""
    matches = pd.read_parquet(directory / "matches.parquet")
    home_name, away_name = OPTIONAL_SOURCE_COLUMNS["matches"]
    present = [name for name in (home_name, away_name) if name in matches.columns]
    if not present:
        return []
    if len(present) == 1:
        return [f"solo trae {present[0]}: las dos columnas van juntas"]
    problems = []
    if not all(pd.api.types.is_integer_dtype(matches[name]) for name in present):
        problems.append("los penales deben ser enteros anulables (Int64)")
    home, away = matches[home_name], matches[away_name]
    if (home.isna() != away.isna()).any():
        problems.append("hay partidos con la tanda de un solo lado")
    if ((home < 0) | (away < 0)).any():
        problems.append("hay penales negativos")
    if (home == away).fillna(False).any():
        problems.append("hay tandas empatadas")
    return problems


def test_el_fixture_sin_reprocesar_no_trae_las_columnas_opcionales_y_cumple_el_contrato(tmp_path: Path) -> None:
    inputs = make_competition_inputs(tmp_path)
    for liga in ("liga-2", "liga-3"):
        columns = set(pd.read_parquet(_curated(inputs.data_root, liga, SEASON) / "matches.parquet").columns)
        assert not set(OPTIONAL_SOURCE_COLUMNS["matches"]) & columns
        assert _penalty_problems(_curated(inputs.data_root, liga, SEASON)) == []


def test_el_fixture_con_tanda_trae_las_columnas_opcionales_bien_formadas(tmp_path: Path) -> None:
    inputs = make_competition_inputs(tmp_path, penalties=True)
    directory = _curated(inputs.data_root, "liga-2", PENALTY_SEASON)
    matches = pd.read_parquet(directory / "matches.parquet")

    assert _missing_columns(directory) == {} and _penalty_problems(directory) == []
    assert list(OPTIONAL_SOURCE_COLUMNS["matches"]) == [c for c in matches.columns if c.startswith("penales")]
    assert int(matches["penales_local"].notna().sum()) == 2           # dos partidos con tanda: la vuelta de la serie y la final a partido único


def test_un_curado_con_la_tanda_a_medias_o_empatada_incumple_el_contrato_opcional(tmp_path: Path) -> None:
    inputs = make_competition_inputs(tmp_path, penalties=True)
    directory = _curated(inputs.data_root, "liga-2", PENALTY_SEASON)
    matches = pd.read_parquet(directory / "matches.parquet")
    broken = {
        "a medias": matches.assign(penales_visitante=pd.array([pd.NA] * len(matches), dtype="Int64")),
        "empatada": matches.assign(penales_visitante=matches["penales_local"]),
        "negativa": matches.assign(penales_local=matches["penales_local"].where(matches["penales_local"].isna(), -1)),
        "una sola columna": matches.drop(columns="penales_visitante"),
    }
    for label, frame in broken.items():
        frame.to_parquet(directory / "matches.parquet", index=False)
        assert _penalty_problems(directory), label


@pytest.mark.skipif(not (repository_root() / "gronestats" / "data" / "Liga 2 Peru").exists(), reason="no hay datos de dechalaca en esta máquina")
def test_los_curated_reales_cumplen_el_contrato_de_origen() -> None:
    root = repository_root() / "gronestats" / "data"
    checked = 0
    for liga, seasons in DEFAULT_SEASONS.items():
        for season in seasons:
            directory = _curated(root, liga, season)
            if directory.exists():
                assert _missing_columns(directory) == {}, f"{liga} {season}: el scraper cambió el esquema de curated"
                assert _penalty_problems(directory) == [], f"{liga} {season}: las columnas opcionales de penales del curado no cumplen el contrato"
                checked += 1
    assert checked >= 1
