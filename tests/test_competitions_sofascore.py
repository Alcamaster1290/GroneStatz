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
VUELTA_LINEUPS = {
    "match_id": 900, "confirmed": True,
    "home": {"team_id": ZETA, "formation": "4-4-2", "players": [
        _player(201, "Jugador Zeta1", 1, False), _player(202, "Jugador Zeta2", 2, False), _player(203, "Jugador Zeta3", 3, True), _player(204, "Jugador Zeta4", 4, True)]},
    "away": {"team_id": BETA, "formation": "4-3-3", "players": [
        _player(101, "Jugador Beta1", 1, False), _player(102, "Jugador Beta2", 2, False), _player(103, "Jugador Beta3", 3, True), _player(104, "Jugador Beta4", 4, True)]},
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
    assert len(lineups) == 8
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


def _incomplete(notes: list[str]) -> list[str]:
    """Los avisos de detalles que SofaScore trae incompletos: no deben prometer que `--retry-empty` lo arregla (la ingesta no vuelve a pedir un partido `ok`)."""
    found = [n for n in notes if "esperando detalles" in n]
    assert found and all("--retry-empty" not in n and "SofaScore los trae incompletos" in n and "scrape_ledger.jsonl" in n for n in found)
    return found


def test_alineaciones_de_un_solo_lado_quedan_esperando_sin_prometer_retry_empty(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    half = {**VUELTA_LINEUPS, "away": {"team_id": BETA, "formation": None, "players": []}}
    _, out, notes, _ = _direct(tmp_path, monkeypatch, [VUELTA], lineups=[half])
    assert _added(out).empty and _incomplete(notes)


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
    assert len(lineups) == 8 and "Jugador Viejo" not in set(lineups["player"])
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
