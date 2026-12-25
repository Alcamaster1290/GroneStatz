from __future__ import annotations

import pandas as pd
import pytest

from gronestats.processing import sofascore_team_ids as ids
from gronestats.processing.sofascore_batches import BlockGuard

API = "https://api.sofascore.com/api/v1"


def _event(home_id, home, away_id, away):
    return {"homeTeam": {"id": home_id, "name": home, "shortName": home}, "awayTeam": {"id": away_id, "name": away, "shortName": away}}


class FakeTransport:
    """Responde según la URL pedida y guarda cada llamada."""

    def __init__(self, routes: dict[str, dict]):
        self.routes, self.calls = routes, []

    def __call__(self, url: str) -> dict:
        self.calls.append(url)
        return self.routes.get(url, {"error": {"code": 404, "reason": "not_found"}})


def test_discover_lista_los_torneos_de_la_categoria_de_peru():
    transport = FakeTransport({
        f"{API}/unique-tournament/406": {"uniqueTournament": {"id": 406, "name": "Liga 1", "category": {"id": 77, "name": "Peru"}}},
        f"{API}/category/77/unique-tournaments": {"groups": [{"uniqueTournaments": [{"id": 406, "name": "Liga 1", "slug": "liga-1"}, {"id": 11111, "name": "Liga 2", "slug": "liga-2"}]}]},
    })

    found = ids.discover_tournaments(BlockGuard(transport))

    assert found == [{"id": 406, "name": "Liga 1", "slug": "liga-1"}, {"id": 11111, "name": "Liga 2", "slug": "liga-2"}]


def test_discover_sin_categoria_es_un_error_claro():
    with pytest.raises(ValueError, match="categoría"):
        ids.discover_tournaments(BlockGuard(FakeTransport({})))


def test_select_seasons_elige_por_anio_en_el_nombre_o_en_year():
    seasons = [{"id": 1, "name": "Liga 2 2026", "year": "2026"}, {"id": 2, "name": "Liga 2 2024", "year": "2024"}, {"id": 3, "name": "Liga 2 2019", "year": "2019"}]

    assert ids.select_seasons(seasons, years={2024, 2026}) == {2024: 2, 2026: 1}


def test_harvest_junta_los_equipos_de_todas_las_temporadas_sin_repetir():
    transport = FakeTransport({
        f"{API}/unique-tournament/9/seasons": {"seasons": [{"id": 90, "name": "Liga 2 2025", "year": "2025"}, {"id": 91, "name": "Liga 2 2026", "year": "2026"}]},
        f"{API}/unique-tournament/9/season/90/events/last/0": {"events": [_event(1, "Cantolao", 2, "Pirata FC")], "hasNextPage": False},
        f"{API}/unique-tournament/9/season/91/events/last/0": {"events": [_event(1, "Cantolao", 3, "Santos")], "hasNextPage": False},
    })

    frame = ids.harvest_teams(BlockGuard(transport), "liga-2", 9, years={2025, 2026})

    assert sorted(frame["team_id"]) == [1, 1, 2, 3]
    assert set(frame.columns) == {"liga", "season", "team_id", "name", "short_name"}


def test_harvest_un_bloqueo_corta_y_no_deja_datos_a_medias():
    def blocked(url):
        return {"error": {"code": 403, "reason": "challenge"}}

    with pytest.raises(ids.ScrapeBlocked):
        ids.harvest_teams(BlockGuard(blocked), "liga-2", 9, years={2025})


def test_match_clubs_exacto_se_asigna_y_parecido_solo_se_propone():
    clubs = pd.DataFrame({"club_key": ["academia-cantolao", "carlos-stein", "ada-jaen", "club-sin-par"], "name": ["Academia Cantolao", "Carlos Stein", "ADA Jaén", "Club Inventado"]})
    teams = pd.DataFrame({
        "liga": ["liga-2"] * 3, "season": [2025] * 3, "team_id": [245083, 335037, 55],
        "name": ["Academia Cantolao", "Stein", "ADA Jaen"], "short_name": ["Cantolao", "Stein", "ADA Jaen"],
    })

    confirmed, review, unmatched_clubs, unmatched_teams = ids.match_clubs(clubs, teams)

    assert dict(zip(confirmed["club_key"], confirmed["team_id"])) == {"academia-cantolao": 245083, "ada-jaen": 55}   # ADA Jaén == ADA Jaen sin tilde
    assert review["club_key"].tolist() == ["carlos-stein"] and review["team_id"].tolist() == [335037]            # «Stein» solo se parece a «Carlos Stein»
    assert unmatched_clubs == ["club-sin-par"]
    assert unmatched_teams == []


def test_match_clubs_no_asigna_un_id_a_dos_clubes_distintos():
    clubs = pd.DataFrame({"club_key": ["a", "b"], "name": ["Deportivo Municipal", "Municipal"]})
    teams = pd.DataFrame({"liga": ["liga-2"], "season": [2025], "team_id": [7], "name": ["Deportivo Municipal"], "short_name": ["Municipal"]})

    confirmed, review, _, _ = ids.match_clubs(clubs, teams)

    assert len(confirmed) == 1 and confirmed["team_id"].tolist() == [7]
    assert "b" not in set(confirmed["club_key"])


def test_dry_run_no_hace_ninguna_llamada(tmp_path, capsys):
    calls = []
    code = ids.main(["--dry-run", "--tournament", "liga-2=9", "--out-dir", str(tmp_path)], transport=lambda url: calls.append(url) or {})

    assert code == 0 and calls == []
    assert "unique-tournament/9/seasons" in capsys.readouterr().out
    assert list(tmp_path.iterdir()) == []


def test_main_con_torneos_escribe_ids_revision_y_crudo(tmp_path):
    transport = FakeTransport({
        f"{API}/unique-tournament/9/seasons": {"seasons": [{"id": 90, "name": "Liga 2 2025", "year": "2025"}]},
        f"{API}/unique-tournament/9/season/90/events/last/0": {"events": [_event(1, "Academia Cantolao", 2, "Pirata FC")], "hasNextPage": False},
    })
    comp = tmp_path / "comp"
    comp.mkdir()
    pd.DataFrame({"club_key": ["academia-cantolao", "pirata-fc"], "name": ["Academia Cantolao", "Pirata FC"], "color": ["#000", "#111"]}).to_parquet(comp / "teams.parquet")
    pd.DataFrame({"liga": ["liga-2", "liga-2"], "club_key": ["academia-cantolao", "pirata-fc"]}).to_parquet(comp / "group_teams.parquet")

    code = ids.main(["--tournament", "liga-2=9", "--years", "2025", "--competitions-dir", str(comp), "--out-dir", str(tmp_path / "out")], transport=transport)

    out = tmp_path / "out"
    assert code == 0
    assert pd.read_csv(out / "sofascore_team_ids.csv")[["club_key", "team_id"]].to_dict("records") == [{"club_key": "academia-cantolao", "team_id": 1}, {"club_key": "pirata-fc", "team_id": 2}]
    assert (out / "sofascore_team_ids_por_revisar.csv").exists()
    assert (out / "sofascore_teams_raw.csv").exists()


def test_main_offline_reconstruye_el_cruce_desde_el_crudo_sin_red(tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    pd.DataFrame({"liga": ["liga-2"], "season": [2025], "team_id": [1], "name": ["Academia Cantolao"], "short_name": ["Cantolao"]}).to_csv(out / "sofascore_teams_raw.csv", index=False)
    comp = tmp_path / "comp"
    comp.mkdir()
    pd.DataFrame({"club_key": ["academia-cantolao"], "name": ["Academia Cantolao"], "color": ["#000"]}).to_parquet(comp / "teams.parquet")
    pd.DataFrame({"liga": ["liga-2"], "club_key": ["academia-cantolao"]}).to_parquet(comp / "group_teams.parquet")
    calls = []

    code = ids.main(["--offline", "--competitions-dir", str(comp), "--out-dir", str(out)], transport=lambda url: calls.append(url) or {})

    assert code == 0 and calls == []
    assert pd.read_csv(out / "sofascore_team_ids.csv")["team_id"].tolist() == [1]
