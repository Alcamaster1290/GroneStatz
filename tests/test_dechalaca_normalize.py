from __future__ import annotations

from collections import Counter
from datetime import date
from pathlib import Path

import pandas as pd

from gronestats.scrapers.dechalaca.normalize import (
    attach_player_keys,
    canonical_spelling,
    clean_text,
    display_name,
    fold,
    load_player_aliases,
    parse_fecha_iso,
    person_key,
    resolve_people,
    resolve_players,
)


def test_clean_text_colapsa_espacios_y_trata_el_guion_como_sin_dato() -> None:
    assert clean_text("  Hugo   Sotil  Yerón ") == "Hugo Sotil Yerón"
    assert clean_text("-") is None and clean_text("") is None and clean_text(None) is None
    assert clean_text(float("nan")) is None
    assert clean_text("Yerón") == "Yerón"  # NFC


def test_person_key_ignora_tildes_mayusculas_puntuacion_y_orden() -> None:
    assert person_key("Gallardo, Giordan") == person_key("Gallardo Giordan") == person_key("Giordan Gallardo")
    assert person_key("Hernández, Antoni") == person_key("Hernández, Ántoni")
    assert person_key("De La Cruz, Ángel") == person_key("De la Cruz, Ángel")
    assert person_key("Torres, Whilder") != person_key("Torres, Wildher")   # letras distintas: no se unen solas


def test_display_name_y_fold() -> None:
    assert display_name("Aparicio, Kenji") == "Kenji Aparicio"
    assert display_name("Victor Soares") == "Victor Soares"
    assert fold("  Ñandú-Ruiz ") == "nandu ruiz"


def test_parse_fecha_iso_valida_el_dia_de_la_semana() -> None:
    assert parse_fecha_iso("Domingo 03/08/2025") == (date(2025, 8, 3), True)
    assert parse_fecha_iso("Lunes 03/08/2025") == (date(2025, 8, 3), False)   # el 3/8/2025 fue domingo
    assert parse_fecha_iso("Sábado 14/02/2026") == (date(2026, 2, 14), True)
    assert parse_fecha_iso("14/02/2026") == (date(2026, 2, 14), None)
    assert parse_fecha_iso("sin fecha") == (None, None)


def test_canonical_spelling_prefiere_la_mas_frecuente_y_luego_la_que_lleva_tildes() -> None:
    assert canonical_spelling(Counter({"Huamán, Édgar": 3, "Huaman, Édgar": 1})) == "Huamán, Édgar"
    assert canonical_spelling(Counter({"Huaman, Edgar": 2, "Huamán, Édgar": 2})) == "Huamán, Édgar"


def _lineups() -> pd.DataFrame:
    rows = [
        # misma persona con tildes distintas: se une sola
        ("m1", "Deportivo Lute", "Huaman, Édgar", 8),
        ("m2", "Deportivo Lute", "Huamán, Édgar", 8),
        ("m3", "Deportivo Lute", "Huamán, Édgar", 8),
        # erratas de letras: solo se sugieren
        ("m1", "Deportivo Lute", "Torres, Whilder", 9),
        ("m2", "Deportivo Lute", "Torres, Wildher", 9),
        # parecidos pero en el mismo partido: son dos personas
        ("m1", "Universitario B", "Gutiérrez, Edison", 12),
        ("m1", "Universitario B", "Gutiérrez, Édson", 14),
        # el mismo nombre en otro club no se mezcla
        ("m1", "Boys B", "Torres, Whilder", 7),
    ]
    return pd.DataFrame(rows, columns=["match_id", "equipo", "jugador", "dorsal"])


def test_resolve_players_une_solo_lo_que_difiere_en_tildes() -> None:
    frame, players, _ = resolve_players(_lineups())

    huaman = frame[frame["jugador"].str.startswith("Huam")]
    assert huaman["player_key"].nunique() == 1
    assert set(huaman["jugador_display"]) == {"Édgar Huamán"}
    lute = players[players["equipo"] == "Deportivo Lute"].set_index("jugador_display")
    assert lute.loc["Édgar Huamán", "partidos"] == 3
    # la clave es por club: el mismo nombre en dos clubes son dos jugadores (se distinguen por el par club + clave)
    torres = frame[frame["jugador"] == "Torres, Whilder"]
    assert len(torres[["equipo", "player_key"]].drop_duplicates()) == 2


def test_resolve_players_sugiere_erratas_pero_no_las_aplica_ni_junta_a_quienes_juegan_juntos() -> None:
    _, players, review = resolve_players(_lineups())

    assert len(players[players["equipo"] == "Deportivo Lute"]) == 3   # Huamán, Whilder y Wildher
    pareja = review[review["club"] == "Deportivo Lute"]
    assert len(pareja) == 1 and bool(pareja.iloc[0]["mismo_dorsal"]) is True
    assert review[review["club"] == "Universitario B"].empty         # coinciden en m1: personas distintas


def test_los_alias_revisados_se_aplican(tmp_path: Path) -> None:
    csv = tmp_path / "alias.csv"
    csv.write_text("club,variante,canonico\nDeportivo Lute,\"Torres, Wildher\",\"Torres, Whilder\"\n", encoding="utf-8")

    frame, players, review = resolve_players(_lineups(), aliases=load_player_aliases(csv))

    torres = frame[(frame["equipo"] == "Deportivo Lute") & frame["jugador"].str.startswith("Torres")]
    assert torres["player_key"].nunique() == 1
    assert review[review["club"] == "Deportivo Lute"].empty
    assert load_player_aliases(None) == {} and load_player_aliases(tmp_path / "no.csv") == {}


def test_attach_player_keys_usa_la_alineacion_del_mismo_club() -> None:
    frame, _, _ = resolve_players(_lineups())
    goals = pd.DataFrame({"match_id": ["m1"], "equipo": ["Deportivo Lute"], "jugador": ["Huaman, Édgar"], "minuto": [10]})

    out = attach_player_keys(goals, frame)

    assert out.loc[0, "jugador_display"] == "Édgar Huamán"
    assert out.loc[0, "player_key"] == frame[frame["jugador"] == "Huamán, Édgar"].iloc[0]["player_key"]


def test_resolve_people_unifica_la_grafia_de_un_tecnico_aunque_cambie_de_club() -> None:
    names = pd.Series(["Roverano, Gustavo", "Roverano, Gustavo", "Roverano, Gustavó", "Aparicio, Kenji", None])

    mapping = resolve_people(names)

    assert mapping["Roverano, Gustavó"] == mapping["Roverano, Gustavo"]
    assert mapping["Roverano, Gustavo"][1] == "Gustavo Roverano"
    assert mapping["Aparicio, Kenji"][1] == "Kenji Aparicio"


def test_los_dorsales_sin_asignar_se_leen_sin_importar_tildes_ni_orden_y_sin_archivo_no_hay_ninguno(tmp_path: Path) -> None:
    from gronestats.scrapers.dechalaca.normalize import load_unassigned_dorsals

    csv = tmp_path / "sin_asignar.csv"
    csv.write_text('club,jugador,dorsal,evidencia\nCentro Social Pariacoto,"Patrick Déza",22,0 minutos\n', encoding="utf-8")

    assert load_unassigned_dorsals(csv) == {("centro social pariacoto", "deza patrick", 22)}
    assert load_unassigned_dorsals(None) == set() and load_unassigned_dorsals(tmp_path / "no.csv") == set()


def test_el_nombre_que_se_muestra_respeta_la_grafia_canonica_del_alias_aunque_empaten_los_partidos(tmp_path: Path) -> None:
    lineups = pd.DataFrame({
        "match_id": ["m1", "m2"], "equipo": ["Huaral", "Huaral"],
        "jugador": ["Uriarte, Roimer", "Uriarte, Roiner"], "dorsal": [18, 18],
    })
    csv = tmp_path / "alias.csv"
    csv.write_text('club,variante,canonico\nHuaral,"Uriarte, Roimer","Uriarte, Roiner"\n', encoding="utf-8")

    _, players, _ = resolve_players(lineups, aliases=load_player_aliases(csv))

    assert players["jugador_display"].tolist() == ["Roiner Uriarte"]   # sin el alias, el desempate alfabético daría Roimer


def test_parse_fecha_iso_tolera_la_barra_doble_de_una_errata_de_la_hoja() -> None:
    """Regresión: «Sábado 29/08//2026» (4 partidos de Liga 2 2026) salía como fecha ilegible."""
    assert parse_fecha_iso("Sábado 29/08//2026") == (date(2026, 8, 29), True)


def test_los_marcadores_verificados_se_leen_por_liga_y_temporada(tmp_path: Path) -> None:
    from gronestats.scrapers.dechalaca.normalize import load_score_overrides

    csv = tmp_path / "marcadores.csv"
    csv.write_text(
        "league,season,match_uid,goles_local,goles_visitante,evidencia" + chr(10)
        + "Liga 2 Peru,2025,fase-regional-cantolao-santos-fc,1,2,Wikipedia" + chr(10)
        + "Liga 2 Peru,2026,fase-final-cantolao-binacional,8,0,Wikipedia" + chr(10),
        encoding="utf-8",
    )

    assert load_score_overrides(csv, "Liga 2 Peru", 2025) == {"fase-regional-cantolao-santos-fc": (1, 2)}
    assert load_score_overrides(csv, "Liga 3 Peru", 2025) == {}
    assert load_score_overrides(None, "Liga 2 Peru", 2025) == {} and load_score_overrides(tmp_path / "no.csv", "Liga 2 Peru", 2025) == {}


def test_los_alias_de_clubes_se_leen_por_liga_sin_importar_tildes_ni_mayusculas_y_sin_archivo_no_hay_ninguno(tmp_path: Path) -> None:
    from gronestats.scrapers.dechalaca.normalize import canonical_club, load_club_aliases

    csv = tmp_path / "alias_clubes.csv"
    csv.write_text(
        "liga,variante,club,evidencia\n"
        "Liga 2 Peru,Aurich,Juan Aurich,Wikipedia\n"
        "Liga 3 Peru,Pacífico,Pacífico FC,mismo grupo\n"
        "Liga 3 Peru,PACIFICO FC,Pacífico FC,mismo grupo\n"
        "Liga 3 Peru,Melgar,Melgar B,rival del grupo 4\n",
        encoding="utf-8",
    )

    aliases = load_club_aliases(csv, "Liga 3 Peru")

    assert aliases == {"pacifico": "Pacífico FC", "pacifico fc": "Pacífico FC", "melgar": "Melgar B"}   # solo las de su liga
    assert canonical_club("Pacifico", aliases) == "Pacífico FC" and canonical_club("Cienciano B", aliases) == "Cienciano B"
    assert load_club_aliases(None, "Liga 3 Peru") == {} and load_club_aliases(tmp_path / "no.csv", "Liga 3 Peru") == {}
    assert load_club_aliases(csv, "Liga 1 Peru") == {}


def test_los_alias_de_jugadores_y_los_dorsales_sin_asignar_siguen_valiendo_con_el_nombre_canonico_del_club(tmp_path: Path) -> None:
    from gronestats.scrapers.dechalaca.normalize import load_unassigned_dorsals

    aliases = {"huaral": "Unión Huaral"}
    jugadores = tmp_path / "alias.csv"
    jugadores.write_text('club,variante,canonico\nHuaral,"Uriarte, Roimer","Uriarte, Roiner"\n', encoding="utf-8")
    dorsales = tmp_path / "sin_asignar.csv"
    dorsales.write_text('club,jugador,dorsal\nHuaral,"Déza, Patrick",22\n', encoding="utf-8")

    assert load_player_aliases(jugadores, aliases) == {("union huaral", "roimer uriarte"): "roiner uriarte"}
    assert load_unassigned_dorsals(dorsales, aliases) == {("union huaral", "deza patrick", 22)}


def test_attach_player_keys_aplica_el_alias_a_un_goleador_que_no_esta_en_ninguna_alineacion_del_club() -> None:
    lineups = pd.DataFrame({
        "match_id": ["m1", "m2"], "equipo": ["UDA", "UDA"], "jugador": ["N'guessan, Oki", "N'guessan, Oki"], "dorsal": [9, 9],
    })
    frame, _, _ = resolve_players(lineups)
    goals = pd.DataFrame({"match_id": ["m3"], "equipo": ["UDA"], "jugador": ["Niguessan, Oki"], "minuto": [10]})
    aliases = {("uda", person_key("Niguessan, Oki")): person_key("N'guessan, Oki")}

    sin_alias = attach_player_keys(goals, frame)
    con_alias = attach_player_keys(goals, frame, aliases=aliases)

    assert sin_alias.loc[0, "player_key"] == person_key("Niguessan, Oki")
    assert con_alias.loc[0, "player_key"] == frame.iloc[0]["player_key"] and con_alias.loc[0, "jugador_display"] == "Oki N'guessan"


def test_los_nombres_de_club_de_liga_1_con_variantes_del_sitio_se_unen_al_club():
    """Regresión de Liga 1 2026: `Cusco FC`, `Alianza Atletico` y los títulos con estado delante (`FINAL ADT`, `FINLA: Boys`, `SUSPENDIDO: UTC`) partían a un club en dos."""
    from gronestats.scrapers.dechalaca.normalize import canonical_club, load_club_aliases
    from gronestats.scrapers.dechalaca.run import CLUB_ALIASES

    aliases = load_club_aliases(CLUB_ALIASES, "Liga 1 Peru")

    assert {name: canonical_club(name, aliases) for name in ("Cusco FC", "Alianza Atletico", "FINLA: Boys", "FINAL ADT", "SUSPENDIDO: UTC")} == {
        "Cusco FC": "Cusco", "Alianza Atletico": "Alianza Atlético", "FINLA: Boys": "Boys", "FINAL ADT": "ADT", "SUSPENDIDO: UTC": "UTC"}
    assert canonical_club("Alianza Lima", aliases) == "Alianza Lima"   # los clubes sin variante no cambian


# --- limpieza de nombres de jugador -------------------------------------------------------------------------------------------------------

def test_un_simbolo_suelto_no_parte_el_nombre_en_dos_palabras():
    from gronestats.scrapers.dechalaca.normalize import person_key

    assert person_key("Collazos, Jef}erson") == person_key("Collazos, Jeferson") == "collazos jeferson"
    assert person_key("Núñez, Jhosep#") == person_key("Núñez, Jhosep")


def test_las_comas_dobles_o_de_mas_se_normalizan_al_mostrar_el_nombre():
    from gronestats.scrapers.dechalaca.normalize import clean_player_name, display_name

    assert clean_player_name("Rosell,,José Anthony") == "Rosell, José Anthony"
    assert clean_player_name("Castillo, Jesús, Abdallah") == "Castillo, Jesús Abdallah"
    assert clean_player_name("  De la   Cruz ,  José ") == "De la Cruz, José"
    assert display_name("Rosell,,José Anthony") == "José Anthony Rosell"
    assert clean_player_name("L0, Jugador") != clean_player_name("L1, Jugador")   # los dígitos no se borran: no funden a dos jugadores


def test_la_limpieza_respeta_apostrofos_guiones_puntos_y_tildes():
    from gronestats.scrapers.dechalaca.normalize import clean_player_name

    assert clean_player_name("Montenegro, D'Alessandro") == "Montenegro, D'Alessandro"
    assert clean_player_name("Pérez García, Matías") == "Pérez García, Matías"
    assert clean_player_name("Saint-Jean, J. Pierre") == "Saint-Jean, J. Pierre"
    assert clean_player_name("Quiñones, Alexander") == "Quiñones, Alexander"
    assert clean_player_name("-") is None and clean_player_name(None) is None and clean_player_name("}}") is None


def test_todos_los_apostrofos_valen_lo_mismo_y_no_se_borran():
    from gronestats.scrapers.dechalaca.normalize import clean_player_name, person_key

    plain = person_key("Taco, D'Alessandro")
    for other in ("Taco, D" + chr(0x00b4) + "Alessandro", "Taco, D" + chr(0x2019) + "Alessandro", "Taco, D" + chr(0x0060) + "Alessandro", "Taco, D" + chr(0x02bc) + "Alessandro"):
        assert person_key(other) == plain, other
    assert clean_player_name("Cavero; Srbasti" + chr(0x00e1) + "n") == "Cavero Srbasti" + chr(0x00e1) + "n"   # un punto y coma en lugar de la coma no deja un símbolo suelto


def test_un_ano_mal_escrito_se_repara_solo_si_el_dia_de_la_semana_lo_confirma() -> None:
    from gronestats.scrapers.dechalaca.normalize import parse_fecha_iso

    assert parse_fecha_iso("Viernes 28/02/22020") == (date(2020, 2, 28), True)    # un 2 de más
    assert parse_fecha_iso("Domingo 09/02/2920") == (date(2020, 2, 9), True)      # un 9 por un 0
    assert parse_fecha_iso("Lunes 28/02/22020")[0] is None                       # el día de la semana no cuadra con ningún año cercano: no se adivina
    assert parse_fecha_iso("28/02/22020")[0] is None                              # sin día de la semana no hay con qué confirmar
    assert parse_fecha_iso("Domingo 03/08/2025") == (date(2025, 8, 3), True)      # un año normal no se toca


def test_los_jugadores_excluidos_se_leen_por_liga_con_el_club_normalizado_y_sin_archivo_no_hay_ninguno(tmp_path: Path) -> None:
    from gronestats.scrapers.dechalaca.normalize import load_excluded_players

    csv = tmp_path / "excluidos.csv"
    csv.write_text('liga,club,jugador,minutos,motivo\nLiga 2 Peru,Aurich,"Antón, Alberto",31,x\nLiga 3 Peru,Aurich,"Pérez, Juan",0,x\n', encoding="utf-8")

    assert load_excluded_players(csv, "Liga 2 Peru", {"aurich": "Juan Aurich"}) == {("juan aurich", "alberto anton")}
    assert load_excluded_players(csv, "Liga 1 Peru") == set()
    assert load_excluded_players(None, "Liga 2 Peru") == set() and load_excluded_players(tmp_path / "no.csv", "Liga 2 Peru") == set()
