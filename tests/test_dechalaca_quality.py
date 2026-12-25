from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from gronestats.scrapers.dechalaca.build_parquets import build_parquets


def _player(equipo: str, name: str, dorsal: int, *, starter: bool = True, entra=None, sale=None, nota: float | None = 12.0) -> dict:
    return {"equipo": equipo, "jugador": name, "dorsal": dorsal, "posicion": None, "es_titular": starter, "min_entra": entra, "min_sale": sale, "nota": nota}


def _squad(equipo: str, prefix: str, *, starters: int = 11) -> list[dict]:
    return [_player(equipo, f"{prefix}{i}, Jugador", i + 1, starter=i < starters) for i in range(13)]


def _record(match_id: str, fecha: str, local: str, visitante: str, gl: int, gv: int, **over) -> dict:
    rec = {
        "match_id": match_id, "fase": "fase-regional", "url": "u", "local": local, "visitante": visitante,
        "goles_local": gl, "goles_visitante": gv, "static_goals": [],
        "meta": {"fecha": fecha, "arbitro": "A", "estadio": "E", "dt_local": "Pérez, Juan", "dt_visitante": "Soto, Ana"},
        "goals": [], "lineups": _squad(local, "L") + _squad(visitante, "V"), "cards": [],
    }
    rec.update(over)
    return rec


def _build(tmp_path: Path, *records: dict) -> tuple[dict, pd.DataFrame, Path]:
    staging, curated = tmp_path / "staging", tmp_path / "curated"
    staging.mkdir()
    for rec in records:
        (staging / f"{rec['match_id']}.json").write_text(json.dumps(rec, ensure_ascii=False), encoding="utf-8")
    summary = build_parquets(staging_dir=staging, curated_dir=curated)
    return summary, pd.read_csv(curated / "quality_report.csv", encoding="utf-8-sig"), curated


def _checks(report: pd.DataFrame) -> set[str]:
    return set(report["check"])


def test_un_partido_consistente_no_da_ningun_aviso(tmp_path: Path) -> None:
    goal = {"equipo": "Club L", "jugador": "L0, Jugador", "minuto": 10}
    summary, report, _ = _build(tmp_path, _record("a", "Domingo 03/08/2025", "Club L", "Club V", 1, 0, goals=[goal]))

    assert report.empty and summary["errors"] == 0 and summary["warnings"] == 0


def test_goles_por_equipo_y_jugador_de_otro_club(tmp_path: Path) -> None:
    # el marcador dice 1-0 para el local, pero el gol figura para el visitante y con un jugador del local
    goal = {"equipo": "Club V", "jugador": "L0, Jugador", "minuto": 10}
    _, report, _ = _build(tmp_path, _record("a", "Domingo 03/08/2025", "Club L", "Club V", 1, 0, goals=[goal]))

    assert {"goles_vs_marcador", "jugador_fuera_de_alineacion"} <= _checks(report)


def test_equipo_ajeno_titulares_cambios_y_dorsal(tmp_path: Path) -> None:
    rec = _record("a", "Domingo 03/08/2025", "Club L", "Club V", 0, 0)
    rec["lineups"] = _squad("Club L", "L", starters=9) + _squad("Club V", "V")
    rec["lineups"][11]["min_entra"] = 60                          # entra sin que salga nadie
    rec["lineups"][1]["dorsal"] = rec["lineups"][0]["dorsal"]     # dorsal repetido
    rec["cards"] = [{"equipo": "Club X", "jugador": "Z, Z", "tipo": "amarilla", "minuto": 5}]
    _, report, _ = _build(tmp_path, rec)

    assert {"titulares", "cambios_no_cuadran", "dorsal_repetido", "equipo_ajeno"} <= _checks(report)
    assert report[report["check"] == "titulares"].iloc[0]["severity"] == "error"     # 9 titulares
    assert report[report["check"] == "dorsal_repetido"].iloc[0]["severity"] == "warn"


def test_minutos_notas_y_amarillas(tmp_path: Path) -> None:
    rec = _record("a", "Domingo 03/08/2025", "Club L", "Club V", 0, 0)
    rec["lineups"][12].update(min_entra=80, min_sale=60)          # entra después de salir
    rec["lineups"][3]["nota"] = 25.0
    rec["cards"] = [{"equipo": "Club L", "jugador": "L0, Jugador", "tipo": "amarilla", "minuto": m} for m in (10, 20, 30)]
    _, report, _ = _build(tmp_path, rec)

    assert {"minutos", "nota_fuera_de_rango", "amarillas"} <= _checks(report)


def test_fecha_dia_de_la_semana_y_partido_duplicado(tmp_path: Path) -> None:
    mal_dia = _record("a", "Lunes 03/08/2025", "Club L", "Club V", 0, 0)            # el 3/8/2025 fue domingo
    ilegible = _record("b", "sin fecha", "Club X", "Club Y", 0, 0)
    mismo = _record("c", "Lunes 03/08/2025", "Club L", "Club V", 0, 0)              # el mismo partido bajo otro slug
    _, report, _ = _build(tmp_path, mal_dia, ilegible, mismo)

    assert {"dia_de_la_semana", "fecha", "partido_duplicado"} <= _checks(report)


def test_un_tecnico_no_puede_dirigir_a_dos_clubes_el_mismo_dia(tmp_path: Path) -> None:
    uno = _record("a", "Domingo 03/08/2025", "Club L", "Club V", 0, 0)
    dos = _record("b", "Domingo 03/08/2025", "Club W", "Club Z", 0, 0)               # también «Pérez, Juan» y «Soto, Ana»
    _, report, _ = _build(tmp_path, uno, dos)

    assert "tecnico_en_dos_clubes" in _checks(report)


def test_tecnico_vacio_se_avisa(tmp_path: Path) -> None:
    rec = _record("a", "Domingo 03/08/2025", "Club L", "Club V", 0, 0)
    rec["meta"]["dt_visitante"] = None
    _, report, _ = _build(tmp_path, rec)

    assert "sin_tecnico" in _checks(report)


def test_los_parquets_traen_claves_normalizadas_y_las_tablas_de_personas(tmp_path: Path) -> None:
    a = _record("a", "Domingo 03/08/2025", "Club L", "Club V", 0, 0)
    b = _record("b", "Domingo 10/08/2025", "Club L", "Club W", 0, 0)
    b["meta"]["dt_local"] = "Perez, Juan"                                                   # misma persona, sin tilde
    b["lineups"][0]["jugador"] = "l0, jugador"                                              # misma persona, minúsculas
    _, _, curated = _build(tmp_path, a, b)

    matches = pd.read_parquet(curated / "matches.parquet")
    assert matches["fecha_iso"].tolist() == ["2025-08-03", "2025-08-10"]
    assert matches["match_key"].iloc[0] == "2025-08-03|club l|club v"
    assert matches["dt_local_key"].nunique() == 1 and matches["dt_local_display"].iloc[0] == "Juan Pérez"

    lineups = pd.read_parquet(curated / "lineups.parquet")
    club_l = lineups[lineups["equipo"] == "Club L"]
    assert club_l[club_l["jugador"].isin(["L0, Jugador", "l0, jugador"])]["player_key"].nunique() == 1

    coaches = pd.read_parquet(curated / "coaches.parquet")
    pérez = coaches[coaches["coach_display"] == "Juan Pérez"].iloc[0]
    assert pérez["partidos"] == 2 and pérez["primera_fecha"] == "2025-08-03" and pérez["ultima_fecha"] == "2025-08-10"
    assert len(pd.read_parquet(curated / "players.parquet")) > 0


def test_el_staging_vacio_crea_todas_las_tablas(tmp_path: Path) -> None:
    staging, curated = tmp_path / "staging", tmp_path / "curated"
    staging.mkdir()

    summary = build_parquets(staging_dir=staging, curated_dir=curated)

    assert summary == {"matches": 0, "errors": 0, "warnings": 0, "players_to_review": 0}
    for name in ("matches", "goals", "lineups", "cards", "players", "coaches"):
        assert (curated / f"{name}.parquet").exists(), name


def test_el_mismo_slug_en_dos_fases_son_dos_partidos_y_no_se_mezclan(tmp_path: Path) -> None:
    ida = _record("a-b", "Domingo 03/08/2025", "Club L", "Club V", 0, 0, fase="apertura")
    vuelta = _record("a-b", "Domingo 10/08/2025", "Club L", "Club V", 0, 0, fase="clausura")
    staging, curated = tmp_path / "staging", tmp_path / "curated"
    staging.mkdir()
    for name, rec in (("apertura-a-b", ida), ("clausura-a-b", vuelta)):
        (staging / f"{name}.json").write_text(json.dumps(rec, ensure_ascii=False), encoding="utf-8")

    summary = build_parquets(staging_dir=staging, curated_dir=curated)

    matches = pd.read_parquet(curated / "matches.parquet")
    assert sorted(matches["match_uid"]) == ["apertura-a-b", "clausura-a-b"]
    assert summary["errors"] == 0 and summary["warnings"] == 0     # 11 titulares por equipo en cada uno, no 22
    assert set(pd.read_parquet(curated / "lineups.parquet")["match_uid"]) == {"apertura-a-b", "clausura-a-b"}


def test_los_alias_revisados_unen_variantes_con_letras_distintas_en_el_parquet(tmp_path: Path) -> None:
    a = _record("a", "Domingo 03/08/2025", "Club L", "Club V", 0, 0)
    b = _record("b", "Domingo 10/08/2025", "Club L", "Club W", 0, 0)
    b["lineups"][0]["jugador"] = "L0, Jugadro"                      # errata de letras: sola no se une
    staging, curated = tmp_path / "staging", tmp_path / "curated"
    staging.mkdir()
    for rec in (a, b):
        (staging / f"{rec['match_id']}.json").write_text(json.dumps(rec, ensure_ascii=False), encoding="utf-8")

    sin = build_parquets(staging_dir=staging, curated_dir=curated)
    assert sin["players_to_review"] == 1

    alias = tmp_path / "alias.csv"
    alias.write_text('club,variante,canonico\nClub L,"L0, Jugadro","L0, Jugador"\n', encoding="utf-8")
    con = build_parquets(staging_dir=staging, curated_dir=curated, player_aliases_path=alias)

    assert con["players_to_review"] == 0
    players = pd.read_parquet(curated / "players.parquet")
    assert players[players["equipo"] == "Club L"]["variantes"].str.contains("Jugadro").sum() == 1   # una sola ficha de jugador con ambas grafías


def test_un_autogol_se_valida_contra_la_alineacion_del_club_rival(tmp_path: Path) -> None:
    # el gol se acredita al local, pero lo metió un jugador del visitante: es un autogol y no hay error
    goal = {"equipo": "Club L", "jugador": "V0, Jugador", "minuto": 10, "es_autogol": True}
    summary, report, _ = _build(tmp_path, _record("a", "Domingo 03/08/2025", "Club L", "Club V", 1, 0, goals=[goal]))

    assert report.empty and summary["errors"] == 0


def test_un_autogol_de_alguien_que_no_juega_en_el_rival_sigue_siendo_error(tmp_path: Path) -> None:
    goal = {"equipo": "Club L", "jugador": "Z, Z", "minuto": 10, "es_autogol": True}
    _, report, _ = _build(tmp_path, _record("a", "Domingo 03/08/2025", "Club L", "Club V", 1, 0, goals=[goal]))

    assert "jugador_fuera_de_alineacion" in _checks(report)


def test_el_autogol_queda_marcado_y_su_jugador_se_resuelve_en_el_club_rival(tmp_path: Path) -> None:
    rec = _record("a", "Domingo 03/08/2025", "Club L", "Club V", 2, 0)
    rec["lineups"][-1].update(jugador="Pérez, Juan")                  # el último del visitante, con tilde en la alineación
    rec["goals"] = [
        {"equipo": "Club L", "jugador": "Perez, Juan", "minuto": 10, "es_autogol": True},   # sin tilde: solo se resuelve buscándolo en el rival
        {"equipo": "Club L", "jugador": "L0, Jugador", "minuto": 20},                       # staging antiguo: sin la clave `es_autogol`
    ]
    _, _, curated = _build(tmp_path, rec)

    goals = pd.read_parquet(curated / "goals.parquet").sort_values("minuto").reset_index(drop=True)

    assert goals["es_autogol"].tolist() == [True, False]
    assert goals["equipo_jugador"].tolist() == ["Club V", "Club L"]
    assert goals.loc[0, "jugador_display"] == "Juan Pérez"


def _build_two_matches(tmp_path: Path, a: dict, b: dict, **kwargs) -> tuple[dict, Path]:
    staging, curated = tmp_path / "staging", tmp_path / "curated"
    staging.mkdir()
    for rec in (a, b):
        (staging / f"{rec['match_id']}.json").write_text(json.dumps(rec, ensure_ascii=False), encoding="utf-8")
    return build_parquets(staging_dir=staging, curated_dir=curated, **kwargs), curated


def test_un_dorsal_sin_asignar_se_vacia_sin_borrar_al_jugador_ni_al_que_conserva_el_dorsal(tmp_path: Path) -> None:
    a = _record("a", "Domingo 03/08/2025", "Club L", "Club V", 0, 0)
    b = _record("b", "Domingo 10/08/2025", "Club L", "Club W", 0, 0)
    a["lineups"][0].update(jugador="Deza, Patrick", dorsal=22)       # dos personas distintas con el mismo dorsal en el club
    b["lineups"][0].update(jugador="Meza, Patrick", dorsal=22)
    sin_asignar = tmp_path / "sin_asignar.csv"
    sin_asignar.write_text('club,jugador,dorsal,evidencia\nClub L,"Deza, Patrick",22,0 minutos en la temporada\n', encoding="utf-8")

    _, curated = _build_two_matches(tmp_path, a, b, unassigned_dorsals_path=sin_asignar)

    lineups = pd.read_parquet(curated / "lineups.parquet")
    assert lineups[lineups["jugador"] == "Deza, Patrick"]["dorsal"].isna().all()
    assert (lineups[lineups["jugador"] == "Meza, Patrick"]["dorsal"] == 22).all()
    players = pd.read_parquet(curated / "players.parquet").set_index("variantes")
    assert players.loc["Deza, Patrick", "dorsales"] == "" and players.loc["Meza, Patrick", "dorsales"] == "22"


def test_solo_se_vacia_el_dorsal_indicado_porque_un_jugador_puede_llevar_otro_en_otro_partido(tmp_path: Path) -> None:
    a = _record("a", "Domingo 03/08/2025", "Club L", "Club V", 0, 0)
    b = _record("b", "Domingo 10/08/2025", "Club L", "Club W", 0, 0)
    a["lineups"][0].update(jugador="Deza, Patrick", dorsal=22)
    b["lineups"][0].update(jugador="Deza, Patrick", dorsal=7)
    sin_asignar = tmp_path / "sin_asignar.csv"
    sin_asignar.write_text('club,jugador,dorsal,evidencia\nClub L,"Deza, Patrick",22,x\n', encoding="utf-8")

    _, curated = _build_two_matches(tmp_path, a, b, unassigned_dorsals_path=sin_asignar)

    deza = pd.read_parquet(curated / "lineups.parquet").query("jugador == 'Deza, Patrick'").sort_values("match_uid")
    assert deza["dorsal"].isna().tolist() == [True, False] and deza["dorsal"].iloc[1] == 7


def test_un_partido_fuera_de_la_ventana_de_la_temporada_se_avisa_pero_no_uno_de_enero_o_febrero(tmp_path: Path) -> None:
    """Regresión: «Liga1 2025 - Definiciones» trae dos partidos de mayo de 2026 mal etiquetados."""
    a = _record("a", "Domingo 11/01/2026", "Club L", "Club V", 0, 0)      # se alarga a enero: normal
    b = _record("b", "Sábado 02/05/2026", "Club L", "Club W", 0, 0)       # no es de la temporada 2025
    _, curated = _build_two_matches(tmp_path, a, b, season=2025)

    report = pd.read_csv(curated / "quality_report.csv", encoding="utf-8-sig")
    fuera = report[report["check"] == "fecha_fuera_de_temporada"]

    assert fuera["match_uid"].tolist() == ["fase-regional-b"] and fuera.iloc[0]["severity"] == "warn"


def test_sin_temporada_no_se_comprueba_la_ventana_de_fechas(tmp_path: Path) -> None:
    a = _record("a", "Domingo 03/08/2025", "Club L", "Club V", 0, 0)
    b = _record("b", "Sábado 02/05/2026", "Club L", "Club W", 0, 0)
    _, curated = _build_two_matches(tmp_path, a, b)

    report = pd.read_csv(curated / "quality_report.csv", encoding="utf-8-sig")

    assert "fecha_fuera_de_temporada" not in set(report["check"])


def test_un_partido_resuelto_de_oficio_no_tiene_por_que_traer_los_goles_del_marcador(tmp_path: Path) -> None:
    sin_marca = _record("a", "Domingo 03/08/2025", "Club L", "Club V", 0, 3)
    de_oficio = _record("b", "Domingo 10/08/2025", "Club L", "Club W", 0, 3, walkover=True)
    _, report, curated = _build(tmp_path, sin_marca, de_oficio)

    assert set(report[report["check"] == "goles_vs_marcador"]["match_uid"]) == {"fase-regional-a"}   # solo el partido sin marca de oficio
    assert pd.read_parquet(curated / "matches.parquet").set_index("match_id")["walkover"].to_dict() == {"a": False, "b": True}


def test_un_titular_equivocado_se_senala_cuando_el_articulo_cuenta_lo_mismo_que_la_hoja(tmp_path: Path) -> None:
    """Cantolao-Santos FC: titular 2-1, pero la hoja y el artículo dan 1-2. El error de goles ya existía; ahora dice dónde mirar."""
    hoja_1_2 = [{"equipo": "Club L", "jugador": "L0, Jugador", "minuto": 10}, {"equipo": "Club V", "jugador": "V0, Jugador", "minuto": 20},
                {"equipo": "Club V", "jugador": "V1, Jugador", "minuto": 30}]
    a = _record("a", "Domingo 03/08/2025", "Club L", "Club V", 2, 1, goals=hoja_1_2, articulo_goles=[1, 2])    # artículo y hoja coinciden contra el titular
    b = _record("b", "Domingo 10/08/2025", "Club L", "Club W", 2, 1, goals=hoja_1_2, articulo_goles=[0, 3])    # el artículo no coincide con la hoja
    c = _record("c", "Domingo 17/08/2025", "Club L", "Club X", 2, 1, goals=hoja_1_2)                           # sin dato del artículo
    _, report, _ = _build(tmp_path, a, b, c)

    errores = report[report["check"] == "goles_vs_marcador"]
    pistas = {uid: "titular podría estar equivocado" in " ".join(g["detail"]) for uid, g in errores.groupby("match_uid")}
    assert pistas == {"fase-regional-a": True, "fase-regional-b": False, "fase-regional-c": False}
    assert "el artículo cuenta 1-2, igual que la hoja" in " ".join(errores[errores["match_uid"] == "fase-regional-a"]["detail"])
    assert "marcador_vs_articulo" not in set(report["check"])   # solo ayuda a interpretar un error que ya existe: no crea avisos nuevos


def test_un_jugador_excluido_desaparece_de_las_alineaciones_y_de_la_tabla_de_jugadores_sin_tocar_a_los_demas(tmp_path: Path) -> None:
    a = _record("a", "Domingo 03/08/2025", "Club L", "Club V", 0, 0)
    b = _record("b", "Domingo 10/08/2025", "Club L", "Club W", 0, 0)
    a["lineups"][0].update(jugador="Deza, Patrick", dorsal=22)
    b["lineups"][0].update(jugador="Deza, Patrick", dorsal=22)
    before = len(a["lineups"]) + len(b["lineups"])

    _, curated = _build_two_matches(tmp_path, a, b, excluded_players={("club l", "deza patrick")})

    lineups = pd.read_parquet(curated / "lineups.parquet")
    assert "Deza, Patrick" not in set(lineups["jugador"]) and len(lineups) == before - 2
    assert "Deza, Patrick" not in " ".join(pd.read_parquet(curated / "players.parquet")["variantes"])


def _penales_de(tmp_path: Path, pares: dict[str, tuple]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Reporte y `matches.parquet` de un partido por cada `{match_id: (penales_local, penales_visitante)}` (cada uno en su fecha, para que no se tomen por el mismo partido)."""
    records = [_record(mid, f"Domingo {10 + 7 * i}/08/2025", "Club L", "Club V", 0, 0, penales_local=pl, penales_visitante=pv) for i, (mid, (pl, pv)) in enumerate(pares.items())]
    _, report, curated = _build(tmp_path, *records)
    return report, pd.read_parquet(curated / "matches.parquet").set_index("match_id")


def test_una_tanda_coherente_no_da_aviso_de_penales(tmp_path: Path) -> None:
    report, matches = _penales_de(tmp_path, {"a": (3, 1), "b": (4, 5), "c": (None, None)})

    assert "penales" not in _checks(report)
    assert [(matches.loc[m, "penales_local"], matches.loc[m, "penales_visitante"]) for m in ("a", "b")] == [(3, 1), (4, 5)]


def test_los_penales_dudosos_avisan_con_severidad_warn_y_se_dejan_vacios_en_el_parquet(tmp_path: Path) -> None:
    """Solo un lado con valor, iguales o negativos: el contrato del parquet (ambas con valor o ambas nulas, nunca iguales) se cumple dejándolos vacíos, y el reporte dice cuáles y por qué."""
    report, matches = _penales_de(tmp_path, {"uno": (4, None), "iguales": (3, 3), "negativo": (-1, 2), "bien": (5, 4)})

    avisos = report[report["check"] == "penales"].set_index("match_uid")
    assert set(avisos.index) == {"fase-regional-uno", "fase-regional-iguales", "fase-regional-negativo"} and set(avisos["severity"]) == {"warn"}
    assert "solo" in avisos.loc["fase-regional-uno", "detail"] and "iguales" in avisos.loc["fase-regional-iguales", "detail"] and "negativ" in avisos.loc["fase-regional-negativo", "detail"]
    for dudoso in ("uno", "iguales", "negativo"):
        assert pd.isna(matches.loc[dudoso, "penales_local"]) and pd.isna(matches.loc[dudoso, "penales_visitante"]), dudoso
    assert (matches.loc["bien", "penales_local"], matches.loc["bien", "penales_visitante"]) == (5, 4)
    assert {c for c in report["check"] if c != "penales"} == set()   # nada más se rompió


def test_audit_sin_columnas_de_penales_no_falla() -> None:
    """Quien llama a `audit` con una tabla de partidos anterior a las columnas de penales (otras pruebas, otros datos) sigue funcionando."""
    from gronestats.scrapers.dechalaca.quality import audit

    matches = pd.DataFrame([{"match_uid": "f-a", "local": "L", "visitante": "V", "goles_local": 0, "goles_visitante": 0, "fecha": "x", "fecha_iso": "2025-08-03", "dia_semana_ok": True,
                             "match_key": "k", "dt_local_key": "a", "dt_visitante_key": "b"}])
    empty = pd.DataFrame(columns=["match_uid", "equipo", "player_key", "jugador", "es_titular", "min_entra", "min_sale", "dorsal", "nota", "tipo"])

    assert "penales" not in set(audit(matches, empty, empty, empty)["check"])
