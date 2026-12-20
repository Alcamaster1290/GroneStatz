"""Los resultados cambiados en mesa (``cancha`` y ``oficial`` de ``partidos_motivos.csv``) cuadran con los ajustes de tabla (``competiciones_ajustes_tabla.csv``).

En Liga 2 y 3 ``matches.home_score/away_score`` es el resultado de cancha y la tabla usa el oficial con filas de ajuste que cambian los resultados (``pg``, ``pe``, ``pp``, ``gf``, ``gc`` y
``puntos``). Para cada partido con resultado en mesa cuyo guardado es el de cancha (no es walkover), las filas de ajuste que cambian resultados de sus dos clubes en su fase y grupo deben sumar
exactamente el paso de cancha a oficial (G/E/P, goles a favor y en contra y puntos). Al revés también: ninguna fila de ajuste que cambia resultados queda sin un partido que la explique.

Una diferencia que el repositorio ya documenta es una excepción de esta prueba, con su motivo, y no se esconde: la prueba comprueba que la excepción sigue siendo cierta (la tabla de verdad no la
lleva) y que el archivo de ajustes sigue explicándola. Se omite donde no hay release de competiciones (``gronestats/data`` no está versionado).
"""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path

import pandas as pd
import pytest

from gronestats.web_bundle.competitions_structure import load_adjustments, slugify
from gronestats.web_bundle.match_notes import NOTES_FILE, load_match_notes

ROOT = Path(__file__).resolve().parents[1]
SUPPORT = ROOT / "docs" / "recursos-dashboard" / "datos-de-apoyo"
COMPETITIONS = ROOT / "gronestats" / "data" / "competiciones" / "web" / "current"
COUNTERS = ("pg", "pe", "pp", "gf", "gc", "puntos")

pytestmark = pytest.mark.skipif(not (COMPETITIONS / "matches.parquet").exists(), reason="no hay release de competiciones en este árbol")

Key = tuple[str, int, str, str, str]    # (liga, temporada, fase, grupo, club)

# Lo que el repositorio ya sabe que no cuadra y por qué. Cada entrada debe seguir siendo cierta (ver ``test_la_excepcion_documentada...``).
EXCEPTIONS: dict[Key, str] = {
    ("liga-2", 2023, "general", "fase-regular", "ayacucho-fc"): (
        "Liga 2 2023, Alfonso Ugarte-Ayacucho (1-1 jugado, 0-3 oficial): el archivo de ajustes lleva la fila de Alfonso Ugarte (-1 punto) y NO la de Ayacucho (+2). Alfonso Ugarte descendió "
        "administrativamente por dos walkovers y la tabla de Wikipedia en inglés no suma esos 2 puntos a Ayacucho: el partido se considera anulado, sin puntos para Ayacucho (decisión de Alvaro, 2026-12-20; "
        "su nota dice «Partido anulado» y lo dice la propia fila de Alfonso Ugarte)."
    ),
}


def _line(own: int, other: int) -> dict[str, int]:
    return {"pg": int(own > other), "pe": int(own == other), "pp": int(own < other), "gf": own, "gc": other, "puntos": 3 if own > other else 1 if own == other else 0}


def _delta(field: tuple[int, int], official: tuple[int, int], side: str) -> dict[str, int]:
    """Lo que cambia en la línea de un club al pasar de cancha a oficial (``side`` es ``home`` o ``away``)."""
    flip = side == "away"
    before = _line(*(field[::-1] if flip else field))
    after = _line(*(official[::-1] if flip else official))
    return {counter: after[counter] - before[counter] for counter in COUNTERS}


def _add(total: dict[str, int], delta: dict[str, int]) -> None:
    for counter in COUNTERS:
        total[counter] += delta[counter]


@pytest.fixture(scope="module")
def world():
    matches = pd.read_parquet(COMPETITIONS / "matches.parquet")
    notes, errors = load_match_notes(SUPPORT / NOTES_FILE)
    assert errors == []
    by_slug = matches.set_index(["liga", "season", "slug"])
    # los partidos de Liga 2 y 3 con resultado en mesa cuyo guardado es el de cancha: no son walkover
    played = [note for note in notes if note.has_override and note.liga != "liga-1" and not bool(by_slug.loc[(note.liga, note.season, note.match), "walkover"])]
    expected: dict[Key, dict[str, int]] = defaultdict(lambda: dict.fromkeys(COUNTERS, 0))
    where: dict[Key, list[str]] = defaultdict(list)
    for note in played:
        row = by_slug.loc[(note.liga, note.season, note.match)]
        assert (int(row["home_score"]), int(row["away_score"])) == note.field_score, note.match                      # el guardado es el de cancha
        for side, club in (("home", row["home_key"]), ("away", row["away_key"])):
            key = (note.liga, note.season, row["phase"], row["group_key"], club)
            _add(expected[key], _delta(note.field_score, note.official_score, side))
            where[key].append(note.match)
    adjustments = load_adjustments(SUPPORT / "competiciones_ajustes_tabla.csv", SUPPORT / "dechalaca_alias_clubes.csv")
    changing = adjustments[(adjustments[["pg", "pe", "pp"]] != 0).any(axis=1)]
    actual: dict[Key, dict[str, int]] = defaultdict(lambda: dict.fromkeys(COUNTERS, 0))
    for row in changing.itertuples():
        _add(actual[(row.liga, int(row.season), row.phase, row.group_key, slugify(row.club))], {counter: int(getattr(row, counter)) for counter in COUNTERS})
    return {"played": played, "expected": dict(expected), "actual": dict(actual), "where": dict(where), "adjustments": adjustments}


def test_son_los_9_partidos_con_el_guardado_de_cancha_y_dan_18_lineas_de_club(world) -> None:
    assert len(world["played"]) == 9 and len(world["expected"]) == 17   # 18 clubes-partido; Bolognesi juega dos de ellos en el mismo grupo y se suman
    assert {note.match for note in world["played"]} == {
        "2026-04-19-sport-huancayo-b-alianza-universidad", "2026-08-02-bentin-tacna-heroica-ayacucho-fc", "2023-09-13-alfonso-ugarte-ayacucho-fc", "2025-07-19-ecosem-pasco-deportivo-ucrania",
        "2025-04-26-cultural-volante-sport-bolognesi", "2025-07-12-sport-bolognesi-carlos-stein", "2025-06-07-union-huaral-juventud-santo-domingo", "2026-10-24-juan-aurich-juventud-cautivo",
        "2026-07-05-ad-tahuishco-uda",
    }


def test_las_filas_de_ajuste_de_los_dos_clubes_igualan_el_cambio_de_cancha_a_oficial(world) -> None:
    expected, actual, where = world["expected"], world["actual"], world["where"]
    problems = []
    for key in sorted(set(expected) | set(actual)):
        want = expected.get(key, dict.fromkeys(COUNTERS, 0))
        have = actual.get(key, dict.fromkeys(COUNTERS, 0))
        if key in EXCEPTIONS:
            continue
        if want != have:
            problems.append(f"{key}: del partido {where.get(key, ['(ninguno con resultado en mesa)'])} se espera {want} y las filas de ajuste suman {have}")
    assert problems == []


def test_ningun_ajuste_que_cambia_resultados_queda_sin_un_partido_con_resultado_en_mesa(world) -> None:
    orphans = sorted(set(world["actual"]) - set(world["expected"]))
    assert orphans == []                                              # todo club con ajuste de resultados (club y grupo) pertenece a uno de los 9 partidos: 17 esperados, y la tabla trae 16 porque Ayacucho 2023 no tiene fila (la excepción documentada)


def test_la_excepcion_documentada_es_real_y_el_archivo_de_ajustes_la_sigue_explicando(world) -> None:
    expected, actual = world["expected"], world["actual"]
    for key in EXCEPTIONS:
        assert key in expected, key                                   # el partido existe y cambia el resultado de ese club
        assert any(expected[key].values()), key
        assert key not in actual, f"{key}: ya tiene fila de ajuste; quitar la excepción de esta prueba ({EXCEPTIONS[key]})"
    # Ayacucho gana por 0-3 lo que Alfonso Ugarte pierde: +1 G, -1 E, +2 GF, -1 GC, +2 puntos (lo que la tabla NO le suma)
    assert expected[("liga-2", 2023, "general", "fase-regular", "ayacucho-fc")] == {"pg": 1, "pe": -1, "pp": 0, "gf": 2, "gc": -1, "puntos": 2}
    # y la fila de Alfonso Ugarte, que sí está, dice por qué no hay otra
    adjustments = world["adjustments"]
    row = adjustments[(adjustments["liga"] == "liga-2") & (adjustments["season"] == 2023) & (adjustments["club"] == "Alfonso Ugarte")].iloc[0]
    assert "no suma los 2 puntos a Ayacucho" in row["fuente"] and "se considera anulado, sin puntos para Ayacucho" in row["fuente"]
    notes = pd.read_csv(SUPPORT / NOTES_FILE, encoding="utf-8-sig", dtype=str)
    note = notes[(notes["liga"] == "liga-2") & (notes["temporada"] == "2023") & (notes["partido"] == "2023-09-13-alfonso-ugarte-ayacucho-fc")].iloc[0]
    assert note["motivo"].startswith("Partido anulado:") and (note["cancha"], note["oficial"]) == ("1-1", "0-3")   # el 0-3 oficial se conserva, con la nota que dice que no se adjudicaron puntos
    assert dict(zip(COUNTERS, (row["pg"], row["pe"], row["pp"], row["gf"], row["gc"], row["puntos"]))) == {"pg": 0, "pe": -1, "pp": 1, "gf": -1, "gc": 2, "puntos": -1}


def test_el_walkover_con_resultado_en_mesa_no_necesita_ajuste_porque_la_tabla_ya_cuenta_el_guardado(world) -> None:
    """Unión Huaral-Centro Social Pariacoto (3-2 jugado, 3-0 oficial): el guardado ya es el oficial, así que ningún club recibe un ajuste por ese partido."""
    matches = pd.read_parquet(COMPETITIONS / "matches.parquet").set_index(["liga", "season", "slug"])
    row = matches.loc[("liga-3", 2025, "2025-04-27-union-huaral-centro-social-pariacoto")]
    assert bool(row["walkover"]) and (int(row["home_score"]), int(row["away_score"])) == (3, 0)
    pariacoto = ("liga-3", 2025, row["phase"], row["group_key"], "centro-social-pariacoto")
    assert pariacoto not in world["actual"] and pariacoto not in world["expected"]
