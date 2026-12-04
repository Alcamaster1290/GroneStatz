"""Descargador de escudos: todo sin red; el transporte de SofaScore se simula."""

from __future__ import annotations

import csv
from pathlib import Path

import pandas as pd
import pytest

from gronestats.processing.sofascore_batches import BlockGuard, Ledger
from gronestats.processing.sofascore_session import api_path
from gronestats.processing.sofascore_team_crests import (
    LEDGER_MODE,
    REGISTRY_COLUMNS,
    collect_clubs,
    crest_url,
    download_crests,
    load_manual_ids,
    main,
    make_crest_processor,
    pending_crests,
    registry_frame,
)

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
JPG = b"\xff\xd8\xff\xe0" + b"\x00" * 32
WEBP = b"RIFF" + b"\x00" * 4 + b"WEBP" + b"\x00" * 16
HTML = b"<html><body>Just a moment...</body></html>"


def _liga1_teams() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "team_id": [2311, 2302, 252245, 245083],
            "name": ["Alianza Lima", "Sporting Cristal", "Carlos A. Mannucci", "AD Cantolao"],
            "full_name": ["Alianza Lima", "Sporting Cristal", "Carlos A. Mannucci", "AD Cantolao"],
        }
    )


def _competition_teams() -> tuple[pd.DataFrame, pd.DataFrame]:
    teams = pd.DataFrame(
        {
            "club_key": ["carlos-a-mannucci", "mannucci-alias", "ada-jaen", "alianza-lima-b", "academia-cantolao"],
            "name": ["Carlos A. Mannucci", "Mannucci", "ADA Jaén", "Alianza Lima B", "Academia Cantolao"],
        }
    )
    groups = pd.DataFrame(
        {
            "liga": ["liga-2", "liga-2", "liga-2", "liga-3", "liga-2", "liga-3", "liga-2"],
            "season": [2025, 2026, 2026, 2026, 2024, 2025, 2024],
            "club_key": ["carlos-a-mannucci", "carlos-a-mannucci", "ada-jaen", "alianza-lima-b", "mannucci-alias", "ada-jaen", "academia-cantolao"],
        }
    )
    return teams, groups


def _fake_guard(responses: dict[str, dict]) -> tuple[BlockGuard, list[str]]:
    requested: list[str] = []

    def transport(url: str) -> dict:
        requested.append(url)
        return responses.get(url, {"error": {"code": 404, "reason": "http_404"}})

    return BlockGuard(transport), requested


# --- URL: el mismo patrón y la misma ruta que las fotos de jugadores -------------------------------------------------


def test_crest_url_follows_the_player_image_pattern_and_the_session_strips_the_host() -> None:
    assert crest_url(2302) == "https://api.sofascore.com/api/v1/team/2302/image"
    # sofascore_session pide solo la ruta desde www.sofascore.com (api.sofascore.com directo da 403)
    assert api_path(crest_url(2302)) == "/api/v1/team/2302/image"


# --- Clubes e ids ----------------------------------------------------------------------------------------------------


def test_collect_clubs_takes_liga1_ids_from_the_bundle_and_maps_lower_leagues_only_by_exact_name() -> None:
    teams, groups = _competition_teams()
    clubs = collect_clubs(_liga1_teams(), teams, groups, aliases={"mannucci": 252245})
    rows = {(row.liga, row.club_key): row for row in clubs.itertuples(index=False)}

    assert rows[("liga-1", "2311")].team_id == 2311
    assert rows[("liga-1", "2311")].fuente == "bundle Liga 1"
    # Liga 2: mismo nombre que el bundle de Liga 1 -> mismo id; o por la tabla de alias revisada a mano
    assert rows[("liga-2", "carlos-a-mannucci")].team_id == 252245
    assert rows[("liga-2", "mannucci-alias")].team_id == 252245
    assert rows[("liga-2", "mannucci-alias")].fuente == "alias"
    # nunca se adivina: un filial no es el club principal, ni un nombre parecido es el mismo club
    assert pd.isna(rows[("liga-3", "alianza-lima-b")].team_id)
    assert pd.isna(rows[("liga-2", "academia-cantolao")].team_id)
    assert pd.isna(rows[("liga-2", "ada-jaen")].team_id)
    # un club que juega dos ligas aparece una vez por liga, no una vez por temporada
    assert sorted(clubs.loc[clubs["club_key"] == "ada-jaen", "liga"]) == ["liga-2", "liga-3"]
    assert len(clubs) == 4 + 4 + 2  # 4 de Liga 1, 4 de Liga 2 y 2 de Liga 3 (ada-jaen en las dos)
    assert list(clubs.columns) == ["liga", "club_key", "club", "team_id", "fuente"]


def test_manual_ids_win_over_everything_and_are_marked_as_manual(tmp_path: Path) -> None:
    manual = tmp_path / "ids.csv"
    manual.write_text("club_key,team_id,nota\nada-jaen,999001,visto en la web\nacademia-cantolao,245083,\nsin-id,,\n", encoding="utf-8")
    ids = load_manual_ids(manual)
    assert ids == {"ada-jaen": 999001, "academia-cantolao": 245083}
    assert load_manual_ids(tmp_path / "no-existe.csv") == {}

    teams, groups = _competition_teams()
    clubs = collect_clubs(_liga1_teams(), teams, groups, aliases={}, manual_ids=ids)
    ada = clubs[clubs["club_key"] == "ada-jaen"]
    assert set(ada["team_id"]) == {999001}
    assert set(ada["fuente"]) == {"manual"}


# --- Pendientes (reanudable) -----------------------------------------------------------------------------------------


def test_pending_crests_skips_existing_files_settled_ledger_entries_missing_ids_and_repeats(tmp_path: Path) -> None:
    images = tmp_path / "teams"
    images.mkdir()
    (images / "10.png").write_bytes(PNG)
    (images / "leeme.txt").write_text("no es un escudo", encoding="utf-8")
    ledger = Ledger(tmp_path / "ledger.jsonl")
    ledger.append(mode=LEDGER_MODE, match_id=11, status="ok")
    ledger.append(mode=LEDGER_MODE, match_id=12, status="vacio")
    ledger.append(mode=LEDGER_MODE, match_id=13, status="error")
    ledger.append(mode="player_images", match_id=14, status="vacio")  # otro modo no cuenta

    ids = [10, 11, 12, 13, 14, 14, None, 15]
    assert pending_crests(ids, images, ledger) == [13, 14, 15]
    assert pending_crests(ids, images, ledger, retry_empty=True) == [12, 13, 14, 15]
    assert pending_crests(ids, tmp_path / "no-existe", Ledger(tmp_path / "otro.jsonl")) == [10, 11, 12, 13, 14, 15]


# --- Procesador: valida PNG, distingue 404 de bloqueo, escritura atómica ----------------------------------------------


def test_crest_processor_saves_only_png_and_tells_missing_from_blocked(tmp_path: Path) -> None:
    images = tmp_path / "teams"
    guard, requested = _fake_guard(
        {
            "u/1": {"content_type": "image/png", "data": PNG},
            "u/2": {"error": {"code": 404, "reason": "http_404"}},
        }
    )
    process = make_crest_processor(url_for=lambda team_id: f"u/{team_id}", guard=guard, images_dir=images)

    assert process(1)["status"] == "ok"
    assert (images / "1.png").read_bytes() == PNG
    assert process(2)["status"] == "vacio"
    assert requested == ["u/1", "u/2"]
    assert sorted(path.name for path in images.iterdir()) == ["1.png"]  # sin temporales .part


def test_crest_processor_rejects_error_pages_and_non_png_images(tmp_path: Path) -> None:
    images = tmp_path / "teams"
    guard, _ = _fake_guard(
        {
            "u/1": {"content_type": "image/png", "data": HTML},  # el desafío con content-type de imagen
            "u/2": {"content_type": "image/jpeg", "data": JPG},
            "u/3": {"content_type": "image/png", "data": None},
        }
    )
    process = make_crest_processor(url_for=lambda team_id: f"u/{team_id}", guard=guard, images_dir=images)
    for team_id in (1, 2, 3):
        result = process(team_id)
        assert result["status"] == "error", result
    assert "jpg" in process(2)["note"]
    assert not images.exists() or not any(images.iterdir())


def test_crest_processor_marks_a_403_as_blocked_and_writes_nothing(tmp_path: Path) -> None:
    images = tmp_path / "teams"
    guard, _ = _fake_guard({"u/1": {"error": {"code": 403, "reason": "http_403"}}})
    process = make_crest_processor(url_for=lambda team_id: f"u/{team_id}", guard=guard, images_dir=images)
    assert process(1)["status"] == "bloqueado"
    assert guard.tripped
    assert not images.exists() or not any(images.iterdir())


# --- Registro CSV ------------------------------------------------------------------------------------------------------


def test_registry_has_one_row_per_club_with_its_path_and_state(tmp_path: Path) -> None:
    images = tmp_path / "teams"
    images.mkdir()
    (images / "1.png").write_bytes(PNG)
    ledger = Ledger(tmp_path / "ledger.jsonl")
    ledger.append(mode=LEDGER_MODE, match_id=2, status="vacio")
    ledger.append(mode=LEDGER_MODE, match_id=3, status="error", note="la respuesta no es PNG")
    ledger.append(mode=LEDGER_MODE, match_id=4, status="bloqueado")
    clubs = pd.DataFrame(
        {
            "liga": ["liga-1", "liga-2", "liga-2", "liga-3", "liga-3", "liga-3", "liga-2"],
            "club_key": ["a", "b", "c", "d", "e", "f", "a2"],
            "club": ["A", "B", "C", "D", "E", "F", "A en Liga 2"],
            "team_id": pd.array([1, 2, 3, 4, 5, None, 1], dtype="Int64"),
            "fuente": ["bundle Liga 1", "alias", "alias", "alias", "alias", "", "bundle Liga 1"],
        }
    )
    frame = registry_frame(clubs, images, ledger, relative_to=tmp_path)  # la ruta del archivo, relativa a la carpeta del registro
    assert list(frame.columns) == REGISTRY_COLUMNS
    states = dict(zip(frame["club_key"], frame["estado"]))
    assert states == {"a": "ok", "a2": "ok", "b": "404", "c": "error", "d": "bloqueado", "e": "pendiente", "f": "sin id"}
    paths = dict(zip(frame["club_key"], frame["archivo"]))
    assert paths["a"] == "teams/1.png" and paths["a2"] == "teams/1.png"
    assert paths["b"] == "" and paths["f"] == ""
    assert frame.loc[frame["club_key"] == "c", "nota"].item() == "la respuesta no es PNG"


# --- Descarga completa con transporte simulado: pausas, reanudación, CSV -----------------------------------------------


def test_download_crests_pauses_between_batches_resumes_and_writes_the_registry(tmp_path: Path) -> None:
    images = tmp_path / "images" / "teams"
    ledger = Ledger(tmp_path / "images" / "scrape_ledger.jsonl")
    registry = tmp_path / "images" / "teams_escudos.csv"
    clubs = pd.DataFrame(
        {
            "liga": ["liga-1", "liga-1", "liga-2", "liga-2", "liga-3"],
            "club_key": ["1", "2", "x", "y", "z"],
            "club": ["Uno", "Dos", "Uno en Liga 2", "Equis", "Zeta"],
            "team_id": pd.array([1, 2, 1, 3, None], dtype="Int64"),
            "fuente": ["bundle Liga 1", "bundle Liga 1", "bundle Liga 1", "alias", ""],
        }
    )
    calls: list[str] = []
    sleeps: list[float] = []

    def transport(url: str) -> dict:
        calls.append(url)
        if url.endswith("/3/image"):
            return {"error": {"code": 404, "reason": "http_404"}}
        return {"content_type": "image/png", "data": PNG}

    summary = download_crests(clubs, images_dir=images, ledger=ledger, registry_path=registry, transport=transport, batch_size=2, pause_seconds=7, sleep=sleeps.append, log=lambda _: None)
    assert calls == [crest_url(1), crest_url(2), crest_url(3)]  # el id 1 se pide una vez aunque esté en dos ligas
    assert sleeps == [7]  # pausa entre tandas, no después de la última
    assert summary["stop_reason"] is None
    assert sorted(path.name for path in images.iterdir()) == ["1.png", "2.png"]

    with registry.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert [row["estado"] for row in rows] == ["ok", "ok", "ok", "404", "sin id"]
    assert rows[0]["team_id"] == "1" and rows[0]["archivo"] == "teams/1.png"

    calls.clear()
    again = download_crests(clubs, images_dir=images, ledger=ledger, registry_path=registry, transport=transport, batch_size=2, pause_seconds=7, sleep=sleeps.append, log=lambda _: None)
    assert calls == []  # reanudable: lo bajado y los 404 no se vuelven a pedir
    assert again["processed"] == 0


def test_download_crests_stops_at_the_first_block_and_still_writes_the_registry(tmp_path: Path) -> None:
    images = tmp_path / "teams"
    registry = tmp_path / "escudos.csv"
    clubs = pd.DataFrame(
        {"liga": ["liga-1"] * 3, "club_key": ["1", "2", "3"], "club": ["A", "B", "C"], "team_id": pd.array([1, 2, 3], dtype="Int64"), "fuente": ["bundle Liga 1"] * 3}
    )
    calls: list[str] = []

    def transport(url: str) -> dict:
        calls.append(url)
        if url.endswith("/2/image"):
            return {"error": {"code": 403, "reason": "http_403"}}
        return {"content_type": "image/png", "data": PNG}

    summary = download_crests(clubs, images_dir=images, ledger=Ledger(tmp_path / "l.jsonl"), registry_path=registry, transport=transport, batch_size=10, pause_seconds=0, sleep=lambda _: None, log=lambda _: None)
    assert calls == [crest_url(1), crest_url(2)]  # tras el 403 no se hace ninguna llamada más
    assert summary["stop_reason"].startswith("bloqueo")
    states = list(pd.read_csv(registry, dtype=str, keep_default_na=False)["estado"])
    assert states == ["ok", "bloqueado", "pendiente"]


# --- CLI: --dry-run no toca la red ni escribe nada ----------------------------------------------------------------------


def _forbid_network(monkeypatch: pytest.MonkeyPatch) -> None:
    """Cualquier llamada a la sesión del navegador (abrirlo o pedir algo) hace fallar la prueba."""
    from gronestats.processing import sofascore_session

    def forbidden(*_args, **_kwargs):
        raise AssertionError("--dry-run no debe tocar la red")

    for name in ("get_image", "get_json", "_warm_up", "_fetch", "_fetch_binary"):
        monkeypatch.setattr(sofascore_session, name, forbidden)


def _write_sources(root: Path) -> dict[str, Path]:
    liga1 = root / "liga1_teams.parquet"
    _liga1_teams().to_parquet(liga1, index=False)
    comp = root / "competiciones"
    comp.mkdir()
    teams, groups = _competition_teams()
    teams.to_parquet(comp / "teams.parquet", index=False)
    groups.to_parquet(comp / "group_teams.parquet", index=False)
    aliases = root / "alias.csv"
    aliases.write_text("dechalaca_nombre,team_id,club,evidencia\nMannucci,252245,Carlos A. Mannucci,prueba\n", encoding="utf-8")
    images = root / "images" / "teams"
    images.mkdir(parents=True)
    (images / "2311.png").write_bytes(PNG)
    return {"liga1": liga1, "comp": comp, "aliases": aliases, "images": images}


def test_dry_run_lists_the_plan_without_network_and_without_writing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    paths = _write_sources(tmp_path)
    # si el modo de prueba importara la sesión del navegador, esto lo haría fallar
    _forbid_network(monkeypatch)
    before = sorted(str(path) for path in tmp_path.rglob("*"))

    code = main(
        [
            "--dry-run",
            "--liga1-teams", str(paths["liga1"]),
            "--competitions-dir", str(paths["comp"]),
            "--aliases", str(paths["aliases"]),
            "--images-dir", str(paths["images"]),
            "--ledger", str(tmp_path / "images" / "scrape_ledger.jsonl"),
            "--registry", str(tmp_path / "images" / "teams_escudos.csv"),
        ]
    )
    out = capsys.readouterr().out
    assert code == 0
    assert sorted(str(path) for path in tmp_path.rglob("*")) == before  # no escribe registro, ledger ni imágenes
    assert "liga-1: 4 clubes, 4 con id, 0 sin id" in out
    assert "liga-2: 4 clubes, 2 con id, 2 sin id" in out
    assert "liga-3: 2 clubes, 0 con id, 2 sin id" in out
    assert "/api/v1/team/2302/image" in out  # muestra lo que bajaría
    assert "/api/v1/team/2311/image" not in out  # ya existe
    assert "3 escudos por bajar" in out


def test_parser_restricts_leagues_and_accepts_limit(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    paths = _write_sources(tmp_path)
    _forbid_network(monkeypatch)
    code = main(
        [
            "--dry-run", "--ligas", "liga-1", "--limit", "1",
            "--liga1-teams", str(paths["liga1"]),
            "--competitions-dir", str(paths["comp"]),
            "--aliases", str(paths["aliases"]),
            "--images-dir", str(paths["images"]),
            "--ledger", str(tmp_path / "l.jsonl"),
            "--registry", str(tmp_path / "r.csv"),
        ]
    )
    out = capsys.readouterr().out
    assert code == 0
    assert "liga-2" not in out
    assert "1 escudos por bajar" in out


def test_crest_processor_saves_a_webp_crest_with_its_own_extension(tmp_path: Path) -> None:
    """SofaScore devuelve WebP para parte de los escudos: es una imagen válida y se guarda como ``{id}.webp`` (la API sirve cualquier extensión)."""
    images = tmp_path / "teams"
    guard, _ = _fake_guard({"u/1": {"content_type": "image/webp", "data": WEBP}})
    process = make_crest_processor(url_for=lambda team_id: f"u/{team_id}", guard=guard, images_dir=images)

    result = process(1)

    assert result["status"] == "ok" and result["format"] == "webp"
    assert (images / "1.webp").read_bytes() == WEBP
    assert sorted(path.name for path in images.iterdir()) == ["1.webp"]
