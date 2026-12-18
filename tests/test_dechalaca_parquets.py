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


def test_los_alias_de_clubes_unifican_las_variantes_en_todas_las_tablas_y_los_jugadores_no_se_parten(tmp_path: Path) -> None:
    staging, curated = tmp_path / "staging", tmp_path / "curated"
    staging.mkdir()

    def jugador(equipo: str, nombre: str, dorsal: int) -> dict:
        return {"equipo": equipo, "jugador": nombre, "dorsal": dorsal, "posicion": None, "es_titular": True, "min_entra": None, "min_sale": None, "nota": 12.0}

    def partido(slug: str, fecha: str, local: str, visitante: str, goles_local: int, goles_visitante: int, goals: list[dict]) -> dict:
        return {
            "match_id": slug, "fase": "fase-regional", "url": "u", "local": local, "visitante": visitante, "goles_local": goles_local, "goles_visitante": goles_visitante,
            "static_goals": [], "meta": {"fecha": fecha, "arbitro": "A", "estadio": "E", "dt_local": "DT A", "dt_visitante": "DT B"}, "goals": goals,
            "lineups": [jugador(local, "Torres, Whilder", 1), jugador(visitante, "Quispe, Ana", 2)], "cards": [{"equipo": local, "jugador": "Torres, Whilder", "tipo": "amarilla", "minuto": 10}],
        }

    registros = [
        # el mismo club escrito de dos formas en dos partidos; un autogol de `Pacifico` que se acredita al rival
        partido("aurich-pacifico", "Domingo 03/08/2025", "Aurich", "Pacifico", 1, 0, [{"equipo": "Aurich", "jugador": "Quispe, Ana", "minuto": 5, "es_autogol": True}]),
        partido("juan-aurich-pacifico-fc", "Domingo 10/08/2025", "Juan Aurich", "Pacífico FC", 0, 0, []),
    ]
    for rec in registros:
        (staging / f"{rec['match_id']}.json").write_text(json.dumps(rec, ensure_ascii=False), encoding="utf-8")

    build_parquets(staging_dir=staging, curated_dir=curated, club_aliases={"aurich": "Juan Aurich", "pacifico": "Pacífico FC"})

    matches = pd.read_parquet(curated / "matches.parquet")
    assert set(matches["local"]) == {"Juan Aurich"} and set(matches["visitante"]) == {"Pacífico FC"}
    assert "|juan aurich|pacifico fc" in matches["match_key"].iloc[0]
    for name in ("lineups", "cards"):
        assert set(pd.read_parquet(curated / f"{name}.parquet")["equipo"]) <= {"Juan Aurich", "Pacífico FC"}, name
    goals = pd.read_parquet(curated / "goals.parquet")
    assert goals.loc[0, "equipo"] == "Juan Aurich" and goals.loc[0, "equipo_jugador"] == "Pacífico FC"   # el autogol lo mete un jugador del rival
    players = pd.read_parquet(curated / "players.parquet")
    assert players[players["equipo"] == "Juan Aurich"]["partidos"].tolist() == [2]   # un solo jugador, no uno por variante del club
    report = pd.read_csv(curated / "quality_report.csv", encoding="utf-8-sig")
    assert "jugador_fuera_de_alineacion" not in set(report["check"])


def test_el_alias_de_tecnico_une_grafias_de_un_club_y_no_toca_a_otro_club(tmp_path: Path) -> None:
    from gronestats.scrapers.dechalaca.normalize import load_coach_aliases

    staging, curated = tmp_path / "staging", tmp_path / "curated"
    staging.mkdir()

    def partido(slug: str, fecha: str, local: str, dt_local: str) -> dict:
        return {"match_id": slug, "fase": "fase-regional", "url": "u", "local": local, "visitante": "Rival", "goles_local": 0, "goles_visitante": 0, "static_goals": [],
                "meta": {"fecha": fecha, "arbitro": "A", "estadio": "E", "dt_local": dt_local, "dt_visitante": "DT R"}, "goals": [], "lineups": [], "cards": []}

    for rec in (partido("a", "Domingo 26/07/2026", "Corazón de León", "Góngora"), partido("b", "Domingo 02/08/2026", "Corazón de León", "Góngora, Guido"),
                partido("c", "Domingo 09/08/2026", "Otro Club", "Góngora")):
        (staging / f"{rec['match_id']}.json").write_text(json.dumps(rec, ensure_ascii=False), encoding="utf-8")
    alias = tmp_path / "tecnicos.csv"
    alias.write_text('club,variante,canonico,evidencia\nCorazón de León,Góngora,"Góngora, Guido",mismo club\n', encoding="utf-8")
    assert load_coach_aliases(alias) == {("corazon de leon", "gongora"): ("gongora guido", "Guido Góngora")}

    build_parquets(staging_dir=staging, curated_dir=curated, coach_aliases=load_coach_aliases(alias))

    matches = pd.read_parquet(curated / "matches.parquet").set_index("match_id")
    assert matches.loc["a", "dt_local_key"] == matches.loc["b", "dt_local_key"] == "gongora guido"
    assert matches.loc["a", "dt_local_display"] == "Guido Góngora"
    assert matches.loc["c", "dt_local_key"] == "gongora"   # otro club: no se toca
    assert sorted(pd.read_parquet(curated / "coaches.parquet")["coach_key"]) == ["dt r", "gongora", "gongora guido"]


def test_matches_parquet_trae_los_penales_pobladas_si_hay_tanda_y_nulas_si_no_y_en_su_lugar(tmp_path: Path) -> None:
    staging, curated = tmp_path / "staging", tmp_path / "curated"
    _write_staging(staging)   # sin las claves de penales: un staging anterior a esta función
    conpenales = {
        "match_id": "mannucci-comercio", "fase": "definiciones", "url": "u2", "local": "Mannucci", "visitante": "Comercio", "goles_local": 2, "goles_visitante": 2, "static_goals": [],
        "meta": {"fecha": "Martes 08/12/2026"}, "goals": [], "lineups": [], "cards": [], "penales_local": 3, "penales_visitante": 1,
        "tanda": [{"equipo": "Mannucci", "orden": 1, "jugador": "Aparicio, Koichi", "resultado": "Convertido"}],
    }
    (staging / "definiciones-mannucci-comercio.json").write_text(json.dumps(conpenales, ensure_ascii=False), encoding="utf-8")

    build_parquets(staging_dir=staging, curated_dir=curated)

    matches = pd.read_parquet(curated / "matches.parquet")
    columnas = list(matches.columns)
    assert columnas[columnas.index("goles_visitante") + 1:columnas.index("goles_visitante") + 3] == ["penales_local", "penales_visitante"]
    assert str(matches["penales_local"].dtype) == "Int64" and str(matches["penales_visitante"].dtype) == "Int64"
    por_partido = matches.set_index("match_id")
    assert (por_partido.loc["mannucci-comercio", "penales_local"], por_partido.loc["mannucci-comercio", "penales_visitante"]) == (3, 1)
    assert pd.isna(por_partido.loc["alianza-lima-b-boys-b", "penales_local"]) and pd.isna(por_partido.loc["alianza-lima-b-boys-b", "penales_visitante"])
    assert "tanda" not in columnas   # el detalle de los cobros se queda en el staging: el parquet solo lleva los totales


def test_matches_parquet_vacio_tambien_trae_las_columnas_de_penales(tmp_path: Path) -> None:
    staging, curated = tmp_path / "staging", tmp_path / "curated"
    staging.mkdir()

    build_parquets(staging_dir=staging, curated_dir=curated)

    matches = pd.read_parquet(curated / "matches.parquet")
    assert len(matches) == 0 and str(matches["penales_local"].dtype) == "Int64" and str(matches["penales_visitante"].dtype) == "Int64"
