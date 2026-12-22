from __future__ import annotations

import re
from pathlib import Path

import duckdb
import pandas as pd

from gronestats.scrapers.dechalaca.competitions import LEAGUES
from gronestats.web_bundle import competitions_schema as cs
from gronestats.web_bundle.schema import major

EXPECTED_TABLES = {
    "competitions", "phases", "groups", "group_teams", "teams", "matches", "goals", "lineups", "cards",
    "coaches", "coach_matches", "standings", "known_gaps", "player_ids", "release_log",
}
DTYPES = {"string", "Int64", "boolean", "float64"}


def test_el_bundle_trae_las_quince_tablas_del_diseno() -> None:
    assert set(cs.COMPETITION_TABLES) == EXPECTED_TABLES


def test_la_clave_de_cada_tabla_son_columnas_de_ella() -> None:
    for name, spec in cs.COMPETITION_TABLES.items():
        assert set(spec.key) <= set(spec.columns), name
        assert len(set(spec.columns)) == len(spec.columns), f"{name} repite columnas"


def test_cada_columna_tiene_un_tipo_conocido_y_ninguna_se_llama_group() -> None:
    for name, spec in cs.COMPETITION_TABLES.items():
        assert list(cs.COLUMN_TYPES[name]) == list(spec.columns), name   # los tipos siguen el orden de las columnas
        assert set(cs.COLUMN_TYPES[name].values()) <= DTYPES, name
        assert "group" not in spec.columns, f"{name}: `group` es palabra reservada de SQL; se llama group_key"


def test_la_version_es_1_7_0() -> None:
    assert cs.COMPETITIONS_SCHEMA_VERSION == "1.7.0" and major(cs.COMPETITIONS_SCHEMA_VERSION) == 1   # 1.7.0: tabla `player_ids` (1.6.0: `lineups.seq`; 1.5.0: el resultado en mesa; 1.4.0: `result_note`; 1.3.0: `home_pens` y `away_pens`); un cambio menor no rompe a la API


def test_player_ids_trae_el_id_y_la_confianza_de_cada_jugador_con_clave_liga_temporada_club_jugador() -> None:
    assert cs.COLUMN_TYPES["player_ids"] == {"liga": "string", "season": "Int64", "club_key": "string", "player_key": "string", "player_id": "Int64", "confidence": "string"}
    assert cs.COMPETITION_TABLES["player_ids"].key == ("liga", "season", "club_key", "player_key")
    assert cs.PLAYER_ID_CONFIDENCES == ("alta", "media")


def test_player_ids_es_la_unica_tabla_que_la_api_puede_no_encontrar_en_un_release() -> None:
    """Un release 1.6.0 sigue sirviéndose sin ella (todas las fotos en null): por eso es opcional para quien lee, aunque el constructor siempre la escribe."""
    assert cs.OPTIONAL_COMPETITION_TABLES == frozenset({"player_ids"}) and cs.OPTIONAL_COMPETITION_TABLES <= set(cs.COMPETITION_TABLES)


def test_lineups_trae_el_lugar_en_la_lista_como_entero_anulable_al_final_y_fuera_de_la_clave() -> None:
    assert list(cs.COLUMN_TYPES["lineups"])[-1] == "seq" and cs.COLUMN_TYPES["lineups"]["seq"] == "Int64"
    assert "seq" in cs.COMPETITION_TABLES["lineups"].columns and "seq" not in cs.COMPETITION_TABLES["lineups"].key


def test_matches_trae_la_tanda_de_penales_como_enteros_anulables_junto_al_marcador() -> None:
    columns = list(cs.COLUMN_TYPES["matches"])
    assert columns[columns.index("away_score") + 1:columns.index("away_score") + 3] == ["home_pens", "away_pens"]
    assert cs.COLUMN_TYPES["matches"]["home_pens"] == cs.COLUMN_TYPES["matches"]["away_pens"] == "Int64"
    assert "home_pens" in cs.COMPETITION_TABLES["matches"].columns and "home_pens" not in cs.COMPETITION_TABLES["matches"].key


def test_matches_trae_la_nota_del_resultado_como_texto_anulable_antes_del_resultado_en_mesa() -> None:
    columns = list(cs.COLUMN_TYPES["matches"])
    assert columns[-5] == "result_note" and cs.COLUMN_TYPES["matches"]["result_note"] == "string"
    assert "result_note" in cs.COMPETITION_TABLES["matches"].columns and "result_note" not in cs.COMPETITION_TABLES["matches"].key


def test_matches_trae_el_resultado_en_mesa_como_cuatro_enteros_anulables_al_final() -> None:
    scores = ["field_home_score", "field_away_score", "official_home_score", "official_away_score"]
    assert list(cs.COLUMN_TYPES["matches"])[-4:] == scores
    assert all(cs.COLUMN_TYPES["matches"][column] == "Int64" for column in scores)
    assert all(column in cs.COMPETITION_TABLES["matches"].columns and column not in cs.COMPETITION_TABLES["matches"].key for column in scores)


def test_las_ligas_apuntan_a_las_carpetas_de_dechalaca_y_las_temporadas_por_defecto_son_las_aprobadas() -> None:
    assert cs.LIGAS == {"liga-2": "Liga 2 Peru", "liga-3": "Liga 3 Peru"}
    assert set(cs.LIGAS.values()) <= set(LEAGUES.values())
    assert cs.DEFAULT_SEASONS == {"liga-2": (2023, 2024, 2025, 2026), "liga-3": (2025, 2026)}
    assert set(cs.LIGA_NAMES) == set(cs.LIGAS)


def test_los_nombres_de_fase_cubren_las_fases_de_dechalaca_de_esas_ligas() -> None:
    fases = {"general", "apertura", "clausura", "fase-zonal", "fase-regional", "fase-grupos", "fase-final", "reducido", "definiciones"}
    assert fases <= set(cs.PHASE_NAMES)
    assert cs.PHASE_NAMES["reducido"] == cs.PHASE_NAMES["definiciones"] == "Play-offs"
    assert cs.PHASE_NAMES["fase-zonal"] == cs.PHASE_NAMES["fase-regional"] == "Fase regional"


def test_la_paleta_son_colores_oscuros_para_que_el_texto_blanco_del_escudo_se_lea() -> None:
    assert len(cs.PALETTE) >= 8 and len(set(cs.PALETTE)) == len(cs.PALETTE)
    for color in cs.PALETTE:
        assert re.fullmatch(r"#[0-9a-f]{6}", color), color
        r, g, b = (int(color[i:i + 2], 16) / 255 for i in (1, 3, 5))
        assert 0.2126 * r + 0.7152 * g + 0.0722 * b < 0.35, f"{color} es demasiado claro"


def test_las_tablas_de_origen_traen_las_columnas_que_lee_el_constructor() -> None:
    assert set(cs.SOURCE_COLUMNS) == {"matches", "goals", "lineups", "cards", "coaches"}
    assert {"match_uid", "match_key", "fase", "fecha_iso", "local", "visitante", "goles_local", "goles_visitante", "walkover", "dt_local_key", "dt_visitante_key"} <= set(cs.SOURCE_COLUMNS["matches"])
    assert {"equipo", "equipo_jugador", "es_autogol", "minuto", "player_key"} <= set(cs.SOURCE_COLUMNS["goals"])
    assert {"es_titular", "min_entra", "min_sale", "nota", "dorsal"} <= set(cs.SOURCE_COLUMNS["lineups"])


def test_las_columnas_de_penales_del_curado_son_opcionales_y_no_estan_entre_las_obligatorias() -> None:
    """Las temporadas que aún no se reprocesaron no las traen: el constructor las trata como nulas. Por eso no van en `SOURCE_COLUMNS`, que el contrato exige completas."""
    assert cs.OPTIONAL_SOURCE_COLUMNS == {"matches": ("penales_local", "penales_visitante")}
    assert not set(cs.OPTIONAL_SOURCE_COLUMNS["matches"]) & set(cs.SOURCE_COLUMNS["matches"])


def test_las_tablas_se_abren_como_vistas_de_duckdb_sin_chocar_con_palabras_reservadas(tmp_path: Path) -> None:
    con = duckdb.connect(":memory:")
    for name, types in cs.COLUMN_TYPES.items():
        frame = pd.DataFrame({column: pd.Series(dtype=dtype) for column, dtype in types.items()})
        path = tmp_path / f"{name}.parquet"
        frame.to_parquet(path, index=False)
        con.execute(f"CREATE VIEW {name} AS SELECT * FROM read_parquet('{path.as_posix()}')")
        assert con.execute(f"SELECT count(*) FROM {name}").fetchone() == (0,), name
    assert con.execute("SELECT count(*) FROM groups WHERE group_key = 'x'").fetchone() == (0,)
