from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from gronestats.scrapers.dechalaca.build_parquets import build_parquets


def _write_staging(staging: Path) -> None:
    staging.mkdir(parents=True, exist_ok=True)
    rec = {
        "match_id": "alianza-lima-b-boys-b", "fase": "fase-regional",
        "url": "u", "local": "Alianza Lima B", "visitante": "Boys B",
        "goles_local": 3, "goles_visitante": 0, "static_goals": [],
        "meta": {"fecha": "2025-05-10", "arbitro": "Juan Pérez", "estadio": "Estadio X",
                 "dt_local": "DT A", "dt_visitante": "DT B"},
        "goals": [{"equipo": "Alianza Lima B", "jugador": "Braidy Paz", "minuto": 75}],
        "lineups": [{"equipo": "Alianza Lima B", "jugador": "Braidy Paz", "dorsal": 10,
                     "posicion": None, "es_titular": True, "min_entra": None,
                     "min_sale": 87, "nota": 7.5}],
        "cards": [{"equipo": "Boys B", "jugador": "B3", "tipo": "amarilla", "minuto": 60}],
    }
    (staging / "alianza-lima-b-boys-b.json").write_text(
        json.dumps(rec, ensure_ascii=False), encoding="utf-8"
    )


def test_build_parquets_genera_los_cuatro_archivos(tmp_path: Path) -> None:
    staging = tmp_path / "staging"
    curated = tmp_path / "curated"
    _write_staging(staging)

    build_parquets(staging_dir=staging, curated_dir=curated)

    for name in ("matches", "goals", "lineups", "cards"):
        assert (curated / f"{name}.parquet").exists(), name

    matches = pd.read_parquet(curated / "matches.parquet")
    assert matches.loc[0, "arbitro"] == "Juan Pérez"
    assert matches.loc[0, "goles_local"] == 3

    goals = pd.read_parquet(curated / "goals.parquet")
    assert goals.loc[0, "jugador"] == "Braidy Paz"

    lineups = pd.read_parquet(curated / "lineups.parquet")
    assert lineups.loc[0, "nota"] == 7.5
    assert lineups.loc[0, "min_sale"] == 87

    cards = pd.read_parquet(curated / "cards.parquet")
    assert cards.loc[0, "tipo"] == "amarilla"


def test_build_parquets_maneja_staging_vacio(tmp_path: Path) -> None:
    staging = tmp_path / "staging"
    staging.mkdir()
    curated = tmp_path / "curated"
    build_parquets(staging_dir=staging, curated_dir=curated)
    # con staging vacío, igual crea los 4 parquets (vacíos) sin crashear
    for name in ("matches", "goals", "lineups", "cards"):
        assert (curated / f"{name}.parquet").exists(), name
    assert len(pd.read_parquet(curated / "matches.parquet")) == 0
