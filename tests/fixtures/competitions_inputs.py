"""Entradas sintéticas del constructor de competiciones: parquets `curated` de dechalaca y los CSV de apoyo, con los casos difíciles del diseño.

Liga 2 2025 (15 partidos, clubes `Alfa FC`...`Zeta FC`) y Liga 3 2025 (6 partidos):
- `Grupo 1` de la fase regional, ida y vuelta, con `Delta FC` retirado: sus 6 partidos no existen (hueco `retiro`); uno de los partidos que sí existen no tiene hoja
  (`Beta FC` - `Gamma FC`) y otro es de oficio (`Gamma FC` 0-3 `Beta FC`, sin hoja ni goles).
- `Grupo 2` de la fase regional, una rueda, completo; ahí hay una roja y un gol con la minuta vacía.
- `Campeonato A` de la fase de grupos con una bonificación (+2 `Alfa FC`) y un descuento (-2 `Beta FC`).
- Play-offs: la serie `Final` completa (`Alfa FC` gana 1-0 en el global) y la serie `Semifinal B` con un solo partido (la vuelta se registra como `por_jugar`).
- Un autogol (`Alfa FC` 1-0 `Gamma FC`: el goleador es de `Gamma FC`) y un técnico que vuelve (`Pérez, Juan` en `Alfa FC`: dos tramos).
- Liga 3: `Pegaso FC` - `Sirena FC` figura en la fase regional pero es de la fase final (excepción en `competiciones_partidos.csv`).
- En la estructura, `Eta FC` se escribe `Eta` y se resuelve con el alias de clubes.
- Con `penalties=True` se suma Liga 2 2023 (solo play-offs, sin hojas) con las series de la tanda de penales: ver `PENALTY_SERIES`. Sin esa opción nada de esto existe.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

from gronestats.scrapers.dechalaca.normalize import display_name, fold, person_key
from gronestats.scrapers.dechalaca.util import match_stem
from gronestats.web_bundle.competitions_schema import LIGAS

SEASON = 2025
L2_MATCHES = 15
L3_MATCHES = 6

# Liga 2 2023, solo con `penalties=True`: una serie de la fase `definiciones` por caso de la tanda de penales (sin hojas, goles ni técnicos). El curado de esa temporada trae
# `penales_local` y `penales_visitante`, que las temporadas normales (sin reprocesar) no traen.
PENALTY_SEASON = 2023
# (grupo, vueltas, ((local, visitante, goles_local, goles_visitante, penales_local, penales_visitante), ...)); los penales van siempre juntos o ambos nulos, y nunca iguales
PENALTY_SERIES: tuple[tuple, ...] = (
    # a) ida y vuelta con el global empatado 2-2 y la tanda en la vuelta, que gana el VISITANTE de esa vuelta (Lambda FC, 4-3)
    ("Serie con tanda", 2, (("Lambda FC", "Mu FC", 2, 1, None, None), ("Mu FC", "Lambda FC", 1, 0, 3, 4))),
    # b) final a partido único empatada 1-1, con la tanda que gana el local (Nu FC, 5-4)
    ("Final unica", 1, (("Nu FC", "Xi FC", 1, 1, 5, 4),)),
    # c) serie empatada 1-1 en el global sin tanda en el origen: sigue sin definición
    ("Serie sin tanda", 2, (("Omicron FC", "Pi FC", 1, 0, None, None), ("Pi FC", "Omicron FC", 1, 0, None, None))),
)
# d) datos que el scraper nunca entrega y la validación bloquea, pero la API no debe leer como un ganador: solo los usa el bundle escrito a mano
PENALTY_ODD_SERIES: tuple[tuple, ...] = (
    ("Tanda empatada", 2, (("Rho FC", "Sigma FC", 0, 0, None, None), ("Sigma FC", "Rho FC", 0, 0, 3, 3))),
    ("Tanda incompleta", 2, (("Tau FC", "Upsilon FC", 1, 1, None, None), ("Upsilon FC", "Tau FC", 1, 1, 4, None))),
)
PENALTY_FIRST_DAY = date(2023, 11, 4)

# (fase, local, visitante, goles_local, goles_visitante, opciones)
_L2: tuple[tuple, ...] = (
    ("fase-regional", "Alfa FC", "Beta FC", 2, 1, {}),
    ("fase-regional", "Beta FC", "Alfa FC", 0, 0, {}),
    ("fase-regional", "Alfa FC", "Gamma FC", 1, 0, {"own_goal": True}),
    ("fase-regional", "Gamma FC", "Alfa FC", 1, 3, {}),
    ("fase-regional", "Beta FC", "Gamma FC", 2, 2, {"sheet": False}),
    ("fase-regional", "Gamma FC", "Beta FC", 0, 3, {"sheet": False, "walkover": True}),
    ("fase-regional", "Épsilon FC", "Zeta FC", 1, 0, {}),
    ("fase-regional", "Zeta FC", "Eta FC", 2, 1, {"nan_minute": True}),
    ("fase-regional", "Eta FC", "Épsilon FC", 0, 2, {"red": True}),
    ("fase-grupos", "Alfa FC", "Épsilon FC", 1, 1, {}),
    ("fase-grupos", "Épsilon FC", "Beta FC", 3, 0, {}),
    ("fase-grupos", "Beta FC", "Alfa FC", 1, 2, {}),
    ("definiciones", "Alfa FC", "Épsilon FC", 1, 0, {}),
    ("definiciones", "Épsilon FC", "Alfa FC", 0, 0, {}),
    ("definiciones", "Beta FC", "Zeta FC", 2, 1, {}),
)
_L3: tuple[tuple, ...] = (
    ("fase-regional", "Pegaso FC", "Quimera FC", 1, 0, {}),
    ("fase-regional", "Quimera FC", "Ranger FC", 2, 2, {}),
    ("fase-regional", "Ranger FC", "Pegaso FC", 0, 1, {}),
    ("fase-regional", "Pegaso FC", "Sirena FC", 3, 1, {}),   # es de la fase final
    ("fase-final", "Pegaso FC", "Quimera FC", 2, 0, {}),
    ("fase-final", "Quimera FC", "Sirena FC", 1, 1, {}),
)

# (liga, temporada, fase, grupo, vueltas, clubes)
_STRUCTURE: tuple[tuple, ...] = (
    ("liga-2", SEASON, "fase-regional", "Grupo 1", 2, ("Alfa FC", "Beta FC", "Gamma FC", "Delta FC")),
    ("liga-2", SEASON, "fase-regional", "Grupo 2", 1, ("Épsilon FC", "Zeta FC", "Eta")),
    ("liga-2", SEASON, "fase-grupos", "Campeonato A", 1, ("Alfa FC", "Épsilon FC", "Beta FC")),
    ("liga-2", SEASON, "definiciones", "Final", 2, ("Alfa FC", "Épsilon FC")),
    ("liga-2", SEASON, "definiciones", "Semifinal B", 2, ("Beta FC", "Zeta FC")),
    ("liga-3", SEASON, "fase-regional", "Grupo 1", 1, ("Pegaso FC", "Quimera FC", "Ranger FC")),
    ("liga-3", SEASON, "fase-final", "Grupo A", 1, ("Pegaso FC", "Quimera FC", "Sirena FC")),
)

_ALFA_COACHES = ("Pérez, Juan",) * 3 + ("Soto, Ana",) * 2 + ("Pérez, Juan",) * 10   # por orden de fecha de los partidos de Alfa FC


@dataclass(frozen=True)
class CompetitionInputs:
    data_root: Path      # contiene `Liga 2 Peru/2025/dechalaca/curated/...`
    support_dir: Path    # los CSV de apoyo
    alias_path: Path     # `dechalaca_alias_clubes.csv`


def _tag(club: str) -> str:
    return fold(club).split()[0]


def _roster(club: str) -> list[tuple[str, int, bool, float | None, float | None, float | None]]:
    """(jugador, dorsal, titular, min_entra, min_sale, nota) de un club: dos titulares, un suplente que entra y otro que no."""
    tag = _tag(club).capitalize()
    return [
        (f"{tag}1, Jugador", 1, True, None, None, 12.0),
        (f"{tag}2, Jugador", 2, True, None, 70.0, 13.0),
        (f"{tag}3, Jugador", 3, False, 70.0, None, 11.0),
        (f"{tag}4, Jugador", 4, False, None, None, None),
    ]


def _write(directory: Path, frames: dict[str, pd.DataFrame]) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    for name, frame in frames.items():
        frame.to_parquet(directory / f"{name}.parquet", index=False)


def _season(liga_slug: str, specs: tuple[tuple, ...], root: Path, first_day: date) -> None:
    matches, goals, lineups, cards = [], [], [], []
    alfa_seen = 0
    for index, (fase, local, visitante, gl, gv, options) in enumerate(specs):
        day = first_day + timedelta(days=7 * index)
        slug = f"{fold(local).replace(' ', '-')}-{fold(visitante).replace(' ', '-')}"
        uid = match_stem(fase, slug)
        coaches = {}
        for club in (local, visitante):
            if club == "Alfa FC":
                coaches[club] = _ALFA_COACHES[alfa_seen]
                alfa_seen += 1
            else:
                coaches[club] = f"Entrenador, {_tag(club).capitalize()}"
        matches.append({
            "match_uid": uid, "match_id": slug, "fase": fase, "fecha": day.strftime("%d/%m/%Y"), "local": local, "visitante": visitante,
            "goles_local": gl, "goles_visitante": gv, "arbitro": "Árbitro, Uno", "estadio": f"Estadio {_tag(local).capitalize()}", "dt_local": coaches[local],
            "dt_visitante": coaches[visitante], "url": f"https://dechalaca.com/fichas/{liga_slug}-2025-{fase}/{slug}", "walkover": bool(options.get("walkover")),
            "fecha_iso": day.isoformat(), "dia_semana_ok": None, "match_key": f"{day.isoformat()}|{fold(local)}|{fold(visitante)}",
            "dt_local_key": person_key(coaches[local]), "dt_local_display": display_name(coaches[local]),
            "dt_visitante_key": person_key(coaches[visitante]), "dt_visitante_display": display_name(coaches[visitante]),
        })
        if not options.get("sheet", True):
            continue
        for club in (local, visitante):
            for name, dorsal, starter, minute_in, minute_out, nota in _roster(club):
                lineups.append({
                    "match_uid": uid, "equipo": club, "jugador": name, "dorsal": float(dorsal), "es_titular": starter,
                    "min_entra": minute_in, "min_sale": minute_out, "nota": nota, "player_key": person_key(name), "jugador_display": display_name(name),
                })
        for club, scored, rival in ((local, gl, visitante), (visitante, gv, local)):
            for k in range(scored):
                own = bool(options.get("own_goal")) and club == local and k == 0
                scorer_club = rival if own else club
                name = _roster(scorer_club)[k % 2][0]
                minute = float("nan") if options.get("nan_minute") and club == local and k == 0 else float(10 * (k + 1) + 5)
                goals.append({
                    "match_uid": uid, "equipo": club, "jugador": name, "minuto": minute, "es_autogol": own, "equipo_jugador": scorer_club,
                    "player_key": person_key(name), "jugador_display": display_name(name),
                })
        yellow = _roster(local)[1][0]
        cards.append({"match_uid": uid, "equipo": local, "jugador": yellow, "tipo": "amarilla", "minuto": 33.0, "player_key": person_key(yellow), "jugador_display": display_name(yellow)})
        if options.get("red"):
            red = _roster(visitante)[0][0]
            cards.append({"match_uid": uid, "equipo": visitante, "jugador": red, "tipo": "roja", "minuto": 80.0, "player_key": person_key(red), "jugador_display": display_name(red)})
    frame = pd.DataFrame(matches)
    coach_names = sorted({n for column in ("dt_local", "dt_visitante") for n in frame[column]})
    coaches = pd.DataFrame([
        {"coach_key": person_key(n), "coach_display": display_name(n), "variantes": n, "clubes": "", "partidos": 1, "primera_fecha": None, "ultima_fecha": None} for n in coach_names
    ])
    columns = {
        "goals": ["match_uid", "equipo", "jugador", "minuto", "es_autogol", "equipo_jugador", "player_key", "jugador_display"],
        "lineups": ["match_uid", "equipo", "jugador", "dorsal", "es_titular", "min_entra", "min_sale", "nota", "player_key", "jugador_display"],
        "cards": ["match_uid", "equipo", "jugador", "tipo", "minuto", "player_key", "jugador_display"],
    }
    curated = root / LIGAS[liga_slug] / str(SEASON) / "dechalaca" / "curated"
    _write(curated, {
        "matches": frame,
        "goals": pd.DataFrame(goals, columns=columns["goals"]),
        "lineups": pd.DataFrame(lineups, columns=columns["lineups"]),
        "cards": pd.DataFrame(cards, columns=columns["cards"]),
        "coaches": coaches,
    })
    quality = [("warn", "dorsal_repetido", uid_of(specs[0]), "Alfa FC: dorsal 1 en dos jugadores")] if liga_slug == "liga-2" else []
    if liga_slug == "liga-2":
        quality.append(("error", "jugador_fuera_de_alineacion", match_stem("fase-regional", "zeta-fc-eta-fc"), "gol de Zeta9, Jugador (Zeta FC)"))
    with (curated / "quality_report.csv").open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["severity", "check", "match_uid", "detail"])
        writer.writerows(quality)


def _penalty_season(root: Path) -> None:
    """Liga 2 2023 con las series de `PENALTY_SERIES`: solo partidos (sin hojas, goles ni técnicos), con las columnas opcionales `penales_local` y `penales_visitante`."""
    rows = []
    for home, away, goals_home, goals_away, pens_home, pens_away in (leg for _, _, legs in PENALTY_SERIES for leg in legs):
        day = PENALTY_FIRST_DAY + timedelta(days=7 * len(rows))
        slug = f"{fold(home).replace(' ', '-')}-{fold(away).replace(' ', '-')}"
        rows.append({
            "match_uid": match_stem("definiciones", slug), "match_id": slug, "fase": "definiciones", "fecha": day.strftime("%d/%m/%Y"), "local": home, "visitante": away,
            "goles_local": goals_home, "goles_visitante": goals_away, "arbitro": "Árbitro, Uno", "estadio": f"Estadio {_tag(home).capitalize()}", "dt_local": "", "dt_visitante": "",
            "url": f"https://dechalaca.com/fichas/liga-2-{PENALTY_SEASON}-definiciones/{slug}", "walkover": False, "fecha_iso": day.isoformat(), "dia_semana_ok": None,
            "match_key": f"{day.isoformat()}|{fold(home)}|{fold(away)}", "dt_local_key": "", "dt_local_display": "", "dt_visitante_key": "", "dt_visitante_display": "",
            "penales_local": pens_home, "penales_visitante": pens_away,
        })
    matches = pd.DataFrame(rows).astype({"penales_local": "Int64", "penales_visitante": "Int64"})
    empty = {
        "goals": ["match_uid", "equipo", "jugador", "minuto", "es_autogol", "equipo_jugador", "player_key", "jugador_display"],
        "lineups": ["match_uid", "equipo", "jugador", "dorsal", "es_titular", "min_entra", "min_sale", "nota", "player_key", "jugador_display"],
        "cards": ["match_uid", "equipo", "jugador", "tipo", "minuto", "player_key", "jugador_display"],
        "coaches": ["coach_key", "coach_display", "variantes", "clubes", "partidos", "primera_fecha", "ultima_fecha"],
    }
    _write(root / LIGAS["liga-2"] / str(PENALTY_SEASON) / "dechalaca" / "curated", {"matches": matches, **{name: pd.DataFrame(columns=columns) for name, columns in empty.items()}})


def uid_of(spec: tuple) -> str:
    fase, local, visitante = spec[0], spec[1], spec[2]
    return match_stem(fase, f"{fold(local).replace(' ', '-')}-{fold(visitante).replace(' ', '-')}")


def match_key_of(spec: tuple, first_day: date, index: int) -> str:
    return f"{(first_day + timedelta(days=7 * index)).isoformat()}|{fold(spec[1])}|{fold(spec[2])}"


def _csv(path: Path, header: list[str], rows: list[list]) -> None:
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


L2_FIRST_DAY = date(2025, 4, 5)
L3_FIRST_DAY = date(2025, 5, 3)


def make_competition_inputs(root: Path, *, penalties: bool = False) -> CompetitionInputs:
    """Los parquets `curated` y los CSV de apoyo del mundo sintético. `penalties=True` suma Liga 2 2023 con las series de la tanda (`PENALTY_SERIES`); sin ella, nada cambia."""
    data_root, support = root / "data", root / "support"
    support.mkdir(parents=True, exist_ok=True)
    _season("liga-2", _L2, data_root, L2_FIRST_DAY)
    _season("liga-3", _L3, data_root, L3_FIRST_DAY)
    structure = list(_STRUCTURE)
    if penalties:
        _penalty_season(data_root)
        structure += [("liga-2", PENALTY_SEASON, "definiciones", grupo, legs, tuple(dict.fromkeys(club for leg in matches for club in leg[:2]))) for grupo, legs, matches in PENALTY_SERIES]

    _csv(support / "competiciones_estructura.csv", ["liga", "temporada", "fase", "grupo", "vueltas", "club", "evidencia"],
         [[liga, season, fase, grupo, legs, club, "fixture"] for liga, season, fase, grupo, legs, clubs in structure for club in clubs])
    sirena_key = match_key_of(_L3[3], L3_FIRST_DAY, 3)
    _csv(support / "competiciones_partidos.csv", ["liga", "temporada", "match_key", "fase", "grupo", "evidencia"],
         [["liga-3", SEASON, sirena_key, "fase-final", "Grupo A", "fixture: la ficha lo pone en la fase regional"]])
    adjust_header = ["liga", "temporada", "fase", "grupo", "club", "pj", "pg", "pe", "pp", "gf", "gc", "puntos", "motivo", "fuente"]
    _csv(support / "competiciones_ajustes_tabla.csv", adjust_header, [
        ["liga-2", SEASON, "fase-grupos", "Campeonato A", "Alfa FC", 0, 0, 0, 0, 0, 0, 2, "bonificación por ganar su grupo regional", "fixture"],
        ["liga-2", SEASON, "fase-grupos", "Campeonato A", "Beta FC", 0, 0, 0, 0, 0, 0, -2, "descuento por deuda", "fixture"],
    ])
    no_sheet_key = match_key_of(_L2[4], L2_FIRST_DAY, 4)
    _csv(support / "competiciones_huecos.csv", ["liga", "temporada", "tipo", "fase", "grupo", "club", "rival", "match_key", "categoria", "motivo", "evidencia"], [
        ["liga-2", SEASON, "pareja", "fase-regional", "Grupo 1", "Delta FC", "", "", "retiro", "se retiró antes de empezar", "fixture"],
        ["liga-2", SEASON, "pareja", "definiciones", "Semifinal B", "", "", "", "por_jugar", "la vuelta se juega después", "fixture"],
        ["liga-2", SEASON, "partido", "", "", "", "", no_sheet_key, "no_disponible_en_origen", "la ficha no tiene hoja publicada", "fixture"],
    ])
    _csv(support / "partidos_motivos.csv", ["liga", "temporada", "partido", "motivo", "fuente", "url", "consultado"], [])   # el constructor exige el archivo; sin filas: ningún walkover del fixture tiene motivo
    alias = support / "dechalaca_alias_clubes.csv"
    _csv(alias, ["liga", "variante", "club", "evidencia"], [["Liga 2 Peru", "Eta", "Eta FC", "fixture"]])
    return CompetitionInputs(data_root=data_root, support_dir=support, alias_path=alias)
