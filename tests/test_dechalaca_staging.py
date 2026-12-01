from __future__ import annotations

from gronestats.scrapers.dechalaca.staging import build_match_record, validate_record
from gronestats.scrapers.dechalaca.models import Match, Goal


def _match() -> Match:
    return Match(
        match_id="alianza-lima-b-boys-b",
        fase="fase-regional",
        url="https://dechalaca.com/fichas/liga3-2025-fase-regional/alianza-lima-b-boys-b",
        local="Alianza Lima B",
        visitante="Boys B",
        goles_local=3,
        goles_visitante=0,
    )


def _capa2() -> dict:
    return {
        "meta": {"fecha": "2025-05-10", "arbitro": "Juan Pérez",
                 "estadio": "Estadio X", "dt_local": "DT A", "dt_visitante": "DT B"},
        "goals": [
            {"equipo": "Alianza Lima B", "jugador": "J1", "minuto": 75},
            {"equipo": "Alianza Lima B", "jugador": "J2", "minuto": 78},
            {"equipo": "Alianza Lima B", "jugador": "J3", "minuto": 88},
        ],
        "lineups": [
            {"equipo": "Alianza Lima B", "jugador": f"J{i}", "dorsal": i,
             "posicion": "MC", "es_titular": True, "min_entra": None, "min_sale": None}
            for i in range(1, 12)
        ] + [
            {"equipo": "Boys B", "jugador": f"B{i}", "dorsal": i,
             "posicion": "MC", "es_titular": True, "min_entra": None, "min_sale": None}
            for i in range(1, 12)
        ],
        "cards": [
            {"equipo": "Boys B", "jugador": "B3", "tipo": "amarilla", "minuto": 60},
        ],
    }


def test_build_match_record_mezcla_capa1_y_capa2() -> None:
    rec = build_match_record(_match(), static_goals=[], capa2=_capa2())
    assert rec["match_id"] == "alianza-lima-b-boys-b"
    assert rec["goles_local"] == 3
    assert rec["meta"]["arbitro"] == "Juan Pérez"
    assert len(rec["lineups"]) == 22
    assert rec["cards"][0]["tipo"] == "amarilla"


def test_validate_record_sin_problemas_devuelve_lista_vacia() -> None:
    rec = build_match_record(_match(), static_goals=[], capa2=_capa2())
    assert validate_record(rec) == []


def test_validate_record_detecta_marcador_inconsistente() -> None:
    capa2 = _capa2()
    capa2["goals"] = capa2["goals"][:1]  # solo 1 gol pero marcador dice 3
    rec = build_match_record(_match(), static_goals=[], capa2=capa2)
    issues = validate_record(rec)
    assert any("marcador" in i.lower() for i in issues)


def test_validate_record_detecta_pocos_titulares() -> None:
    capa2 = _capa2()
    capa2["lineups"] = [x for x in capa2["lineups"] if x["equipo"] == "Boys B"]  # falta AL B
    rec = build_match_record(_match(), static_goals=[], capa2=capa2)
    issues = validate_record(rec)
    assert any("titular" in i.lower() for i in issues)


def test_validate_record_detecta_goleador_fuera_de_alineacion() -> None:
    capa2 = _capa2()
    capa2["goals"][0] = {"equipo": "Alianza Lima B", "jugador": "Fantasma", "minuto": 10}
    rec = build_match_record(_match(), static_goals=[], capa2=capa2)
    issues = validate_record(rec)
    assert any("goleador" in i.lower() for i in issues)


def test_write_record_sanitiza_nombre_de_archivo(tmp_path) -> None:
    from gronestats.scrapers.dechalaca.staging import write_record
    rec = {"fase": "fase-final", "match_id": "universitario-b-pacífico-fc"}
    out = write_record(rec, tmp_path)
    assert out.name == "fase-final-universitario-b-pacifico-fc.json"  # ascii-safe y con la fase
    assert out.exists()


def test_el_mismo_slug_en_fases_distintas_no_se_pisa(tmp_path) -> None:
    from gronestats.scrapers.dechalaca.staging import write_record
    a = write_record({"fase": "apertura", "match_id": "a-b"}, tmp_path)
    b = write_record({"fase": "clausura", "match_id": "a-b"}, tmp_path)
    assert a != b and a.exists() and b.exists()


def test_validate_avisa_de_cambios_que_no_cuadran_y_de_las_notas_del_parser() -> None:
    capa2 = _capa2()
    capa2["lineups"] = [dict(p) for p in capa2["lineups"]]
    capa2["lineups"][0]["min_entra"] = 60          # una entrada sin la salida correspondiente
    capa2["notes"] = ["cambio de Boys B: «X» no está en la alineación"]

    issues = validate_record(build_match_record(_match(), static_goals=[], capa2=capa2))

    assert any("cambios que no cuadran" in i for i in issues)
    assert any("no está en la alineación" in i for i in issues)


def test_el_registro_del_partido_conserva_si_se_resolvio_de_oficio() -> None:
    from dataclasses import replace

    assert build_match_record(replace(_match(), walkover=True), static_goals=[], capa2={})["walkover"] is True
    assert build_match_record(_match(), static_goals=[], capa2={})["walkover"] is False
