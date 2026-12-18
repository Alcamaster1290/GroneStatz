"""Partidos de SofaScore que DeChalaca aún no publica: entran al cargador de competiciones con goles, tarjetas y alineaciones.

Las pruebas fabrican el contrato de archivos de la ingesta (`<liga>/<temporada>/sofascore/events.parquet`, `incidents.jsonl`, `lineups.jsonl`) sobre las entradas sintéticas
de `tests.fixtures.competitions_inputs`: ahí la `Semifinal B` de Liga 2 2025 (`Beta FC` - `Zeta FC`) solo tiene la ida, y la vuelta es el partido que trae SofaScore.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

import pandas as pd
import pytest

from gronestats.web_bundle import competitions_build as cb
from gronestats.web_bundle import competitions_sofascore as cs
from gronestats.web_bundle.competitions_schema import LIGAS
from gronestats.web_bundle.competitions_validate import check_competitions
from tests.fixtures.competitions_inputs import SEASON, make_competition_inputs

BETA, ZETA, ALFA, EPSILON = 1, 2, 3, 4
TEAMS = {BETA: ("beta-fc", "Beta FC"), ZETA: ("zeta-fc", "Zeta FC"), ALFA: ("alfa-fc", "Alfa FC"), EPSILON: ("epsilon-fc", "Épsilon FC")}
SEASONS = {"liga-2": [SEASON], "liga-3": [SEASON]}


def _event(match_id: int, home: int, away: int, kickoff: str, home_score: int | None, away_score: int | None, **extra) -> dict:
    row = {
        "source_match_id": match_id, "kickoff_utc": kickoff, "status": "finished", "home_id": home, "away_id": away, "home_name": TEAMS.get(home, ("", "Desconocido"))[1],
        "away_name": TEAMS.get(away, ("", "Desconocido"))[1], "home_score": home_score, "away_score": away_score, "home_pens": None, "away_pens": None, "round": 300,
        "round_name": "Final", "tournament_name": "Liga 2, Playoffs", "venue": "Estadio Zeta", "fetched_at": "2025-07-20T12:00:00+00:00",
    }
    row.update(extra)
    return row


def _player(player_id: int, name: str, shirt: int, substitute: bool, minutes: int | None = None) -> dict:
    return {"player_id": player_id, "name": name, "short_name": None, "position": "M", "shirt": shirt, "substitute": substitute, "minutes_played": minutes}


def _incident(kind: str, minute: int, is_home: bool, player_id: int | None = None, klass: str | None = None, added: int | None = None, player_in: int | None = None, player_out: int | None = None) -> dict:
    return {"type": kind, "class": klass, "minute": minute, "added_time": added, "is_home": is_home, "player_id": player_id, "player_name": None,
            "player_in_id": player_in, "player_out_id": player_out, "assist_id": None}


# La vuelta de la Semifinal B: Zeta FC 2-2 Beta FC (4-3 en penales), con un autogol de Beta, un gol en el añadido, un cambio por lado, una roja y una amarilla al técnico.
VUELTA = _event(900, ZETA, BETA, "2025-07-20T01:30:00+00:00", 2, 2, home_pens=4, away_pens=3)   # en Lima es el 19 por la noche


def _fillers(club: str, first_id: int) -> list[dict]:
    """Nueve titulares sin incidentes ni minutos que, con los dos nombrados, completan los 11 titulares que exige el cargador. Van al final: no mueven los índices de los demás."""
    return [_player(first_id + n, f"Relleno {club}{n + 1}", 5 + n, False) for n in range(9)]


VUELTA_LINEUPS = {
    "match_id": 900, "confirmed": True,
    "home": {"team_id": ZETA, "formation": "4-4-2", "players": [
        _player(201, "Jugador Zeta1", 1, False), _player(202, "Jugador Zeta2", 2, False), _player(203, "Jugador Zeta3", 3, True), _player(204, "Jugador Zeta4", 4, True),
        *_fillers("Zeta", 211)]},
    "away": {"team_id": BETA, "formation": "4-3-3", "players": [
        _player(101, "Jugador Beta1", 1, False), _player(102, "Jugador Beta2", 2, False), _player(103, "Jugador Beta3", 3, True), _player(104, "Jugador Beta4", 4, True),
        *_fillers("Beta", 111)]},
}
VUELTA_INCIDENTS = {"match_id": 900, "incidents": [
    _incident("goal", 30, True, 201, "regular"),
    _incident("card", 33, True, 202, "yellow"),
    _incident("goal", 50, False, 101, "regular"),
    _incident("goal", 60, True, 102, "ownGoal"),                  # el autogol lo hace Beta y se acredita a Zeta
    _incident("substitution", 70, True, player_in=203, player_out=202),
    _incident("substitution", 75, False, player_in=103, player_out=102),
    _incident("card", 80, False, 101, "red"),
    _incident("card", 85, True, None, "yellow"),                 # al cuerpo técnico: no es de un jugador
    _incident("goal", 90, False, 103, "penalty", added=3),
]}
SCORELESS = {**VUELTA, "home_score": 0, "away_score": 0, "home_pens": None, "away_pens": None}


def _write_contract(data_root: Path, events: list[dict], incidents: list[dict] = (), lineups: list[dict] = (), liga: str = "liga-2", season: int = SEASON) -> Path:
    folder = data_root / LIGAS[liga] / str(season) / "sofascore"
    folder.mkdir(parents=True, exist_ok=True)
    frame = pd.DataFrame(events)
    for column in ("source_match_id", "home_id", "away_id", "home_score", "away_score", "home_pens", "away_pens", "round"):
        frame[column] = frame[column].astype("Int64")
    for column in ("kickoff_utc", "status", "home_name", "away_name", "round_name", "tournament_name", "venue", "fetched_at"):
        frame[column] = frame[column].astype("string")
    frame.to_parquet(folder / "events.parquet", index=False)
    for name, rows in (("incidents.jsonl", incidents), ("lineups.jsonl", lineups)):
        (folder / name).write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")
    return folder


def _write_support(support_dir: Path, tmp_path: Path, fases: list[list] | None = None) -> Path:
    with (support_dir / "sofascore_fases.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["liga", "season", "tournament_name", "round_name", "fase"])
        writer.writerows(fases if fases is not None else [["liga-2", SEASON, "Liga 2, Playoffs", "", "definiciones"]])
    team_ids = tmp_path / "sofascore_team_ids.csv"
    with team_ids.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["club_key", "team_id", "club", "sofascore_name", "liga"])
        writer.writerows([key, team_id, club, club, "liga-2"] for team_id, (key, club) in TEAMS.items())
    return team_ids


def _assemble(tmp_path: Path, events: list[dict], incidents=(VUELTA_INCIDENTS,), lineups=(VUELTA_LINEUPS,), fases=None, monkeypatch: pytest.MonkeyPatch | None = None) -> cb.Assembly:
    inputs = make_competition_inputs(tmp_path)
    _write_contract(inputs.data_root, events, list(incidents), list(lineups))
    team_ids = _write_support(inputs.support_dir, tmp_path, fases)
    monkeypatch.setattr(cs, "TEAM_IDS_PATH", team_ids)
    return cb.assemble_competitions(inputs.data_root, inputs.support_dir, seasons=SEASONS)


def _direct(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, events: list[dict], incidents=(VUELTA_INCIDENTS,), lineups=(VUELTA_LINEUPS,), prepare=None):
    """`add_sofascore_matches` sobre la fuente de Liga 2 2025: (fuente original, fuente de salida, avisos, carpeta del contrato)."""
    inputs = make_competition_inputs(tmp_path)
    if prepare:
        prepare(inputs)
    folder = _write_contract(inputs.data_root, events, list(incidents), list(lineups))
    monkeypatch.setattr(cs, "TEAM_IDS_PATH", _write_support(inputs.support_dir, tmp_path))
    source = cb.load_source(inputs.data_root, "liga-2", SEASON)
    out, notes, _ = cs.add_sofascore_matches([source], inputs.data_root, inputs.support_dir)
    return source, out[0], notes, folder


def _added(source: cb.Source) -> pd.DataFrame:
    return source.matches[source.matches["match_uid"].astype(str).str.startswith("sofascore-")]


def _pair(assembly: cb.Assembly, home: str, away: str) -> pd.DataFrame:
    matches = assembly.tables["matches"]
    return matches[(matches["home_key"] == home) & (matches["away_key"] == away)]


def _ida(inputs) -> pd.Series:
    """La ida de la Semifinal B en DeChalaca: Beta FC - Zeta FC."""
    matches = cb.load_source(inputs.data_root, "liga-2", SEASON).matches
    return matches[(matches["local"] == "Beta FC") & (matches["visitante"] == "Zeta FC")].iloc[0]


# --- un partido nuevo -----------------------------------------------------

def test_un_partido_ausente_en_dechalaca_entra_con_marcador_goles_tarjetas_y_alineaciones(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    assembly = _assemble(tmp_path, [VUELTA], monkeypatch=monkeypatch)
    rows = _pair(assembly, "zeta-fc", "beta-fc")
    assert len(rows) == 1
    match = rows.iloc[0]
    assert (match["phase"], match["group_key"]) == ("definiciones", "semifinal-b")
    assert (match["home_score"], match["away_score"]) == (2, 2)                  # los penales (4-3) no se suman al marcador
    assert match["date"] == "2025-07-19"                                          # 01:30 UTC del 20 es el 19 en Lima
    assert bool(match["has_sheet"]) and match["venue"] == "Estadio Zeta" and match["source_id"] == "sofascore-900"

    goals = assembly.tables["goals"][lambda g: g["match_id"] == match["match_id"]]
    assert list(zip(goals["club_key"], goals["scorer_club_key"], goals["player"], goals["minute"], goals["own_goal"])) == [
        ("zeta-fc", "zeta-fc", "Jugador Zeta1", 30, False), ("beta-fc", "beta-fc", "Jugador Beta1", 50, False), ("zeta-fc", "beta-fc", "Jugador Beta2", 60, True),
        ("beta-fc", "beta-fc", "Jugador Beta3", 93, False),
    ]
    cards = assembly.tables["cards"][lambda c: c["match_id"] == match["match_id"]]
    assert list(zip(cards["club_key"], cards["player"], cards["kind"], cards["minute"])) == [("zeta-fc", "Jugador Zeta2", "amarilla", 33), ("beta-fc", "Jugador Beta1", "roja", 80)]

    lineups = assembly.tables["lineups"][lambda l: l["match_id"] == match["match_id"]].set_index("player")
    assert len(lineups) == 26                                                      # 13 por lado: 11 titulares (2 nombrados y 9 de relleno) y 2 suplentes
    assert lineups.loc["Jugador Zeta1", "player_key"] == "jugador zeta1"           # la misma clave que la persona tiene en DeChalaca (`Zeta1, Jugador`)
    assert (lineups.loc["Jugador Zeta2", "minute_out"], lineups.loc["Jugador Zeta2", "minutes"]) == (70, 70)
    assert (lineups.loc["Jugador Zeta3", "minute_in"], lineups.loc["Jugador Zeta3", "minutes"], bool(lineups.loc["Jugador Zeta3", "starter"])) == (70, 20, False)
    assert not bool(lineups.loc["Jugador Zeta4", "played"]) and pd.isna(lineups.loc["Jugador Zeta4", "minutes"])
    assert (lineups.loc["Jugador Beta1", "minute_out"], lineups.loc["Jugador Beta1", "minutes"]) == (80, 80)   # la roja corta sus minutos
    assert lineups.loc["Jugador Beta3", "minutes"] == 15


def test_el_partido_agregado_no_tiene_tecnico_y_no_rompe_el_modo_estricto(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    assembly = _assemble(tmp_path, [VUELTA], monkeypatch=monkeypatch)
    match_id = _pair(assembly, "zeta-fc", "beta-fc").iloc[0]["match_id"]
    assert not (assembly.tables["coach_matches"]["match_id"] == match_id).any()
    assert assembly.problems == []
    assert any("sin técnico" in w for w in assembly.warnings)
    gaps = assembly.tables["known_gaps"]
    assert not ((gaps["group_key"] == "semifinal-b") & (gaps["kind"] == "partido_faltante")).any()   # la vuelta ya no es un hueco
    # El fixture ya trae un error de calidad sin explicar (Zeta FC - Eta FC), así que se publica en borrador y se revisa en estricto: ese debe ser el único error,
    # sin goles distintos del marcador, minutos invertidos ni filas huérfanas por el partido agregado.
    release = cb.write_release(assembly, tmp_path / "out", release_id="prueba", draft=True)
    errors = check_competitions(release, strict=True).errors
    assert errors == ["1 partidos o errores de calidad sin explicar (falta su motivo en el CSV de huecos)"]


def test_la_doble_amarilla_queda_como_en_dechalaca_amarilla_amarilla_y_roja(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    incidents = {"match_id": 900, "incidents": [_incident("card", 20, False, 101, "yellow"), _incident("card", 60, False, 101, "yellowRed")]}
    _, out, _, _ = _direct(tmp_path, monkeypatch, [SCORELESS], [incidents])
    cards = out.cards[out.cards["match_uid"] == "sofascore-900"]
    assert list(zip(cards["tipo"], cards["minuto"])) == [("amarilla", 20), ("amarilla", 60), ("roja", 60)]
    beta1 = out.lineups[(out.lineups["match_uid"] == "sofascore-900") & (out.lineups["jugador"] == "Jugador Beta1")].iloc[0]
    assert beta1["min_sale"] == 60


def test_no_modifica_las_fuentes_que_recibe(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    inputs = make_competition_inputs(tmp_path)
    _write_contract(inputs.data_root, [VUELTA], [VUELTA_INCIDENTS], [VUELTA_LINEUPS])
    monkeypatch.setattr(cs, "TEAM_IDS_PATH", _write_support(inputs.support_dir, tmp_path))
    source = cb.load_source(inputs.data_root, "liga-2", SEASON)
    before = {name: getattr(source, name).copy() for name in ("matches", "goals", "lineups", "cards")}
    cs.add_sofascore_matches([source], inputs.data_root, inputs.support_dir)
    for name, frame in before.items():
        pd.testing.assert_frame_equal(frame, getattr(source, name))


# --- la tanda de penales ---------------------------------------------------

def _add_pens_to_curated(inputs, **pens: int) -> None:
    """Simula una temporada ya reprocesada: el curado de Liga 2 2025 gana `penales_local` y `penales_visitante` (nulos salvo en el partido indicado por `local|visitante`)."""
    path = cb.curated_dir(inputs.data_root, "liga-2", SEASON) / "matches.parquet"
    matches = pd.read_parquet(path)
    home = pd.array([pd.NA] * len(matches), dtype="Int64")
    away = pd.array([pd.NA] * len(matches), dtype="Int64")
    row = int(matches.index[(matches["local"] == "Beta FC") & (matches["visitante"] == "Zeta FC")][0])
    home[row], away[row] = pens["home"], pens["away"]
    matches.assign(penales_local=home, penales_visitante=away).to_parquet(path, index=False)


def test_un_partido_de_sofascore_con_tanda_la_lleva_a_las_columnas_de_penales_y_a_la_tabla(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """La vuelta de la Semifinal B (Zeta FC 2-2 Beta FC, 4-3 en penales): la tanda sigue la orientación del evento, local primero, y no se suma a los goles."""
    source, out, _, _ = _direct(tmp_path / "directo", monkeypatch, [VUELTA])
    added = _added(out).iloc[0]
    assert (added["goles_local"], added["goles_visitante"], added["penales_local"], added["penales_visitante"]) == (2, 2, 4, 3)
    assert str(out.matches["penales_local"].dtype) == str(out.matches["penales_visitante"].dtype) == "Int64"
    assert out.matches.drop(added.name)[["penales_local", "penales_visitante"]].isna().all().all()                      # DeChalaca, sin reprocesar: nulos
    assert "penales_local" not in source.matches.columns                                                                  # la fuente original no se toca

    assembly = _assemble(tmp_path / "ensamblado", [VUELTA], monkeypatch=monkeypatch)
    match = _pair(assembly, "zeta-fc", "beta-fc").iloc[0]
    assert (match["home_score"], match["away_score"], match["home_pens"], match["away_pens"]) == (2, 2, 4, 3)
    assert int(assembly.tables["matches"]["home_pens"].notna().sum()) == 1                                                 # solo ese partido trae tanda


def test_si_la_tanda_la_gana_el_visitante_queda_en_away_pens(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    away_wins = _event(900, ZETA, BETA, "2025-07-20T01:30:00+00:00", 2, 2, home_pens=2, away_pens=3)
    assembly = _assemble(tmp_path, [away_wins], monkeypatch=monkeypatch)
    match = _pair(assembly, "zeta-fc", "beta-fc").iloc[0]
    assert (match["home_pens"], match["away_pens"]) == (2, 3)


def test_un_partido_de_sofascore_sin_tanda_queda_con_penales_nulos(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _, out, _, _ = _direct(tmp_path / "directo", monkeypatch, [SCORELESS], [{"match_id": 900, "incidents": []}])
    added = _added(out).iloc[0]
    assert pd.isna(added["penales_local"]) and pd.isna(added["penales_visitante"])
    assembly = _assemble(tmp_path / "ensamblado", [SCORELESS], incidents=({"match_id": 900, "incidents": []},), monkeypatch=monkeypatch)
    match = _pair(assembly, "zeta-fc", "beta-fc").iloc[0]
    assert pd.isna(match["home_pens"]) and pd.isna(match["away_pens"])


def test_una_temporada_ya_reprocesada_conserva_la_tanda_de_dechalaca_y_suma_la_de_sofascore(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """El curado ya trae las columnas (con la ida de la Semifinal B en 5-4, un dato inventado del fixture): se conservan tal cual y el partido nuevo agrega la suya."""
    source, out, _, _ = _direct(tmp_path, monkeypatch, [VUELTA], prepare=lambda inputs: _add_pens_to_curated(inputs, home=5, away=4))
    ida = out.matches[(out.matches["local"] == "Beta FC") & (out.matches["visitante"] == "Zeta FC")].iloc[0]
    assert (ida["penales_local"], ida["penales_visitante"]) == (5, 4)
    vuelta = _added(out).iloc[0]
    assert (vuelta["penales_local"], vuelta["penales_visitante"]) == (4, 3)
    assert int(out.matches["penales_local"].notna().sum()) == 2 and "penales_local" in source.matches.columns


def test_si_dechalaca_ya_tiene_el_partido_no_se_mezclan_las_tandas_entre_fuentes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """La ida de la Final ya está en DeChalaca (sin tanda); el evento de SofaScore trae una tanda y no entra: la tabla queda con los penales nulos de DeChalaca."""
    ida = _event(901, ALFA, EPSILON, "2025-06-29T18:00:00+00:00", 1, 1, home_pens=5, away_pens=4)
    assembly = _assemble(tmp_path, [ida], incidents=(), lineups=(), monkeypatch=monkeypatch)
    rows = _pair(assembly, "alfa-fc", "epsilon-fc")
    final = rows[rows["phase"] == "definiciones"]
    assert len(final) == 1 and (final.iloc[0]["home_score"], final.iloc[0]["away_score"]) == (1, 0)
    assert pd.isna(final.iloc[0]["home_pens"]) and pd.isna(final.iloc[0]["away_pens"])
    assert any("marcador" in w and "1-0" in w and "1-1" in w for w in assembly.warnings)    # la comparación sigue siendo solo de goles


# --- lo que ya está -------------------------------------------------------

def test_un_partido_presente_no_se_duplica_aunque_la_fecha_difiera_un_dia_y_manda_dechalaca(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # La ida de la Final (Alfa FC 1-0 Épsilon FC, 2025-06-28 en DeChalaca); SofaScore la fecha un día después y con otro marcador.
    ida = _event(901, ALFA, EPSILON, "2025-06-29T18:00:00+00:00", 2, 0)
    assembly = _assemble(tmp_path, [ida], incidents=(), lineups=(), monkeypatch=monkeypatch)
    rows = _pair(assembly, "alfa-fc", "epsilon-fc")
    final = rows[rows["phase"] == "definiciones"]
    assert len(final) == 1 and (final.iloc[0]["home_score"], final.iloc[0]["away_score"]) == (1, 0)
    assert any("marcador" in w and "1-0" in w and "2-0" in w for w in assembly.warnings)


def test_la_vuelta_una_semana_despues_de_la_ida_entra(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # Zeta FC - Beta FC una semana después de la ida (Beta - Zeta): el cruce invertido solo cuenta a ±1 día, así que la vuelta entra.
    source, out, notes, _ = _direct(tmp_path, monkeypatch, [VUELTA])
    assert len(_added(out)) == 1


def test_un_partido_excluido_a_proposito_no_vuelve_a_entrar(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    inputs = make_competition_inputs(tmp_path)
    ida = _ida(inputs)
    path = inputs.support_dir / "competiciones_partidos.csv"
    header = ["liga", "temporada", "match_key", "fase", "grupo", "accion", "liga_destino", "temporada_destino", "evidencia"]
    rows = list(csv.DictReader(path.open(encoding="utf-8-sig")))   # el del fixture no trae la columna `accion`
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, header, lineterminator="\n", extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
        writer.writerow({"liga": "liga-2", "temporada": SEASON, "match_key": ida["match_key"], "accion": "excluir", "evidencia": "prueba"})
    _write_contract(inputs.data_root, [_event(950, BETA, ZETA, f"{ida['fecha_iso']}T20:00:00+00:00", 2, 1)], [VUELTA_INCIDENTS], [VUELTA_LINEUPS])
    monkeypatch.setattr(cs, "TEAM_IDS_PATH", _write_support(inputs.support_dir, tmp_path))
    assembly = cb.assemble_competitions(inputs.data_root, inputs.support_dir, seasons=SEASONS)
    assert _pair(assembly, "beta-fc", "zeta-fc").empty
    assert any("excluido" in w for w in assembly.warnings)


def _excluir(inputs, *rows: dict) -> None:
    """Agrega filas `accion=excluir` a `competiciones_partidos.csv` del fixture (que no trae la columna `accion`)."""
    path = inputs.support_dir / "competiciones_partidos.csv"
    header = ["liga", "temporada", "match_key", "fase", "grupo", "accion", "liga_destino", "temporada_destino", "evidencia"]
    existing = list(csv.DictReader(path.open(encoding="utf-8-sig")))
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, header, lineterminator="\n", extrasaction="ignore")
        writer.writeheader()
        writer.writerows(existing)
        writer.writerows({"liga": "liga-2", "temporada": SEASON, "accion": "excluir", "evidencia": "prueba", **row} for row in rows)


@pytest.mark.parametrize("home, away, kickoff", [
    (ZETA, BETA, "2025-07-20T01:30:00+00:00"),     # la vuelta con la localía invertida respecto de la clave `|beta fc|zeta fc`
    (BETA, ZETA, "2025-07-26T20:00:00+00:00"),     # la misma orientación de la clave, lejos de cualquier fecha
])
def test_una_exclusion_sin_fecha_bloquea_a_todo_partido_de_ese_cruce_en_cualquier_orientacion(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, home: int, away: int, kickoff: str) -> None:
    event = _event(953, home, away, kickoff, 2, 2, home_pens=4, away_pens=3)
    _, out, notes, _ = _direct(tmp_path, monkeypatch, [event], prepare=lambda inputs: _excluir(inputs, {"match_key": "|beta fc|zeta fc"}))
    assert _added(out).empty
    blocked = [n for n in notes if "SofaScore 953" in n]
    assert len(blocked) == 1 and "competiciones_partidos.csv tiene excluido un partido sin fecha de ese cruce" in blocked[0] and "fecha a la exclusión" in blocked[0]


def test_una_exclusion_sin_fecha_de_otra_liga_o_temporada_no_bloquea(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    rows = [{"liga": "liga-3", "match_key": "|beta fc|zeta fc"}, {"temporada": SEASON - 1, "match_key": "|beta fc|zeta fc"}, {"match_key": "|alfa fc|zeta fc"}]
    _, out, notes, _ = _direct(tmp_path, monkeypatch, [VUELTA], prepare=lambda inputs: _excluir(inputs, *rows))
    assert len(_added(out)) == 1 and not any("excluido" in n for n in notes)


def test_una_exclusion_con_fecha_lejana_no_bloquea_y_la_cercana_conserva_su_aviso(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # Comportamiento vigente: la exclusión con fecha solo cuenta a ±1 día y con la misma orientación; no se vuelve más estricta por el cambio de las sin fecha.
    (tmp_path / "lejos").mkdir()
    (tmp_path / "cerca").mkdir()
    _, far, notes, _ = _direct(tmp_path / "lejos", monkeypatch, [VUELTA], prepare=lambda inputs: _excluir(inputs, {"match_key": "2025-01-01|zeta fc|beta fc"}))
    assert len(_added(far)) == 1 and not any("excluido" in n for n in notes)
    _, near, notes, _ = _direct(tmp_path / "cerca", monkeypatch, [VUELTA], prepare=lambda inputs: _excluir(inputs, {"match_key": "2025-07-19|zeta fc|beta fc"}))
    assert _added(near).empty
    assert any("competiciones_partidos.csv lo tiene excluido" in n for n in notes) and not any("excluido un partido sin fecha" in n for n in notes)


def test_un_partido_de_dechalaca_sin_fecha_con_el_mismo_cruce_no_se_duplica(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    day: list[str] = []

    def undate(inputs) -> None:
        path = cb.curated_dir(inputs.data_root, "liga-2", SEASON) / "matches.parquet"
        matches = pd.read_parquet(path)
        at = (matches["local"] == "Beta FC") & (matches["visitante"] == "Zeta FC")
        day.append(matches.loc[at, "fecha_iso"].iloc[0])
        matches.loc[at, ["fecha", "fecha_iso"]] = None
        matches.to_parquet(path, index=False)

    inputs = make_competition_inputs(tmp_path)
    undate(inputs)
    _write_contract(inputs.data_root, [_event(951, BETA, ZETA, f"{day[0]}T20:00:00+00:00", 2, 1)], [VUELTA_INCIDENTS], [VUELTA_LINEUPS])
    monkeypatch.setattr(cs, "TEAM_IDS_PATH", _write_support(inputs.support_dir, tmp_path))
    out, notes, _ = cs.add_sofascore_matches([cb.load_source(inputs.data_root, "liga-2", SEASON)], inputs.data_root, inputs.support_dir)
    assert _added(out[0]).empty
    assert any("coincide por cruce con un partido sin fecha de DeChalaca" in n for n in notes)


def test_el_cruce_invertido_el_mismo_dia_no_se_agrega(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    inputs = make_competition_inputs(tmp_path)
    ida = _ida(inputs)
    _write_contract(inputs.data_root, [_event(952, ZETA, BETA, f"{ida['fecha_iso']}T20:00:00+00:00", 1, 2)], [VUELTA_INCIDENTS], [VUELTA_LINEUPS])
    monkeypatch.setattr(cs, "TEAM_IDS_PATH", _write_support(inputs.support_dir, tmp_path))
    out, notes, _ = cs.add_sofascore_matches([cb.load_source(inputs.data_root, "liga-2", SEASON)], inputs.data_root, inputs.support_dir)
    assert _added(out[0]).empty
    assert any("localía invertida" in n for n in notes)


# --- lo que no entra ------------------------------------------------------

def test_una_fase_sin_mapear_no_entra_y_avisa_con_la_pareja(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    odd = {**VUELTA, "tournament_name": "Liga 2, Torneo raro", "round_name": "Round 9"}
    assembly = _assemble(tmp_path, [odd], monkeypatch=monkeypatch)
    assert _pair(assembly, "zeta-fc", "beta-fc").empty
    assert any("Liga 2, Torneo raro" in w and "Round 9" in w for w in assembly.warnings)


def _huecos(inputs, *rows: dict) -> None:
    """Agrega reglas a `competiciones_huecos.csv` del fixture (por defecto, una regla `pareja` de Liga 2 2025 que cubre a todo el club)."""
    path = inputs.support_dir / "competiciones_huecos.csv"
    header = ["liga", "temporada", "tipo", "fase", "grupo", "club", "rival", "match_key", "categoria", "motivo", "evidencia"]
    existing = list(csv.DictReader(path.open(encoding="utf-8-sig")))
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, header, lineterminator="\n", extrasaction="ignore")
        writer.writeheader()
        writer.writerows(existing)
        writer.writerows({"liga": "liga-2", "temporada": SEASON, "tipo": "pareja", "motivo": "prueba", "evidencia": "prueba", **row} for row in rows)


def _out_notes(notes: list[str]) -> list[str]:
    return [n for n in notes if "salió del torneo" in n]


def _fuera(odd: str = "Liga 2, Torneo raro") -> list[dict]:
    """Cuatro partidos de Alfa FC que DeChalaca no trae (octubre, lejos de todo lo que tiene): dos W.O. (uno en cada orientación), un empate y un partido jugado."""
    return [
        _event(960, ALFA, BETA, "2025-10-04T20:00:00+00:00", 3, 0),
        _event(961, ZETA, ALFA, "2025-10-11T20:00:00+00:00", 0, 3),
        _event(962, ALFA, ZETA, "2025-10-18T20:00:00+00:00", 1, 1, tournament_name=odd, round_name="Round 9"),   # sin fase: aun así es del club que salió
        _event(963, BETA, ALFA, "2025-10-25T20:00:00+00:00", 2, 3),
    ]


def test_los_partidos_de_un_club_con_regla_de_retiro_no_entran_y_dan_una_sola_nota_con_los_conteos(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _, out, notes, _ = _direct(tmp_path, monkeypatch, _fuera(), prepare=lambda inputs: _huecos(inputs, {"club": "Alfa FC", "categoria": "retiro"}))
    assert _added(out).empty
    assert _out_notes(notes) == ["Liga 2 2025: 4 partidos de SofaScore de Alfa FC no se agregan: el club salió del torneo (retiro) y DeChalaca no los trae; "
                                 "2 terminaron 3-0 o 0-3 (derrota por walkover)"]
    # ni el aviso por partido (que decía algo falso: que faltaba una fase) ni ningún otro por esos ids
    assert not any("no tiene fase" in n or any(f"SofaScore {mid} " in n for mid in (960, 961, 962, 963)) for n in notes)


def test_la_nota_del_club_que_salio_concuerda_en_singular_y_no_inventa_walkovers(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _, _, notes, _ = _direct(tmp_path / "uno", monkeypatch, [_fuera()[3]], prepare=lambda inputs: _huecos(inputs, {"club": "Alfa FC", "categoria": "retiro"}))
    assert _out_notes(notes) == ["Liga 2 2025: 1 partido de SofaScore de Alfa FC no se agrega: el club salió del torneo (retiro) y DeChalaca no lo trae; ninguno terminó 3-0 o 0-3"]
    _, _, notes, _ = _direct(tmp_path / "wo", monkeypatch, [_fuera()[0]], prepare=lambda inputs: _huecos(inputs, {"club": "Alfa FC", "categoria": "descalificacion"}))
    assert _out_notes(notes) == ["Liga 2 2025: 1 partido de SofaScore de Alfa FC no se agrega: el club salió del torneo (descalificacion) y DeChalaca no lo trae; "
                                 "1 terminó 3-0 o 0-3 (derrota por walkover)"]


@pytest.mark.parametrize("category, applies", [("retiro", True), ("descalificacion", True), ("expulsion", True), ("descenso_administrativo", False), ("no_disponible_en_origen", False)])
def test_solo_los_retiros_descalificaciones_y_expulsiones_cuentan_como_salida_del_torneo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, category: str, applies: bool) -> None:
    event = _event(964, ALFA, ZETA, "2025-10-04T20:00:00+00:00", 3, 0)
    _, _, notes, _ = _direct(tmp_path, monkeypatch, [event], prepare=lambda inputs: _huecos(inputs, {"club": "Alfa FC", "categoria": category}))
    assert bool(_out_notes(notes)) == applies
    assert any("SofaScore 964 " in n for n in notes) != applies        # sin ser salida, el partido sigue su camino y avisa por sí mismo


@pytest.mark.parametrize("rule", [
    {"liga": "liga-3"},                                    # otra liga
    {"temporada": SEASON - 1},                             # otra temporada
    {"fase": "fase-regional", "grupo": "Grupo 1"},         # solo vale para un grupo (como la de Delta FC del fixture): no dice que salió de todo el torneo
    {"rival": "Zeta FC"},                                  # una regla de la pareja, no del club
    {"tipo": "partido", "club": "", "match_key": "2025-10-04|alfa fc|zeta fc"},   # una regla de un partido
])
def test_una_regla_que_no_cubre_al_club_en_toda_la_liga_y_temporada_no_cuenta(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, rule: dict) -> None:
    event = _event(964, ALFA, ZETA, "2025-10-04T20:00:00+00:00", 3, 0)
    _, _, notes, _ = _direct(tmp_path, monkeypatch, [event], prepare=lambda inputs: _huecos(inputs, {"club": "Alfa FC", "categoria": "retiro", **rule}))
    assert not _out_notes(notes) and any("SofaScore 964 " in n for n in notes)


def test_un_club_sin_regla_sigue_el_camino_de_sin_fase_aunque_haya_otro_con_regla(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    odd = [_event(965, ZETA, BETA, "2025-10-04T20:00:00+00:00", 3, 0, tournament_name="Liga 2, Torneo raro", round_name="Round 9")]
    _, out, notes, _ = _direct(tmp_path, monkeypatch, odd, prepare=lambda inputs: _huecos(inputs, {"club": "Alfa FC", "categoria": "retiro"}))
    assert _added(out).empty and not _out_notes(notes)
    assert any("Liga 2, Torneo raro" in n and "Round 9" in n and "no tiene fase" in n for n in notes)


def test_un_partido_de_un_club_con_regla_que_dechalaca_si_tiene_no_se_toca(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # La ida de la Final (Alfa FC 1-0 Épsilon FC, 2025-06-28 en DeChalaca): la comparación de marcadores no cambia y la nota no lo cuenta.
    ida = _event(901, ALFA, EPSILON, "2025-06-29T18:00:00+00:00", 2, 0)
    _, out, notes, _ = _direct(tmp_path, monkeypatch, [ida], prepare=lambda inputs: _huecos(inputs, {"club": "Alfa FC", "categoria": "retiro"}))
    assert _added(out).empty and not _out_notes(notes)
    assert any("el marcador difiere" in n and "1-0" in n and "2-0" in n for n in notes)


def test_un_partido_entre_dos_clubes_con_regla_se_cuenta_una_sola_vez_para_el_primero_del_archivo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # Decisión: manda el orden de las reglas en competiciones_huecos.csv. Aquí Beta FC va antes que Alfa FC, así que Alfa FC – Beta FC cuenta para Beta FC.
    events = [_event(966, ALFA, BETA, "2025-10-04T20:00:00+00:00", 3, 0), _event(967, ALFA, ZETA, "2025-10-11T20:00:00+00:00", 0, 3)]
    _, _, notes, _ = _direct(tmp_path, monkeypatch, events, prepare=lambda inputs: _huecos(inputs, {"club": "Beta FC", "categoria": "descalificacion"}, {"club": "Alfa FC", "categoria": "retiro"}))
    assert _out_notes(notes) == [
        "Liga 2 2025: 1 partido de SofaScore de Beta FC no se agrega: el club salió del torneo (descalificacion) y DeChalaca no lo trae; 1 terminó 3-0 o 0-3 (derrota por walkover)",
        "Liga 2 2025: 1 partido de SofaScore de Alfa FC no se agrega: el club salió del torneo (retiro) y DeChalaca no lo trae; 1 terminó 3-0 o 0-3 (derrota por walkover)",
    ]


def test_los_partidos_sin_fase_se_agrupan_por_torneo_y_ronda_con_conteo_y_hasta_tres_ejemplos(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def odd(match_id: int, home: int, away: int, day: str, rnd: str, tournament: str = "Liga 2, Torneo raro") -> dict:
        return _event(match_id, home, away, f"2025-10-{day}T20:00:00+00:00", 1, 0, tournament_name=tournament, round_name=rnd)
    events = [odd(971, ZETA, BETA, "18", "Round 9"), odd(972, BETA, ZETA, "04", "Round 9"), odd(973, ALFA, ZETA, "25", "Round 9"), odd(974, ZETA, ALFA, "11", "Round 9"),
              odd(975, ZETA, BETA, "05", "Round 10"), odd(976, ZETA, BETA, "06", "Round 9", "Liga 2, Otro torneo")]
    _, out, notes, _ = _direct(tmp_path, monkeypatch, events)
    assert _added(out).empty
    assert [n for n in notes if "no tiene fase" in n] == [
        "Liga 2 2025: 4 partidos de SofaScore de «Liga 2, Torneo raro», «Round 9» no se agregan: la pareja no tiene fase en sofascore_fases.csv "
        "(p. ej. Beta FC – Zeta FC 2025-10-04; Zeta FC – Alfa FC 2025-10-11; Zeta FC – Beta FC 2025-10-18)",
        "Liga 2 2025: 1 partido de SofaScore de «Liga 2, Torneo raro», «Round 10» no se agrega: la pareja no tiene fase en sofascore_fases.csv (p. ej. Zeta FC – Beta FC 2025-10-05)",
        "Liga 2 2025: 1 partido de SofaScore de «Liga 2, Otro torneo», «Round 9» no se agrega: la pareja no tiene fase en sofascore_fases.csv (p. ej. Zeta FC – Beta FC 2025-10-06)",
    ]


def test_el_round_name_de_la_fila_manda_sobre_la_fila_sin_round_name(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    fases = [["liga-2", SEASON, "Liga 2, Playoffs", "", "fase-regional"], ["liga-2", SEASON, "Liga 2, Playoffs", "Final", "definiciones"]]
    assembly = _assemble(tmp_path, [VUELTA], fases=fases, monkeypatch=monkeypatch)
    assert _pair(assembly, "zeta-fc", "beta-fc").iloc[0]["phase"] == "definiciones"


def test_un_partido_que_ningun_grupo_de_su_fase_puede_ubicar_no_entra_ni_rompe_el_estricto(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # Alfa FC - Zeta FC en los play-offs: ningún grupo de definiciones tiene a los dos (como las semifinales de Liga 3 2026 sin declarar en la estructura).
    stray = {**SCORELESS, "home_id": ALFA, "away_id": ZETA, "home_name": "Alfa FC", "away_name": "Zeta FC"}
    lineups = {**VUELTA_LINEUPS, "home": {**VUELTA_LINEUPS["home"], "team_id": ALFA}}
    assembly = _assemble(tmp_path, [stray], incidents=(), lineups=(lineups,), monkeypatch=monkeypatch)
    assert _pair(assembly, "alfa-fc", "zeta-fc").empty
    assert assembly.problems == []
    assert any("ningún grupo" in w and "Play-offs" in w and "Alfa FC" in w for w in assembly.warnings)


def test_un_equipo_sin_mapear_no_entra_y_avisa(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    stranger = {**VUELTA, "home_id": 999, "home_name": "Club Fantasma"}
    assembly = _assemble(tmp_path, [stranger], monkeypatch=monkeypatch)
    assert _pair(assembly, "zeta-fc", "beta-fc").empty
    assert not assembly.tables["matches"]["home_key"].str.contains("fantasma").any()
    assert any("Club Fantasma" in w and "999" in w for w in assembly.warnings)


def test_solo_entran_los_partidos_terminados(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    pending = {**VUELTA, "status": "notstarted", "home_score": None, "away_score": None}
    assembly = _assemble(tmp_path, [pending], monkeypatch=monkeypatch)
    assert _pair(assembly, "zeta-fc", "beta-fc").empty


@pytest.mark.parametrize("bad", [
    {"home_score": -3, "away_score": -4},
    {"home_pens": 4, "away_pens": None},       # una tanda con un solo lado
    {"home_pens": 3, "away_pens": 3},          # una tanda no termina empatada
    {"home_pens": -1, "away_pens": 3},
])
def test_un_marcador_invalido_no_entra_y_avisa(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, bad: dict) -> None:
    _, out, notes, _ = _direct(tmp_path, monkeypatch, [{**VUELTA, **bad}])
    assert _added(out).empty
    assert any("marcador inválido" in n for n in notes)


def test_sin_fecha_no_entra_y_avisa(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _, out, notes, _ = _direct(tmp_path, monkeypatch, [{**VUELTA, "kickoff_utc": None}])
    assert _added(out).empty and any("sin fecha" in n for n in notes)


# --- detalles: solo entra un partido completo -----------------------------

def test_sin_alineaciones_queda_esperando_detalles(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    assembly = _assemble(tmp_path, [VUELTA], lineups=(), monkeypatch=monkeypatch)
    assert _pair(assembly, "zeta-fc", "beta-fc").empty
    # falta la línea (404 o aún sin pedir): volver a correr la ingesta sí lo resuelve
    assert any("esperando detalles" in w and "alineaciones" in w and "vuelve a correr sofascore_results; si quedó vacío, con --retry-empty" in w for w in assembly.warnings)


def _ledger(*rows: dict, tail: str = ""):
    """Un `prepare` de `_direct` que escribe `scrape_ledger.jsonl` (una línea JSON por fila, más un `tail` crudo, p. ej. una línea cortada) junto al contrato."""
    def prepare(inputs) -> None:
        folder = inputs.data_root / LIGAS["liga-2"] / str(SEASON) / "sofascore"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "scrape_ledger.jsonl").write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows) + tail, encoding="utf-8")
    return prepare


def _vacio(mode: str, match_id: int = 900, status: str = "vacio") -> dict:
    return {"ts": "2026-12-18T06:38:37+00:00", "status": status, "note": f"SofaScore no trae {mode} de este partido (404)", "mode": mode, "match_id": match_id}


def _waiting(notes: list[str]) -> str:
    found = [n for n in notes if "esperando detalles" in n]
    assert len(found) == 1
    return found[0]


def test_si_el_libro_marca_vacias_las_alineaciones_el_aviso_dice_que_sofascore_no_las_trae(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _, out, notes, _ = _direct(tmp_path, monkeypatch, [VUELTA], lineups=[], prepare=_ledger(_vacio("lineups")))
    note = _waiting(notes)
    assert _added(out).empty
    assert "SofaScore no trae las alineaciones" in note and "el libro de la ingesta" in note and "vacío" in note
    assert "--retry-empty" in note and "solo sirve si SofaScore las publica más tarde" in note and "cuando DeChalaca lo publique" in note
    assert "vuelve a correr sofascore_results" not in note


def test_si_el_libro_marca_vacios_los_incidentes_el_aviso_dice_que_sofascore_no_los_trae(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _, out, notes, _ = _direct(tmp_path, monkeypatch, [VUELTA], incidents=[], prepare=_ledger(_vacio("incidents")))
    note = _waiting(notes)
    assert _added(out).empty
    assert "SofaScore no trae los incidentes" in note and "el libro de la ingesta" in note and "vacío" in note
    assert "--retry-empty" in note and "solo sirve si SofaScore los publica más tarde" in note and "cuando DeChalaca lo publique" in note
    assert "vuelve a correr sofascore_results" not in note


def test_del_libro_vale_la_ultima_linea_de_cada_modo_y_partido(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    unavailable = "SofaScore no trae las alineaciones"
    # vacío y luego ok (reintento que SofaScore sí publicó, pero la línea no llegó al .jsonl): vale `ok`, así que repetir sí puede servir
    _, _, notes, _ = _direct(tmp_path / "a", monkeypatch, [VUELTA], lineups=[], prepare=_ledger(_vacio("lineups"), _vacio("lineups", status="ok")))
    assert "vuelve a correr sofascore_results" in _waiting(notes) and unavailable not in _waiting(notes)
    # ok y luego vacío: vale `vacio`
    _, _, notes, _ = _direct(tmp_path / "b", monkeypatch, [VUELTA], lineups=[], prepare=_ledger(_vacio("lineups", status="ok"), _vacio("lineups")))
    assert unavailable in _waiting(notes) and "vuelve a correr sofascore_results" not in _waiting(notes)


@pytest.mark.parametrize("rows", [
    [],                                                                # el libro existe pero está vacío
    [_vacio("incidents")],                                             # solo hay línea de otro modo
    [_vacio("lineups", match_id=901)],                                 # solo hay línea de otro partido
    [_vacio("lineups", status="error")],                               # el último intento falló: repetir sí puede servir
])
def test_sin_una_linea_vacia_de_ese_modo_y_partido_queda_el_aviso_de_volver_a_correr(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, rows: list[dict]) -> None:
    (tmp_path / "x").mkdir()
    _, _, notes, _ = _direct(tmp_path / "x", monkeypatch, [VUELTA], lineups=[], prepare=_ledger(*rows))
    assert "vuelve a correr sofascore_results; si quedó vacío, con --retry-empty" in _waiting(notes)


def test_un_libro_con_lineas_cortadas_se_salta_sin_avisos_nuevos(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    cut = '{"ts": "2026-12-18", "status": "vac'
    # la línea cortada está al final, y luego en medio de otras: se salta y las demás se leen; el aviso es el mismo que con un libro sano
    _, _, notes, _ = _direct(tmp_path / "a", monkeypatch, [VUELTA], lineups=[], prepare=_ledger(_vacio("lineups"), tail=cut))
    assert "SofaScore no trae las alineaciones" in _waiting(notes) and not any("scrape_ledger" in n or "ilegible" in n for n in notes)

    def prepare(inputs) -> None:
        folder = inputs.data_root / LIGAS["liga-2"] / str(SEASON) / "sofascore"
        folder.mkdir(parents=True, exist_ok=True)
        # un corte, la línea buena, una sin match_id, una que no es un objeto, un match_id infinito (int(inf) no es un ValueError) y una en blanco
        lines = [cut, json.dumps(_vacio("lineups")), json.dumps({"mode": "lineups"}), "[1, 2]", '{"mode": "lineups", "match_id": Infinity}', ""]
        (folder / "scrape_ledger.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
    _, _, notes, _ = _direct(tmp_path / "b", monkeypatch, [VUELTA], lineups=[], prepare=prepare)
    assert "SofaScore no trae las alineaciones" in _waiting(notes) and not any("scrape_ledger" in n or "ilegible" in n for n in notes)


def test_un_libro_ilegible_no_rompe_nada_y_queda_el_aviso_de_volver_a_correr(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def prepare(inputs) -> None:
        folder = inputs.data_root / LIGAS["liga-2"] / str(SEASON) / "sofascore"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "scrape_ledger.jsonl").write_bytes(b"\xff\xfe\x00no es utf-8\n\x80\x81")
    _, out, notes, _ = _direct(tmp_path, monkeypatch, [VUELTA], lineups=[], prepare=prepare)
    assert _added(out).empty and "vuelve a correr sofascore_results" in _waiting(notes)


def test_el_libro_no_cambia_el_aviso_de_detalles_incompletos(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # la línea del .jsonl existe pero viene incompleta: el libro (aunque diga vacío) no aplica y sigue el texto de INCOMPLETE
    half = {**VUELTA_LINEUPS, "away": {"team_id": BETA, "formation": None, "players": []}}
    _, _, notes, _ = _direct(tmp_path, monkeypatch, [VUELTA], lineups=[half], prepare=_ledger(_vacio("lineups")))
    assert "SofaScore los trae incompletos" in _waiting(notes)


def _incomplete(notes: list[str]) -> list[str]:
    """Los avisos de detalles que SofaScore trae incompletos: no deben prometer que `--retry-empty` lo arregla (la ingesta no vuelve a pedir un partido `ok`)."""
    found = [n for n in notes if "esperando detalles" in n]
    assert found and all("--retry-empty" not in n and "SofaScore los trae incompletos" in n and "scrape_ledger.jsonl" in n for n in found)
    return found


def test_alineaciones_de_un_solo_lado_quedan_esperando_sin_prometer_retry_empty(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    half = {**VUELTA_LINEUPS, "away": {"team_id": BETA, "formation": None, "players": []}}
    _, out, notes, _ = _direct(tmp_path, monkeypatch, [VUELTA], lineups=[half])
    assert _added(out).empty and _incomplete(notes)


@pytest.mark.parametrize("side, club, count", [("home", "Zeta FC", 10), ("away", "Beta FC", 10), ("home", "Zeta FC", 12), ("away", "Beta FC", 1)])
def test_un_lado_sin_once_titulares_queda_esperando_con_el_texto_de_incompletos(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, side: str, club: str, count: int) -> None:
    lineups = json.loads(json.dumps(VUELTA_LINEUPS))
    players = lineups[side]["players"]
    starters = [p for p in players if not p["substitute"]]
    for extra in starters[count:]:
        players.remove(extra)
    players.extend(_player(290 + n, f"Titular extra {n}", 80 + n, False) for n in range(count - len(starters)))
    assert sum(not p["substitute"] for p in players) == count
    _, out, notes, _ = _direct(tmp_path, monkeypatch, [VUELTA], lineups=[lineups])
    assert _added(out).empty
    found = _incomplete(notes)                     # el texto de INCOMPLETE: lo trae SofaScore incompleto, no falta la línea
    assert len(found) == 1 and f"la alineación de {club} trae {count} titulares en vez de 11" in found[0]


def test_un_titular_sin_player_id_no_cuenta_entre_los_once(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    lineups = json.loads(json.dumps(VUELTA_LINEUPS))
    lineups["away"]["players"][-1]["player_id"] = None
    _, out, notes, _ = _direct(tmp_path, monkeypatch, [VUELTA], lineups=[lineups])
    assert _added(out).empty and "la alineación de Beta FC trae 10 titulares en vez de 11" in _incomplete(notes)[0]


def test_con_once_titulares_por_lado_entra_sin_importar_cuantos_suplentes_haya(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    lineups = json.loads(json.dumps(VUELTA_LINEUPS))
    lineups["home"]["players"].extend(_player(230 + n, f"Suplente extra {n}", 30 + n, True) for n in range(5))   # 7 suplentes en casa, 2 de visita
    _, out, notes, _ = _direct(tmp_path, monkeypatch, [VUELTA], lineups=[lineups])
    assert len(_added(out)) == 1 and not any("esperando detalles" in n for n in notes)
    assert len(out.lineups[out.lineups["match_uid"] == "sofascore-900"]) == 18 + 13   # local: 11 titulares + 2 suplentes + 5 extra; visitante: 11 + 2


def test_con_goles_y_sin_incidentes_queda_esperando_detalles(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _, out, notes, _ = _direct(tmp_path, monkeypatch, [VUELTA], incidents=[])
    assert _added(out).empty and any("esperando detalles" in n and "incidentes" in n for n in notes)


def test_si_los_goles_de_los_incidentes_no_suman_el_marcador_queda_esperando(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _, out, notes, _ = _direct(tmp_path, monkeypatch, [{**VUELTA, "home_score": 3}])
    assert _added(out).empty and any("3-2" in n for n in _incomplete(notes))


def test_un_cero_a_cero_sin_incidentes_entra_y_avisa_que_faltan_cambios_y_tarjetas(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _, out, notes, _ = _direct(tmp_path, monkeypatch, [SCORELESS], incidents=[])
    assert len(_added(out)) == 1
    assert any("Zeta FC – Beta FC (2025-07-19): entra 0-0 sin incidentes (no se conocen cambios ni tarjetas)" in n for n in notes)


def test_si_un_partido_se_repite_en_los_jsonl_manda_la_ultima_linea(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    old_lineups = {**VUELTA_LINEUPS, "home": {**VUELTA_LINEUPS["home"], "players": [_player(299, "Jugador Viejo", 9, False)]}}
    old_incidents = {"match_id": 900, "incidents": [_incident("card", 10, True, 299, "yellow")]}
    assembly = _assemble(tmp_path, [VUELTA], incidents=(old_incidents, VUELTA_INCIDENTS), lineups=(old_lineups, VUELTA_LINEUPS), monkeypatch=monkeypatch)
    match_id = _pair(assembly, "zeta-fc", "beta-fc").iloc[0]["match_id"]
    lineups = assembly.tables["lineups"][lambda l: l["match_id"] == match_id]
    assert len(lineups) == 26 and "Jugador Viejo" not in set(lineups["player"])
    assert len(assembly.tables["cards"][lambda c: c["match_id"] == match_id]) == 2


# --- minutos --------------------------------------------------------------

def test_sin_incidentes_los_minutos_salen_de_minutes_played(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    lineups = json.loads(json.dumps(VUELTA_LINEUPS))
    home = lineups["home"]["players"]
    home[1]["minutes_played"], home[2]["minutes_played"], home[3]["minutes_played"] = 60, 30, None
    _, out, _, _ = _direct(tmp_path, monkeypatch, [SCORELESS], incidents=[], lineups=[lineups])
    rows = out.lineups[out.lineups["match_uid"] == "sofascore-900"].set_index("jugador")
    assert rows.loc["Jugador Zeta2", "min_sale"] == 60 and pd.isna(rows.loc["Jugador Zeta2", "min_entra"])
    assert rows.loc["Jugador Zeta3", "min_entra"] == 60
    assert pd.isna(rows.loc["Jugador Zeta4", "min_entra"])


def test_un_cambio_con_minuto_desconocido_usa_minutes_played_y_el_suplente_jugo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    lineups = json.loads(json.dumps(VUELTA_LINEUPS))
    lineups["home"]["players"][1]["minutes_played"], lineups["home"]["players"][2]["minutes_played"] = 64, 26
    incidents = {"match_id": 900, "incidents": [_incident("substitution", -5, True, player_in=203, player_out=202)]}
    inputs = make_competition_inputs(tmp_path)
    _write_contract(inputs.data_root, [SCORELESS], [incidents], [lineups])
    monkeypatch.setattr(cs, "TEAM_IDS_PATH", _write_support(inputs.support_dir, tmp_path))
    assembly = cb.assemble_competitions(inputs.data_root, inputs.support_dir, seasons=SEASONS)
    match_id = _pair(assembly, "zeta-fc", "beta-fc").iloc[0]["match_id"]
    rows = assembly.tables["lineups"][lambda l: l["match_id"] == match_id].set_index("player")
    assert bool(rows.loc["Jugador Zeta3", "played"]) and (rows.loc["Jugador Zeta3", "minute_in"], rows.loc["Jugador Zeta3", "minutes"]) == (64, 26)
    assert (rows.loc["Jugador Zeta2", "minute_out"], rows.loc["Jugador Zeta2", "minutes"]) == (64, 64)


def test_un_cambio_con_minuto_desconocido_y_sin_minutes_played_queda_esperando(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    incidents = {"match_id": 900, "incidents": [_incident("substitution", -5, True, player_in=203, player_out=202)]}
    _, out, notes, _ = _direct(tmp_path, monkeypatch, [SCORELESS], [incidents])
    assert _added(out).empty and any("esperando detalles" in n and "minuto" in n for n in notes)


# --- archivos dañados del contrato ------------------------------------------

def test_una_linea_truncada_en_los_jsonl_se_salta_y_avisa(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    inputs = make_competition_inputs(tmp_path)
    folder = _write_contract(inputs.data_root, [VUELTA], [VUELTA_INCIDENTS], [VUELTA_LINEUPS])
    for name in ("incidents.jsonl", "lineups.jsonl"):
        with (folder / name).open("a", encoding="utf-8") as handle:
            handle.write('{"match_id": 901, "incidents": [{"type": "go')     # corte a mitad de escritura
    monkeypatch.setattr(cs, "TEAM_IDS_PATH", _write_support(inputs.support_dir, tmp_path))
    out, notes, _ = cs.add_sofascore_matches([cb.load_source(inputs.data_root, "liga-2", SEASON)], inputs.data_root, inputs.support_dir)
    assert len(_added(out[0])) == 1
    assert any("incidents.jsonl" in n and "línea 2" in n for n in notes) and any("lineups.jsonl" in n for n in notes)


def test_events_sin_una_columna_esperada_se_salta_y_avisa(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    source, _, _, folder = _direct(tmp_path, monkeypatch, [VUELTA])
    pd.read_parquet(folder / "events.parquet").drop(columns=["home_score"]).to_parquet(folder / "events.parquet")
    out, notes, _ = cs.add_sofascore_matches([source], folder.parents[2], folder.parents[3] / "support")
    assert _added(out[0]).empty and any("home_score" in n for n in notes)


def test_events_ilegible_se_salta_y_avisa(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    source, _, _, folder = _direct(tmp_path, monkeypatch, [VUELTA])
    (folder / "events.parquet").write_bytes(b"no es un parquet")
    out, notes, _ = cs.add_sofascore_matches([source], folder.parents[2], folder.parents[3] / "support")
    assert _added(out[0]).empty and any("events.parquet" in n for n in notes)


def test_un_source_match_id_nulo_se_salta_y_avisa(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _, out, notes, _ = _direct(tmp_path, monkeypatch, [{**VUELTA, "source_match_id": None}, SCORELESS | {"source_match_id": 905, "kickoff_utc": "2025-07-27T20:00:00+00:00"}],
                               lineups=[VUELTA_LINEUPS | {"match_id": 905}])
    assert list(_added(out)["match_uid"]) == ["sofascore-905"]
    assert any("sin source_match_id" in n for n in notes)


def test_una_carpeta_sofascore_sin_datos_de_dechalaca_avisa(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    inputs = make_competition_inputs(tmp_path)
    _write_contract(inputs.data_root, [VUELTA], liga="liga-3", season=2024)
    monkeypatch.setattr(cs, "TEAM_IDS_PATH", _write_support(inputs.support_dir, tmp_path))
    _, notes, _ = cs.add_sofascore_matches([cb.load_source(inputs.data_root, "liga-2", SEASON)], inputs.data_root, inputs.support_dir)
    assert any("Liga 3 2024" in n and "sin datos de DeChalaca" in n for n in notes)


# --- sin carpeta, nada cambia ----------------------------------------------

def test_sin_carpeta_sofascore_el_ensamblado_es_identico(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    inputs = make_competition_inputs(tmp_path)
    with_call = cb.assemble_competitions(inputs.data_root, inputs.support_dir, seasons=SEASONS)
    monkeypatch.setattr(cs, "add_sofascore_matches", lambda sources, data_root, support_dir: (sources, [], {}))
    without = cb.assemble_competitions(inputs.data_root, inputs.support_dir, seasons=SEASONS)
    assert with_call.tables.keys() == without.tables.keys()
    for name in with_call.tables:
        pd.testing.assert_frame_equal(with_call.tables[name], without.tables[name])
    assert (with_call.problems, with_call.warnings, with_call.inputs) == (without.problems, without.warnings, without.inputs)


# --- el archivo de apoyo real -----------------------------------------------

def test_las_fases_del_csv_real_existen_en_la_estructura() -> None:
    fases = pd.read_csv(cb.SUPPORT_DIR / "sofascore_fases.csv", encoding="utf-8-sig", dtype=str, keep_default_na=False)
    structure = pd.read_csv(cb.SUPPORT_DIR / "competiciones_estructura.csv", encoding="utf-8-sig", dtype=str)
    known = set(zip(structure["liga"], structure["temporada"], structure["fase"]))
    assert len(fases) and all((r.liga, r.season, r.fase) in known for r in fases.itertuples())
