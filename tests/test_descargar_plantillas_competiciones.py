"""Qué pide `scripts/descargar_plantillas_competiciones.py` (sin red: la descarga misma la lanza Alvaro con su Chrome)."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pandas as pd
import pytest

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "scripts" / "descargar_plantillas_competiciones.py"


def _load():
    spec = importlib.util.spec_from_file_location("descargar_plantillas_competiciones", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


script = _load()


def _bundle(tmp_path: Path) -> Path:
    pd.DataFrame({"club_key": ["alfa-fc", "beta-fc", "gamma-fc", "delta-fc", "epsilon-b"], "team_id": [10, 20, None, 40, 50]}).astype({"team_id": "Int64"}).to_parquet(tmp_path / "teams.parquet")
    pd.DataFrame([
        {"liga": "liga-2", "season": 2026, "home_key": "alfa-fc", "away_key": "beta-fc"},
        {"liga": "liga-2", "season": 2026, "home_key": "gamma-fc", "away_key": "alfa-fc"},      # gamma no tiene id de equipo
        {"liga": "liga-3", "season": 2026, "home_key": "delta-fc", "away_key": "epsilon-b"},
        {"liga": "liga-3", "season": 2025, "home_key": "zeta-fc", "away_key": "delta-fc"},      # otra temporada: no cuenta
    ]).to_parquet(tmp_path / "matches.parquet")
    return tmp_path


def test_only_the_clubs_that_played_the_season_in_each_league_are_asked_for(tmp_path: Path) -> None:
    clubs, missing = script.clubs_of(_bundle(tmp_path), ["liga-2", "liga-3"], 2026)
    assert clubs == [("liga-2", "alfa-fc", 10), ("liga-2", "beta-fc", 20), ("liga-3", "delta-fc", 40), ("liga-3", "epsilon-b", 50)]
    assert missing == [("liga-2", "gamma-fc")]   # sin id de equipo no se puede pedir, y se avisa
    only_liga_3, _ = script.clubs_of(tmp_path, ["liga-3"], 2026)
    assert [club for _, club, _ in only_liga_3] == ["delta-fc", "epsilon-b"]


def test_a_club_with_a_file_is_not_asked_for_again_unless_forced(tmp_path: Path) -> None:
    clubs = [("liga-2", "alfa-fc", 10), ("liga-2", "beta-fc", 20)]
    out = tmp_path / "plantillas"
    out.mkdir()
    (out / "alfa-fc.json").write_text("{}", encoding="utf-8")   # también un 404 guardado: SofaScore no tiene esa plantilla
    assert script.pending(clubs, out) == [("liga-2", "beta-fc", 20)]
    assert script.pending(clubs, out, force=True) == clubs
    assert script.pending(clubs, tmp_path / "no-existe") == clubs


def test_the_dry_run_prints_the_calls_and_neither_opens_the_browser_nor_writes_anything(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (tmp_path / "bundle").mkdir()
    bundle = _bundle(tmp_path / "bundle")
    out = tmp_path / "plantillas"
    sys.modules.pop("gronestats.processing.sofascore_session", None)
    assert script.main(["--bundle", str(bundle), "--out", str(out), "--dry-run"]) == 0
    printed = capsys.readouterr().out
    assert "4 con id" in printed and "por pedir: 4" in printed and "sin id de equipo, no se pide: liga-2 gamma-fc" in printed
    assert "GET https://api.sofascore.com/api/v1/team/10/players" in printed
    printed.encode("cp1252")   # la consola de Windows de Alvaro no escribe flechas ni otros signos fuera de cp1252 (una «→» ya cortó una descarga)
    assert not out.exists() and "gronestats.processing.sofascore_session" not in sys.modules
