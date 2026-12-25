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


# --- penales -----------------------------------------------------------------------------------------------------------------------------

def _empate() -> tuple[Match, dict]:
    """Alianza Lima B 2-2 Boys B (goles) y una tanda que ganó el local 3-1: el partido y la Capa 2 con sus goles, sin penales todavía."""
    from dataclasses import replace

    capa2 = _capa2()
    capa2["goals"] = [{"equipo": "Alianza Lima B", "jugador": "J1", "minuto": 75}, {"equipo": "Alianza Lima B", "jugador": "J2", "minuto": 78},
                      {"equipo": "Boys B", "jugador": "B1", "minuto": 10}, {"equipo": "Boys B", "jugador": "B2", "minuto": 20}]
    return replace(_match(), goles_local=2, goles_visitante=2), capa2


def _tanda_de_la_hoja() -> dict:
    return {
        "local": [{"orden": 1, "jugador": "J1", "resultado": "Convertido"}, {"orden": 3, "jugador": "J2", "resultado": "Convertido"},
                  {"orden": 5, "jugador": "J3", "resultado": "Convertido"}, {"orden": 7, "jugador": "J4", "resultado": "Atajado"}],
        "visitante": [{"orden": 2, "jugador": "B1", "resultado": "Convertido"}, {"orden": 4, "jugador": "B2", "resultado": "Estrellado"},
                      {"orden": 6, "jugador": "B3", "resultado": "Atajado"}, {"orden": 8, "jugador": "B4", "resultado": "Atajado"}],
    }


def test_el_registro_toma_los_penales_de_la_hoja_con_el_detalle_de_cada_cobro_en_orden() -> None:
    from dataclasses import replace

    match, capa2 = _empate()
    rec = build_match_record(replace(match, penales_local=3, penales_visitante=1), static_goals=[], capa2={**capa2, "penales": _tanda_de_la_hoja()})

    assert (rec["penales_local"], rec["penales_visitante"]) == (3, 1)
    assert [(c["orden"], c["equipo"], c["jugador"], c["resultado"]) for c in rec["tanda"]] == [
        (1, "Alianza Lima B", "J1", "Convertido"), (2, "Boys B", "B1", "Convertido"), (3, "Alianza Lima B", "J2", "Convertido"), (4, "Boys B", "B2", "Estrellado"),
        (5, "Alianza Lima B", "J3", "Convertido"), (6, "Boys B", "B3", "Atajado"), (7, "Alianza Lima B", "J4", "Atajado"), (8, "Boys B", "B4", "Atajado"),
    ]
    assert validate_record(rec) == []   # la hoja y el índice coinciden: sin aviso


def test_sin_tanda_en_la_hoja_el_registro_usa_los_penales_del_indice_y_la_tanda_queda_vacia() -> None:
    from dataclasses import replace

    match, capa2 = _empate()
    rec = build_match_record(replace(match, penales_local=3, penales_visitante=1), static_goals=[], capa2={**capa2, "penales": None})

    assert (rec["penales_local"], rec["penales_visitante"], rec["tanda"]) == (3, 1, [])
    assert validate_record(rec) == []
    assert build_match_record(replace(match, penales_local=3, penales_visitante=1), static_goals=[], capa2=capa2)["penales_local"] == 3   # una Capa 2 sin la clave (hoja ausente) es lo mismo


def test_la_hoja_sin_indice_con_penales_tambien_aporta_la_tanda() -> None:
    match, capa2 = _empate()

    rec = build_match_record(match, static_goals=[], capa2={**capa2, "penales": _tanda_de_la_hoja()})

    assert (rec["penales_local"], rec["penales_visitante"], len(rec["tanda"])) == (3, 1, 8)
    assert validate_record(rec) == []


def test_un_partido_sin_tanda_deja_los_penales_en_none_y_la_tanda_vacia() -> None:
    rec = build_match_record(_match(), static_goals=[], capa2=_capa2())

    assert (rec["penales_local"], rec["penales_visitante"], rec["tanda"]) == (None, None, [])
    assert validate_record(rec) == []
    fallback = build_match_record(_match(), static_goals=[], capa2={})   # sin hoja: la Capa 2 vacía del fallback
    assert (fallback["penales_local"], fallback["penales_visitante"], fallback["tanda"]) == (None, None, [])


def test_si_la_hoja_y_el_indice_difieren_gana_la_hoja_y_la_validacion_lo_avisa() -> None:
    from dataclasses import replace

    match, capa2 = _empate()
    rec = build_match_record(replace(match, penales_local=3, penales_visitante=2), static_goals=[], capa2={**capa2, "penales": _tanda_de_la_hoja()})

    assert (rec["penales_local"], rec["penales_visitante"]) == (3, 1)   # la hoja trae el detalle de cada cobro; el índice solo dos números
    issues = validate_record(rec)
    assert len(issues) == 1 and "la hoja da 3-1 y el índice 3-2" in issues[0]


def test_las_notas_del_parser_de_la_hoja_se_conservan_junto_al_aviso_de_la_tanda() -> None:
    from dataclasses import replace

    match, capa2 = _empate()
    rec = build_match_record(replace(match, penales_local=3, penales_visitante=2), static_goals=[], capa2={**capa2, "notes": ["nota del parser"], "penales": _tanda_de_la_hoja()})

    assert rec["parse_notes"][0] == "nota del parser" and len(rec["parse_notes"]) == 2
    assert capa2.get("notes") is None   # no se muta la Capa 2 que recibió


def test_una_seccion_de_penales_sin_cobros_no_pisa_los_penales_del_indice() -> None:
    from dataclasses import replace

    match, capa2 = _empate()
    rec = build_match_record(replace(match, penales_local=4, penales_visitante=5), static_goals=[], capa2={**capa2, "penales": {"local": [], "visitante": []}})

    assert (rec["penales_local"], rec["penales_visitante"], rec["tanda"]) == (4, 5, [])


def _rec_con_penales(local, visitante) -> dict:
    return {**build_match_record(_match(), static_goals=[], capa2=_capa2()), "penales_local": local, "penales_visitante": visitante}


def test_validate_record_avisa_si_solo_un_equipo_tiene_penales() -> None:
    issues = validate_record(_rec_con_penales(4, None))

    assert len(issues) == 1 and "penales" in issues[0] and "solo un equipo" in issues[0]


def test_validate_record_avisa_de_penales_iguales_y_de_penales_negativos() -> None:
    iguales, negativos = validate_record(_rec_con_penales(3, 3)), validate_record(_rec_con_penales(-1, 2))

    assert len(iguales) == 1 and "penales iguales" in iguales[0] and "3-3" in iguales[0]
    assert len(negativos) == 1 and "negativos" in negativos[0]


def test_validate_record_acepta_un_registro_antiguo_sin_las_claves_de_penales() -> None:
    rec = build_match_record(_match(), static_goals=[], capa2=_capa2())
    for key in ("penales_local", "penales_visitante", "tanda"):
        del rec[key]

    assert validate_record(rec) == []


def test_el_aviso_de_discrepancia_dice_cual_es_el_de_la_hoja_cual_el_del_indice_y_que_equipo_es_cual() -> None:
    from dataclasses import replace

    match, capa2 = _empate()
    rec = build_match_record(replace(match, penales_local=3, penales_visitante=2), static_goals=[], capa2={**capa2, "penales": _tanda_de_la_hoja()})

    (aviso,) = validate_record(rec)

    assert "la hoja da 3-1 y el índice 3-2" in aviso and "local Alianza Lima B" in aviso and "visitante Boys B" in aviso and "se usa el de la hoja" in aviso
    assert "reverso" not in aviso


def test_si_el_indice_trae_justo_el_reverso_de_la_hoja_el_aviso_sospecha_de_los_bloques_invertidos() -> None:
    from dataclasses import replace

    match, capa2 = _empate()
    rec = build_match_record(replace(match, penales_local=1, penales_visitante=3), static_goals=[], capa2={**capa2, "penales": _tanda_de_la_hoja()})

    (aviso,) = validate_record(rec)

    assert "la hoja da 3-1 y el índice 1-3" in aviso and "reverso" in aviso
    assert (rec["penales_local"], rec["penales_visitante"]) == (3, 1)   # el valor de la hoja se conserva: lo dudoso lo decide una persona


def test_la_tanda_de_una_hoja_con_los_bloques_invertidos_queda_con_los_clubes_correctos_y_sin_discrepancia() -> None:
    """Comercio-Stein 2021: el índice dice «0(6) - 0(7)» y la hoja, leída por el nombre de cada equipo, también. Los cobros de la izquierda de la hoja son de Stein."""
    from pathlib import Path

    from dataclasses import replace
    from gronestats.scrapers.dechalaca.ficha_sheet import parse_ficha_sheet

    hoja = (Path(__file__).with_name("fixtures") / "dechalaca" / "sheet_reducido_comercio_stein_penales.html").read_text(encoding="utf-8")
    match = Match(match_id="comercio-stein", fase="reducido", url="u", local="Comercio", visitante="Stein", goles_local=0, goles_visitante=0, penales_local=6, penales_visitante=7)

    rec = build_match_record(match, static_goals=[], capa2=parse_ficha_sheet(hoja, match=match))

    assert (rec["penales_local"], rec["penales_visitante"]) == (6, 7)
    assert [(c["orden"], c["equipo"], c["jugador"]) for c in rec["tanda"][:4]] == [
        (1, "Comercio", "Almirón, Sergio"), (2, "Stein", "Salas, Víctor"), (3, "Comercio", "Muñoz, Julián"), (4, "Stein", "Brundo, Stefano"),
    ]
    assert not [i for i in validate_record(rec) if "la hoja da" in i]
    assert any("invertidos" in i for i in validate_record(rec))   # el aviso de que se asignaron por nombre sí queda en la revisión
