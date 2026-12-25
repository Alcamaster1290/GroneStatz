"""Casos de oro de los movimientos de clubes, leídos de los CSV reales que están en git (sin bundle ni datos fuera del repo).

Cada caso es una fila que ya se verificó con su fuente: si alguien la borra o la cambia, esta prueba lo dice. Las reglas estructurales valen para todas las filas del archivo.
"""

from __future__ import annotations

import re
from pathlib import Path

import pandas as pd
import pytest

from gronestats.analysis.club_movements import MID_TOURNAMENT, SOURCE_NAMES, load_identity, load_movement_exceptions, load_movements, load_registry

DATA = Path(__file__).resolve().parents[1] / "docs" / "recursos-dashboard" / "datos-de-apoyo"

BINACIONAL, JUAN_AURICH, UNION_HUARAL, MUNICIPAL = "275839", "2303", "5284", "7031"
ALFONSO_UGARTE, RAUKER, SAN_MARCOS = "411450", "1092534", "511208"
DEFENSOR_ARGUEDAS, SPORTING_COMPANY, CORAZON_DE_LEON = "1121507", "1106447", "1106442"
SPORT_BOYS, UNION_MINAS, ADA_CAJABAMBA = "2312", "1207303", "ada-cajabamba"

# (club_id, liga, temporada, tipo, momento, desde_liga, hacia_liga)
GOLDEN = [
    pytest.param(BINACIONAL, "liga-1", 2023, "descenso", "fin_de_temporada", "liga-1", "liga-2", id="binacional-desciende-2023"),
    pytest.param(BINACIONAL, "liga-1", 2025, "reposicion", "antes_del_torneo", "liga-2", "liga-1", id="binacional-repuesto-2025"),
    pytest.param(BINACIONAL, "liga-1", 2025, "expulsion", "a_mitad_de_torneo", "liga-1", "liga-2", id="binacional-expulsado-2025"),
    pytest.param(BINACIONAL, "liga-2", 2026, "reposicion", "antes_del_torneo", "liga-1", "liga-2", id="binacional-repuesto-en-liga-2-2026"),
    pytest.param(BINACIONAL, "liga-2", 2026, "descenso", "fin_de_temporada", "liga-2", "liga-3", id="binacional-desciende-2026"),
    pytest.param(JUAN_AURICH, "liga-2", 2024, "descenso_administrativo", "antes_del_torneo", "liga-2", "liga-3", id="juan-aurich-descenso-administrativo-2024"),
    pytest.param(UNION_HUARAL, "liga-2", 2024, "descenso_administrativo", "antes_del_torneo", "liga-2", "liga-3", id="union-huaral-descenso-administrativo-2024"),
    pytest.param(MUNICIPAL, "liga-2", 2024, "licencia_revocada", "a_mitad_de_torneo", "liga-2", "liga-3", id="municipal-licencia-revocada-2024"),
    pytest.param(MUNICIPAL, "liga-3", 2026, "descalificacion", "antes_del_torneo", "liga-3", "fuera", id="municipal-descalificado-2026"),
    pytest.param(ALFONSO_UGARTE, "liga-2", 2023, "descalificacion", "a_mitad_de_torneo", "liga-2", "fuera", id="alfonso-ugarte-descalificado-2023"),
    pytest.param(RAUKER, "liga-3", 2025, "descalificacion", "a_mitad_de_torneo", "liga-3", "fuera", id="rauker-descalificado-2025"),
    pytest.param(SAN_MARCOS, "liga-2", 2026, "retiro", "a_mitad_de_torneo", "liga-2", "fuera", id="fc-san-marcos-retirado-2026"),
    pytest.param(DEFENSOR_ARGUEDAS, "liga-3", 2026, "expulsion", "a_mitad_de_torneo", "liga-3", "fuera", id="defensor-arguedas-expulsado-2026"),
    pytest.param(SPORTING_COMPANY, "liga-3", 2026, "expulsion", "a_mitad_de_torneo", "liga-3", "fuera", id="sporting-company-expulsado-2026"),
    pytest.param(SPORTING_COMPANY, "liga-3", 2026, "reposicion", "a_mitad_de_torneo", "fuera", "liga-3", id="sporting-company-repuesto-2026"),
    pytest.param(CORAZON_DE_LEON, "liga-3", 2026, "descalificacion", "a_mitad_de_torneo", "liga-3", "fuera", id="corazon-de-leon-descalificado-2026"),
    pytest.param(SPORT_BOYS, "liga-1", 2027, "suspendido", "antes_del_torneo", "liga-1", "liga-1", id="sport-boys-suspendido-2027"),
    pytest.param(BINACIONAL, "liga-1", 2027, "suspendido", "antes_del_torneo", "liga-2", "liga-1", id="binacional-suspendido-2027"),
    pytest.param(ADA_CAJABAMBA, "liga-2", 2027, "ingreso", "antes_del_torneo", "copa-peru", "liga-2", id="ada-cajabamba-sube-de-la-copa-peru-2027"),
    pytest.param(UNION_MINAS, "liga-2", 2026, "ingreso", "antes_del_torneo", "copa-peru", "liga-2", id="union-minas-sube-de-la-copa-peru-2026"),
]

# Las filas que dicen que el club subió por ser campeón o subcampeón de la Copa Perú: llegan desde «copa-peru» (la web las pone en «Llegaron por ascenso»).
# Las de semifinalistas, mejores por región, «Segundo de la Finalísima» (redacción distinta, se deja para revisar) y filiales siguen desde «fuera».
COPA_PERU_CHAMPIONS = {
    ("458584", "liga-1", 2023), ("511207", "liga-2", 2024), ("511208", "liga-2", 2024), ("1082001", "liga-2", 2025), ("1082002", "liga-2", 2025), (UNION_MINAS, "liga-2", 2026),
    (ADA_CAJABAMBA, "liga-2", 2027),
}

BINACIONAL_EXPELLED_MATCHES = ["14088087", "14107591", "14186610", "14199321", "14289289"]
IDENTITY = {
    "ucv-moquegua": "492848",  # UCV Moquegua pasó a ser Deportivo Moquegua
    "fcr-san-antonio": SPORTING_COMPANY,
    "construccion-civil": "1092537",  # Ucayali FC
    "juventud-alfa": "1229164",  # Valle Sagrado FC
    "alto-rendimiento": CORAZON_DE_LEON,
}


@pytest.fixture(scope="module")
def movements() -> pd.DataFrame:
    return load_movements(DATA / "movimientos_clubes.csv")


@pytest.fixture(scope="module")
def identity() -> pd.DataFrame:
    return load_identity(DATA / "club_identidad.csv")


@pytest.mark.parametrize("club, liga, season, tipo, momento, desde, hacia", GOLDEN)
def test_the_golden_row_is_in_the_csv_exactly_once_and_with_its_confidence(movements, club, liga, season, tipo, momento, desde, hacia) -> None:
    found = movements[(movements["club_id"] == club) & (movements["liga"] == liga) & (movements["temporada"] == season) & (movements["tipo"] == tipo)]

    assert len(found) == 1, f"falta o se repite {club} · {liga} {season} · {tipo}"
    row = found.iloc[0]
    assert (row["momento"], row["desde_liga"], row["hacia_liga"]) == (momento, desde, hacia)
    assert row["confianza"] in ("alta", "media")


def test_binacional_was_expelled_in_2025_with_exactly_its_five_cancelled_matches(movements) -> None:
    row = movements[(movements["club_id"] == BINACIONAL) & (movements["liga"] == "liga-1") & (movements["temporada"] == 2025) & (movements["tipo"] == "expulsion")].iloc[0]

    assert row["partidos_afectados"].split("; ") == BINACIONAL_EXPELLED_MATCHES


def test_the_two_administrative_relegations_of_2024_are_dated_before_the_tournament(movements) -> None:
    rows = movements[movements["tipo"] == "descenso_administrativo"]
    of_2024 = rows[(rows["temporada"] == 2024) & (rows["club_id"].isin([JUAN_AURICH, UNION_HUARAL]))]

    assert sorted(of_2024["club_id"]) == sorted([JUAN_AURICH, UNION_HUARAL])
    assert set(of_2024["momento"]) == {"antes_del_torneo"} and set(of_2024["liga"]) == {"liga-2"}


def test_the_identity_map_has_its_five_renamed_clubs_with_their_stable_ids(identity) -> None:
    assert dict(zip(identity["club_key"], identity["club_id"])) == IDENTITY
    assert identity["nota"].str.strip().ne("").all()  # cada unión dice por qué


def test_every_mapped_club_id_is_a_team_id(identity) -> None:
    assert all(club.isdigit() for club in identity["club_id"])  # los cinco ids son team_id de SofaScore, no claves de texto


# --- reglas estructurales sobre todas las filas -------------------------------------------------------------------------------------------------

def test_no_published_row_has_low_confidence(movements) -> None:
    assert not (movements["confianza"] == "baja").any()


def test_every_row_cites_at_least_one_http_source(movements) -> None:
    missing = movements[~movements["fuentes"].str.contains(r"https?://\S+", regex=True)]

    assert missing.empty, list(zip(missing["club_id"], missing["liga"], missing["temporada"], missing["tipo"]))


def test_every_mid_tournament_exit_cites_its_matches(movements) -> None:
    mid = movements[movements["tipo"].isin(MID_TOURNAMENT) & (movements["momento"] == "a_mitad_de_torneo")]
    empty = mid[mid["partidos_afectados"].str.strip() == ""]

    assert len(mid) >= 8  # los ocho retiros, expulsiones, descalificaciones y licencias a mitad de torneo que ya hay
    assert empty.empty, list(zip(empty["club_id"], empty["liga"], empty["temporada"], empty["tipo"]))


def test_no_reason_names_the_data_source_even_written_differently(movements) -> None:
    squashed = movements["motivo"].map(lambda text: re.sub(r"[\s.\-]", "", text.lower()))
    named = movements[squashed.map(lambda text: any(name in text for name in SOURCE_NAMES))]

    assert named.empty, list(zip(named["club_id"], named["motivo"]))


def test_every_row_has_a_reason_and_a_published_confidence(movements) -> None:
    assert (movements["motivo"].str.strip() != "").all()
    assert set(movements["confianza"]) <= {"alta", "media"}


# --- ronda 3: suspendidos, Copa Perú y registro de clubes -------------------------------------------------------------------------------------

def test_exactly_the_copa_peru_champions_and_runners_up_arrive_from_copa_peru(movements) -> None:
    from_copa = movements[movements["desde_liga"] == "copa-peru"]

    assert set(zip(from_copa["club_id"], from_copa["liga"], from_copa["temporada"])) == COPA_PERU_CHAMPIONS
    assert set(from_copa["tipo"]) == {"ingreso"} and (from_copa["liga"] == from_copa["hacia_liga"]).all()


def test_the_2027_suspensions_are_the_two_disputed_liga_1_places(movements) -> None:
    suspended = movements[movements["tipo"] == "suspendido"]

    assert sorted(suspended["club_id"]) == sorted([SPORT_BOYS, BINACIONAL])
    assert set(suspended["liga"]) == {"liga-1"} and set(suspended["temporada"]) == {2027} and set(suspended["confianza"]) == {"media"}


def test_the_csv_keeps_crlf_and_twelve_fields_per_row() -> None:
    raw = (DATA / "movimientos_clubes.csv").read_bytes()

    assert raw.startswith(b"\xef\xbb\xbf") and raw.count(b"\n") == raw.count(b"\r\n")
    frame = pd.read_csv(DATA / "movimientos_clubes.csv", dtype=str, keep_default_na=False, encoding="utf-8-sig")
    assert frame.shape[1] == 12  # una coma sin comillas en el motivo partiría la fila


def test_each_accepted_crosscheck_exception_names_an_existing_promotion_and_says_why(movements) -> None:
    exceptions = load_movement_exceptions(DATA / "movimientos_excepciones.csv")
    keys = set(zip(movements["club_id"], movements["liga"], movements["temporada"], movements["tipo"]))

    assert set(zip(exceptions["club_id"], exceptions["liga"], exceptions["season"], exceptions["tipo"])) == {
        ("213609", "liga-2", 2023, "ascenso"),  # campeón de la Liga 2 2023: la final del reducido decidía el otro ascenso
        ("511206", "liga-2", 2024, "ascenso"),  # subcampeón 2024: ascendían los dos finalistas
        ("1093205", "liga-3", 2025, "ascenso"),  # subcampeón de Liga 3 2025: subió por un play-off con la Copa Perú que el paquete no trae
    }
    assert all((r.club_id, r.liga, r.season, r.tipo) in keys for r in exceptions.itertuples())
    assert not exceptions["motivo"].map(lambda text: any(name in re.sub(r"[\s.\-]", "", text.lower()) for name in SOURCE_NAMES)).any()


def _row(movements: pd.DataFrame, club: str, liga: str, season: int, tipo: str) -> pd.Series:
    found = movements[(movements["club_id"] == club) & (movements["liga"] == liga) & (movements["temporada"] == season) & (movements["tipo"] == tipo)]
    assert len(found) == 1
    return found.iloc[0]


def test_the_2026_liga_2_promotions_cite_their_own_matches(movements) -> None:
    usm, mannucci = _row(movements, "5282", "liga-2", 2026, "ascenso"), _row(movements, "252245", "liga-2", 2026, "ascenso")

    assert "carlos-mannucci-vencio-a-ada-jaen" not in usm["fuentes"] and "san-martin" in usm["fuentes"]  # la fuente de USM era el artículo del partido de Mannucci
    assert "4-1" in usm["motivo"] and "global 4-2" in usm["motivo"]
    assert "segundo ascenso" in mannucci["motivo"] and "subcampeonato" not in mannucci["motivo"]


def test_the_reviewed_2026_rows_say_what_was_and_was_not_confirmed(movements) -> None:
    stein = _row(movements, "335037", "liga-3", 2026, "descenso")
    san_marcos = _row(movements, "511208", "liga-2", 2026, "retiro")
    juventus = _row(movements, "1098357", "liga-3", 2026, "descenso")
    corazon = _row(movements, "1106442", "liga-3", 2026, "descalificacion")

    assert "013-LINFA-CD-2026" in stein["motivo"] and "por posición" in stein["motivo"]  # la apelación prosperó: bajó por la tabla, no por la sanción
    assert (san_marcos["hacia_liga"], san_marcos["confianza"]) == ("fuera", "media") and "no consta" in san_marcos["motivo"]
    assert juventus["fecha"] == "2026-09-23" and "no consta" in juventus["motivo"]
    assert "Puerto Maldonado" in corazon["motivo"] and "no consta" in corazon["motivo"].lower()
    for row in (stein, san_marcos, juventus, corazon):
        urls = [part.split(" ")[0] for part in row["fuentes"].split(" | ")]
        assert len(urls) == len(set(urls)), "una fuente repetida"


def test_the_registry_has_ada_cajabamba_without_a_crest_and_every_registered_club_has_a_movement(movements) -> None:
    registry = load_registry(DATA / "clubes_registro.csv")

    ada = registry[registry["club_id"] == ADA_CAJABAMBA].iloc[0]
    assert (ada["nombre"], ada["crest_id"]) == ("ADA Cajabamba", "")
    assert set(registry["club_id"]) <= set(movements["club_id"])  # un club del registro está porque algún movimiento lo nombra
