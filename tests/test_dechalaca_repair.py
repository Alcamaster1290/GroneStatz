from __future__ import annotations

from gronestats.scrapers.dechalaca.models import Match
from gronestats.scrapers.dechalaca.repair import repair_sheet


def _p(equipo: str, name: str, dorsal: int, *, starter: bool = True, entra=None, sale=None, nota: float | None = 12.0) -> dict:
    return {"equipo": equipo, "jugador": name, "dorsal": dorsal, "posicion": None, "es_titular": starter, "min_entra": entra, "min_sale": sale, "nota": nota}


def _g(equipo: str, name: str, minuto: int = 30, *, autogol: bool = False) -> dict:
    return {"equipo": equipo, "jugador": name, "minuto": minuto, "es_autogol": autogol}


def _repair(lineups: list[dict], goals: list[dict] | None = None, gl: int = 0, gv: int = 0) -> tuple[list[str], list[dict], list[dict]]:
    goals = goals if goals is not None else []
    notes = repair_sheet(goals, lineups, Match(match_id="x", fase="f", url="", local="Alfa", visitante="Beta", goles_local=gl, goles_visitante=gv))
    return notes, goals, lineups


# --- notas fuera de rango -------------------------------------------------

def test_una_nota_fuera_de_0_a_20_se_descarta_y_se_avisa() -> None:
    notes, _, lineups = _repair([_p("Alfa", "Reyna, Paolo", 7, nota=133.0), _p("Alfa", "Soto, Raúl", 9, nota=21.0), _p("Beta", "Díaz, Luis", 3, nota=-1.0)])

    assert [x["nota"] for x in lineups] == [None, None, None]
    assert len(notes) == 3 and "133" in notes[0] and "Reyna, Paolo" in notes[0]


def test_las_notas_dentro_del_rango_y_las_vacias_no_se_tocan() -> None:
    notes, _, lineups = _repair([_p("Alfa", "Reyna, Paolo", 7, nota=0.0), _p("Alfa", "Soto, Raúl", 9, nota=20.0), _p("Beta", "Díaz, Luis", 3, nota=None)])

    assert notes == [] and [x["nota"] for x in lineups] == [0.0, 20.0, None]


# --- el mismo jugador dos veces -------------------------------------------

def test_la_fila_repetida_con_el_mismo_dorsal_se_une_y_conserva_la_que_trae_el_cambio() -> None:
    notes, _, lineups = _repair([_p("Alfa", "Canela, Jeremy", 20, sale=77, nota=13.0), _p("Alfa", "Canela, Jeremy", 20, starter=False, nota=12.0)])

    assert len(lineups) == 1
    assert lineups[0]["es_titular"] and lineups[0]["min_sale"] == 77 and lineups[0]["nota"] == 13.0
    assert len(notes) == 1 and "Canela, Jeremy" in notes[0] and "Alfa" in notes[0]


def test_dos_filas_identicas_se_quedan_en_una() -> None:
    _, _, lineups = _repair([_p("Alfa", "Guivin, Jordan", 8), _p("Alfa", "Guivin, Jordan", 8)])

    assert [x["jugador"] for x in lineups] == ["Guivin, Jordan"]


def test_el_suplente_que_entra_gana_a_la_misma_fila_sin_cambios() -> None:
    _, _, lineups = _repair([_p("Alfa", "Mimbela, Willyan", 23, starter=False, nota=15.0), _p("Alfa", "Mimbela, Willyan", 23, starter=False, entra=61, nota=13.0)])

    assert len(lineups) == 1 and lineups[0]["min_entra"] == 61 and lineups[0]["nota"] == 13.0


def test_la_fila_de_banca_sin_datos_se_une_al_titular_aunque_lleve_otro_dorsal() -> None:
    _, _, lineups = _repair([_p("Alfa", "Campos, Ángelo", 31, nota=14.0), _p("Alfa", "Campos, Ángelo", 21, starter=False, nota=None)])

    assert len(lineups) == 1 and lineups[0]["dorsal"] == 31 and lineups[0]["es_titular"]


def test_dos_titulares_con_el_mismo_nombre_y_otro_dorsal_no_se_unen() -> None:
    # Cantolao 2021: «Sánchez, Christián» con el 3 era Arón Sánchez (el 3 de todos los demás partidos), no una fila repetida de Christian (el 6)
    notes, _, lineups = _repair([_p("Alfa", "Sánchez, Christián", 3, sale=90), _p("Alfa", "Sánchez, Christian", 6)])

    assert len(lineups) == 2 and notes == []


def test_una_fila_de_banca_con_nota_y_otro_dorsal_no_se_une_porque_la_nota_indica_que_jugo() -> None:
    # Pirata 2024: `Carrillo, Leonardo` con el 3 entra en el 46 y otro con el 6 sin cambios pero con nota 11
    notes, _, lineups = _repair([_p("Alfa", "Carrillo, Leonardo", 3, starter=False, entra=46, nota=13.0), _p("Alfa", "Carrillo, Leonardo", 6, starter=False, nota=11.0)])

    assert len(lineups) == 2 and notes == []


def test_una_fila_de_banca_con_nota_y_el_mismo_dorsal_si_se_une() -> None:
    _, _, lineups = _repair([_p("Alfa", "Canela, Jeremy", 20, sale=77, nota=13.0), _p("Alfa", "Canela, Jeremy", 20, starter=False, nota=12.0)])

    assert len(lineups) == 1


def test_el_mismo_nombre_en_los_dos_clubes_son_dos_personas() -> None:
    notes, _, lineups = _repair([_p("Alfa", "Pérez, Juan", 5), _p("Beta", "Pérez, Juan", 5)])

    assert notes == [] and len(lineups) == 2


def test_al_unir_filas_se_conserva_el_orden_de_la_alineacion() -> None:
    _, _, lineups = _repair([_p("Alfa", "A, Uno", 1), _p("Alfa", "B, Dos", 2), _p("Alfa", "A, Uno", 1), _p("Alfa", "C, Tres", 3)])

    assert [x["jugador"] for x in lineups] == ["A, Uno", "B, Dos", "C, Tres"]


# --- sale sin haber entrado ----------------------------------------------

def test_quien_sale_sin_haber_entrado_no_se_asciende_a_titular_aunque_al_equipo_le_falten() -> None:
    """Cristal 2022: la hoja tenía al revés la entrada y la salida del minuto 61 (Hohberg «sale» y Sosa «entra»; en SofaScore Hohberg jugó 29 minutos y Sosa 61).
    En 12 de los 13 casos que SofaScore permite contrastar, quien sale sin haber entrado era un suplente cuya entrada se perdió: no se adivina."""
    titulares = [_p("Alfa", f"Titular{i}, Jugador", i + 1) for i in range(10)]
    notes, _, lineups = _repair(titulares + [_p("Alfa", "Hohberg, Alejandro", 10, starter=False, sale=61), _p("Alfa", "Sosa, Leandro", 8, starter=False, entra=61)])

    assert notes == [] and [x["es_titular"] for x in lineups[10:]] == [False, False]


# --- goleador del equipo rival --------------------------------------------

def test_el_gol_de_un_jugador_del_rival_con_el_marcador_cuadrado_es_un_autogol() -> None:
    notes, goals, _ = _repair([_p("Alfa", "Pérez, Juan", 5), _p("Beta", "Soto, Raúl", 9)], [_g("Alfa", "Soto, Raúl")], gl=1, gv=0)

    assert goals[0]["es_autogol"] is True and goals[0]["equipo"] == "Alfa"
    assert len(notes) == 1 and "autogol" in notes[0] and "Soto, Raúl" in notes[0]


def test_el_gol_en_la_columna_equivocada_pasa_al_equipo_del_goleador() -> None:
    # marcador 0-2; los dos goles de Ugarriza (del visitante) figuraban en la columna del local
    notes, goals, _ = _repair(
        [_p("Alfa", "Pérez, Juan", 5), _p("Beta", "Ugarriza, Adrián", 9)],
        [_g("Alfa", "Ugarriza, Adrián", 83), _g("Alfa", "Ugarriza, Adrián", 92)], gl=0, gv=2,
    )

    assert [g["equipo"] for g in goals] == ["Beta", "Beta"] and not any(g["es_autogol"] for g in goals)
    assert len(notes) == 2 and "columna" in notes[0]


def test_si_el_marcador_no_cuadra_de_ninguna_forma_el_gol_no_se_toca() -> None:
    notes, goals, _ = _repair([_p("Alfa", "Pérez, Juan", 5), _p("Beta", "Soto, Raúl", 9)], [_g("Alfa", "Soto, Raúl")], gl=3, gv=0)

    assert notes == [] and goals[0]["equipo"] == "Alfa" and goals[0]["es_autogol"] is False


def test_si_el_marcador_cuadra_de_las_dos_formas_el_gol_no_se_toca() -> None:
    # 1-1: cada equipo con el gol de un jugador del otro; tanto «dos autogoles» como «dos columnas cambiadas» dan 1-1
    notes, goals, _ = _repair(
        [_p("Alfa", "Pérez, Juan", 5), _p("Beta", "Soto, Raúl", 9)],
        [_g("Alfa", "Soto, Raúl"), _g("Beta", "Pérez, Juan")], gl=1, gv=1,
    )

    assert notes == [] and [g["es_autogol"] for g in goals] == [False, False]


def test_un_autogol_ya_marcado_no_se_toca() -> None:
    notes, goals, _ = _repair([_p("Alfa", "Pérez, Juan", 5), _p("Beta", "Soto, Raúl", 9)], [_g("Alfa", "Soto, Raúl", autogol=True)], gl=1, gv=0)

    assert notes == [] and goals[0]["equipo"] == "Alfa"


def test_un_gol_de_quien_si_esta_en_su_alineacion_no_se_toca() -> None:
    notes, _, _ = _repair([_p("Alfa", "Pérez, Juan", 5), _p("Beta", "Soto, Raúl", 9)], [_g("Alfa", "Pérez, Juan")], gl=1, gv=0)

    assert notes == []


def test_un_goleador_que_no_esta_en_ninguna_alineacion_no_se_toca() -> None:
    notes, goals, _ = _repair([_p("Alfa", "Pérez, Juan", 5), _p("Beta", "Soto, Raúl", 9)], [_g("Alfa", "Quispe, Teófilo")], gl=1, gv=0)

    assert notes == [] and goals[0]["jugador"] == "Quispe, Teófilo"


# --- general ---------------------------------------------------------------

def test_repetir_las_correcciones_no_cambia_nada_mas() -> None:
    lineups = [
        _p("Alfa", "Canela, Jeremy", 20, sale=77, nota=133.0), _p("Alfa", "Canela, Jeremy", 20, starter=False), _p("Alfa", "Bautista, Raúl", 4, starter=False, sale=60),
        _p("Alfa", "Pérez, Juan", 5), _p("Beta", "Soto, Raúl", 9),
    ]
    goals = [_g("Alfa", "Soto, Raúl"), _g("Alfa", "Pérez, Juan")]
    match = Match(match_id="x", fase="f", url="", local="Alfa", visitante="Beta", goles_local=2, goles_visitante=0)
    assert repair_sheet(goals, lineups, match)
    snapshot = repr((goals, lineups))

    assert repair_sheet(goals, lineups, match) == [] and repr((goals, lineups)) == snapshot


def test_una_hoja_sin_alineaciones_ni_goles_no_falla() -> None:
    notes, _, _ = _repair([])

    assert notes == []
