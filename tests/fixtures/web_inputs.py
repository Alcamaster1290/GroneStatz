"""Entradas sintéticas del constructor del bundle: dos temporadas, cuatro equipos y las salidas de análisis con las columnas reales.

Sirven para probar ``build_web_bundle`` y, con su resultado, la API. Nada depende de los datos reales del repo.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd

SEASONS = (2025, 2026)
# El partido anulado de 2025 (Apertura, fecha 3) trae su motivo en ``partidos_motivos.csv``; el aplazado de 2026 no es un resultado y no lo necesita.
NOTED_MATCH = 2025030
NOTE_MOTIVO, NOTE_FUENTE = "Partido de prueba anulado por la federación.", "prueba, 2026-12-19"
NOTE_TEXT = f"{NOTE_MOTIVO} Fuente: {NOTE_FUENTE}."
TEAMS = {1: ("Alfa", "#112548", "Candidato"), 2: ("Beta", "#aa0000", "Competitivo"), 3: ("Gama", "#007a33", "Promedio"), 4: ("Delta", "#f2a900", None)}
ROUNDS = {1: [(1, 2), (3, 4)], 2: [(1, 3), (2, 4)], 3: [(1, 4), (2, 3)]}
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16
# Estadísticas de equipo de «Team Stats» (periodo ALL): clave -> (local, visita). El mismo valor en los tres primeros partidos de cada temporada.
TEAM_STATS = {
    "ballPossession": (60.0, 40.0), "totalShotsOnGoal": (10.0, 8.0), "shotsOnGoal": (4.0, 3.0), "totalShotsInsideBox": (6.0, 5.0), "cornerKicks": (5.0, 2.0),
    "goalkeeperSaves": (3.0, 2.0), "fouls": (11.0, 12.0), "passes": (400.0, 300.0), "accuratePasses": (320.0, 220.0), "totalTackle": (15.0, 18.0), "interceptionWon": (7.0, 9.0),
}


@dataclass(frozen=True)
class WebInputs:
    data_dir: Path
    analytics_dir: Path
    images_dir: Path
    played: dict[int, list[int]]  # temporada -> partidos jugados con marcador normal


def _match_rows(season: int) -> list[dict]:
    rows = []
    for tournament, name in (("Apertura", "Liga 1, Apertura"), ("Clausura", "Liga 1, Clausura")):
        for round_number, pairs in ROUNDS.items():
            for number, (home, away) in enumerate(pairs):
                match_id = season * 1000 + (0 if tournament == "Apertura" else 100) + round_number * 10 + number
                kickoff = datetime(season, 2 if tournament == "Apertura" else 8, 1, 15, 15) + timedelta(days=7 * (round_number - 1) + number)
                status, home_score, away_score = None, match_id % 3, (match_id // 3) % 2
                if season == 2026 and tournament == "Clausura" and (round_number, number) == (3, 1):
                    status, home_score, away_score = "postponed", None, None  # aplazado: sin marcador
                if season == 2025 and tournament == "Apertura" and (round_number, number) == (3, 0):
                    status = "annulled"  # se jugó pero no cuenta
                rows.append(
                    {"match_id": match_id, "round_number": round_number, "tournament": name, "season": season, "status": status, "home_id": home, "away_id": away,
                     "home": TEAMS[home][0], "away": TEAMS[away][0], "home_score": home_score, "away_score": away_score, "resultado_final": "x",
                     "fecha": kickoff.strftime("%d/%m/%Y %H:%M"), "estadio": f"Estadio {TEAMS[home][0]}", "ciudad": f"Ciudad {TEAMS[home][0]}", "arbitro": "Árbitro Uno"}
                )
    return rows


def _write_dechalaca(data_dir: Path, analytics_dir: Path) -> None:
    """Fichas de DeChalaca de 2026 para probar los minutos de entrada y salida (``player_stints``).

    - Alfa-Beta (primer partido): todo cuadra; Beta se llama «Beta FC» en la ficha (alias en ``dechalaca_alias_equipos.csv``) y su titular es expulsado al 88'.
    - Gama-Delta: la ficha contradice a SofaScore, pero poco (Gama: titular que sale al 80' con 90 minutos y suplente que entra al 60' con 20) y trae un dorsal que no existe (Fantasma).
    - Tercer partido (Alfa-Gama): sin ficha, todo estimado. Una ficha de «Club Raro» no cruza con ningún club.
    """
    folder = data_dir / "2026" / "dechalaca" / "curated"
    folder.mkdir(parents=True, exist_ok=True)
    matches = pd.DataFrame(
        [
            {"match_uid": "apertura-alfa-beta-fc", "match_id": "alfa-beta-fc", "fase": "apertura", "fecha": "Domingo 01/02/2026", "local": "Alfa", "visitante": "Beta FC", "dt_local": "DT Alfa", "dt_visitante": "DT Beta"},
            {"match_uid": "apertura-gama-delta", "match_id": "gama-delta", "fase": "apertura", "fecha": "Lunes 02/02/2026", "local": "Gama", "visitante": "Delta", "dt_local": "DT Gama", "dt_visitante": "DT Delta"},
            {"match_uid": "apertura-club-raro-alfa", "match_id": "club-raro-alfa", "fase": "apertura", "fecha": "Lunes 09/02/2026", "local": "Club Raro", "visitante": "Alfa", "dt_local": "DT Raro", "dt_visitante": "DT Alfa"},
        ]
    )
    matches.to_parquet(folder / "matches.parquet", index=False)

    def row(uid: str, team: str, name: str, shirt: int, starter: bool, enters=None, leaves=None) -> dict:
        key = " ".join(sorted(name.replace(",", " ").lower().split()))
        return {"match_uid": uid, "match_id": uid.replace("apertura-", ""), "equipo": team, "jugador": name, "dorsal": float(shirt), "posicion": None, "es_titular": starter,
                "min_entra": enters, "min_sale": leaves, "nota": 12.0, "player_key": key, "jugador_display": name}

    ab, gd = "apertura-alfa-beta-fc", "apertura-gama-delta"
    pd.DataFrame(
        [
            row(ab, "Alfa", "Jugador Uno, Alfa", 1, True), row(ab, "Alfa", "Jugador Dos, Alfa", 2, False, enters=70.0),
            row(ab, "Beta FC", "Jugador Uno, Beta", 1, True), row(ab, "Beta FC", "Jugador Dos, Beta", 2, False, enters=70.0), row(ab, "Beta FC", "Jugador Banca, Beta", 12, False),
            row(gd, "Gama", "Jugador Uno, Gama", 1, True, leaves=80.0), row(gd, "Gama", "Jugador Dos, Gama", 2, False, enters=60.0),
            row(gd, "Delta", "Jugador Uno, Delta", 1, True), row(gd, "Delta", "Jugador Dos, Delta", 2, False, enters=70.0), row(gd, "Delta", "Jugador Fantasma, Uno", 55, True),
        ]
    ).to_parquet(folder / "lineups.parquet", index=False)
    pd.DataFrame(
        [
            {"match_uid": ab, "match_id": "alfa-beta-fc", "equipo": "Beta FC", "jugador": "Jugador Uno, Beta", "tipo": "roja", "minuto": 88.0, "player_key": "beta jugador uno", "jugador_display": "Jugador Uno, Beta"},
            {"match_uid": ab, "match_id": "alfa-beta-fc", "equipo": "Alfa", "jugador": "Jugador Uno, Alfa", "tipo": "amarilla", "minuto": 30.0, "player_key": "alfa jugador uno", "jugador_display": "Jugador Uno, Alfa"},
        ]
    ).to_parquet(folder / "cards.parquet", index=False)
    pd.DataFrame([{"dechalaca_nombre": "Beta FC", "team_id": 2, "club": "Beta", "evidencia": "prueba"}]).to_csv(analytics_dir / "dechalaca_alias_equipos.csv", index=False, encoding="utf-8-sig")


LINEUP_ID_OFFSET = 900_000  # el endpoint de alineaciones numera los clubes distinto que los partidos: el build debe tomar el equipo del partido


def make_web_inputs(root: Path) -> WebInputs:
    data_dir, analytics_dir, images_dir = root / "data", root / "analytics", root / "images" / "players"
    images_dir.mkdir(parents=True)
    (images_dir / "11.png").write_bytes(PNG)  # solo el jugador 11 tiene foto
    played: dict[int, list[int]] = {}
    shots, probability, importance, lineups = [], [], [], []

    for season in SEASONS:
        folder = data_dir / str(season) / "dashboard" / "current"
        folder.mkdir(parents=True)
        matches = pd.DataFrame(_match_rows(season))
        matches.to_parquet(folder / "matches.parquet", index=False)
        pd.DataFrame(
            [
                {"team_id": team, "short_name": name, "full_name": f"Club {name}", "team_colors": color, "is_altitude_team": False,
                 "competitiveness_level": level if (season == 2026 or team != 3) else None, "stadium_id": team, "stadium_name_city": f"Estadio {name} / Ciudad {name}",
                 "province": "Lima", "department": "Lima", "region": "Centro"}
                for team, (name, color, level) in TEAMS.items()
            ]
        ).to_parquet(folder / "teams.parquet", index=False)
        pd.DataFrame(
            [{"player_id": team * 10 + n, "name": f"Jugador {team}{n}", "short_name": f"J{team}{n}", "position": "F", "team_id": team, "dateofbirth": None, "age_jan_2026": 25} for team in TEAMS for n in (1, 2)]
        ).to_parquet(folder / "players.parquet", index=False)

        normal = matches[matches["home_score"].notna() & (matches["status"] != "annulled")]
        played[season] = [int(match_id) for match_id in normal["match_id"]]
        pm_rows, hm_rows, momentum, stats, positions = [], [], [], [], []
        for row in normal.itertuples():
            for team in (row.home_id, row.away_id):
                for n in (1, 2):
                    omitted = n == 2  # SofaScore omite las estadísticas en cero: el suplente llega con goles, asistencias y paradas nulos
                    pm_rows.append({"match_id": row.match_id, "player_id": team * 10 + n, "name": f"Jugador {team}{n}", "team_id": team, "position": "F", "minutesplayed": 90 if n == 1 else 20,
                                    "goals": None if omitted else int(team == row.home_id and row.home_score > 0), "assists": None if omitted else 0, "yellowcards": None, "redcards": None,
                                    "saves": None if omitted else 0, "fouls": 1, "penaltywon": 0, "penaltysave": 0, "penaltyconceded": 0, "rating": 6.5 + n / 10})
        for match_id in played[season][:2]:
            hm_rows += [{"match_id": match_id, "player_id": 11, "team_id": 1, "team_name": "Alfa", "name": "Jugador 11", "x": 40 + i * 5, "y": 30 + i * 8} for i in range(5)]
        for number, match_id in enumerate(played[season][::2]):
            momentum.append({"match_id": match_id, "minute": 1, "value": 5, "dominant_side": "home"})
            momentum.append({"match_id": match_id, "minute": 2.0, "value": -3, "dominant_side": "away"})
            momentum.append({"match_id": match_id, "minute": 45.5, "value": 4, "dominant_side": "home"})  # bloque de descuento del primer tiempo
            if number == 0:
                momentum.append({"match_id": match_id, "minute": -14.0, "value": 0, "dominant_side": "neutral"})  # punto inválido del origen: no se publica
                momentum.append({"match_id": match_id, "minute": 2.0, "value": -5, "dominant_side": "away"})  # minuto repetido: se promedia con el anterior (-4)
        for number, match_id in enumerate(played[season][:3]):
            stats.append({"MATCH_ID": match_id, "KEY": "expectedGoals", "PERIOD": "ALL", "HOMEVALUE": 1.1, "AWAYVALUE": 0.8})
            stats.append({"MATCH_ID": match_id, "KEY": "yellowCards", "PERIOD": "ALL", "HOMEVALUE": 2.0, "AWAYVALUE": 1.0})
            stats.append({"MATCH_ID": match_id, "KEY": "yellowCards", "PERIOD": "1ST", "HOMEVALUE": 1.0, "AWAYVALUE": 0.0})  # otros periodos no cuentan
            for key, (home_value, away_value) in TEAM_STATS.items():
                stats.append({"MATCH_ID": match_id, "KEY": key, "PERIOD": "ALL", "HOMEVALUE": home_value, "AWAYVALUE": away_value})
            stats.append({"MATCH_ID": match_id, "KEY": "aerialDuelsPercentage", "PERIOD": "ALL", "HOMEVALUE": 6.0, "AWAYVALUE": 16.0, "HOMETOTAL": 22.0, "AWAYTOTAL": 22.0})  # «aciertos/intentos»
            stats.append({"MATCH_ID": match_id, "KEY": "totalShotsOnGoal", "PERIOD": "ALL", "HOMEVALUE": 10.0, "AWAYVALUE": 8.0})  # SofaScore repite la clave en dos grupos
            stats.append({"MATCH_ID": match_id, "KEY": "ballPossession", "PERIOD": "1ST", "HOMEVALUE": 50.0, "AWAYVALUE": 50.0})
            if number == 0:  # SofaScore solo trae las rojas cuando las hay: el resto de los partidos las omite
                stats.append({"MATCH_ID": match_id, "KEY": "redCards", "PERIOD": "ALL", "HOMEVALUE": 1.0, "AWAYVALUE": 0.0})
            home, away = matches.loc[matches["match_id"] == match_id, ["home_id", "away_id"]].iloc[0]
            for team in (home, away):
                for n in (1, 2):  # el titular (1) trae más toques que el suplente (2)
                    positions.append({"match_id": match_id, "player_id": team * 10 + n, "team_id": team, "team_name": TEAMS[team][0], "name": f"Jugador {team}{n}", "shirt_number": n,
                                      "position": "F", "average_x": 50.0 + team + 10 * (n - 1), "average_y": 40.0 + 5 * n, "points_count": 40 if n == 1 else 8, "is_starter": n == 1})
            if number == 1:  # el local de este partido trae diez titulares marcados (más que el mínimo de ocho): la alineación sale de ellos y no de los minutos
                positions += [{"match_id": match_id, "player_id": 7000 + i, "team_id": home, "team_name": TEAMS[home][0], "name": f"Titular {i}", "shirt_number": 20 + i, "position": "D",
                               "average_x": 20.0 + 5 * i, "average_y": 10.0 + 8 * i, "points_count": 30, "is_starter": True} for i in range(9)]
            if number == 0:  # un jugador sin coordenadas no se publica; uno repetido deja la fila con más toques
                positions.append({"match_id": match_id, "player_id": 999, "team_id": home, "average_x": float("nan"), "average_y": 50.0, "points_count": 99, "is_starter": True})
                positions.append({"match_id": match_id, "player_id": home * 10 + 1, "team_id": home, "average_x": 1.0, "average_y": 1.0, "points_count": 3, "is_starter": True})
        # Registro de scrapeo: de los momentum que faltan, uno dio 404, uno error, uno bloqueo y el resto nunca se pidió.
        ledger_modes = {1: "vacio", 3: "error", 5: "bloqueado"}
        ledger_path = data_dir / str(season) / "raw"
        ledger_path.mkdir(parents=True, exist_ok=True)
        (ledger_path / "scrape_ledger.jsonl").write_text(
            "".join(json.dumps({"ts": "2026-11-26T10:00:00+00:00", "mode": "momentum", "match_id": played[season][index], "status": status}) + "\n" for index, status in ledger_modes.items() if index < len(played[season])),
            encoding="utf-8",
        )
        pd.DataFrame(pm_rows).to_parquet(folder / "player_match.parquet", index=False)
        staging = data_dir / str(season) / "staging"
        staging.mkdir(parents=True, exist_ok=True)
        pd.DataFrame(  # «Player Stats»: los mismos jugadores y partidos con nombres de columna de SofaScore; el titular trae el detalle (toques, pases clave) y el suplente no
            [
                {"id": row["player_id"], "teamId": row["team_id"], "match_id": row["match_id"], "position": "F", "substitute": row["player_id"] % 10 == 2, "minutesPlayed": float(row["minutesplayed"]), "rating": row["rating"],
                 "dateOfBirthTimestamp": 946684800.0 + (row["player_id"] % 10) * 31622400.0, "height": 175.0 + row["team_id"], "touches": 30.0, "goals": row["goals"], "goalAssist": row["assists"],
                 "keyPass": float(row["team_id"]) if row["player_id"] % 10 == 1 else None, "totalPass": 40.0, "accuratePass": 30.0 + row["team_id"]}
                for row in pm_rows
            ]
        ).to_parquet(staging / "player_stats_raw.parquet", index=False)
        pd.DataFrame(hm_rows).to_parquet(folder / "heatmap_points.parquet", index=False)
        pd.DataFrame(momentum).to_parquet(folder / "match_momentum.parquet", index=False)
        pd.DataFrame(stats).to_parquet(folder / "team_stats.parquet", index=False)
        pd.DataFrame(positions).to_parquet(folder / "average_positions.parquet", index=False)

        for row in normal.itertuples():
            for side, team in (("home", row.home_id), ("away", row.away_id)):
                for n in range(2):
                    shots.append({"season": season, "match_id": row.match_id, "shot_id": row.match_id * 10 + (0 if side == "home" else 5) + n, "player_id": team * 10 + 1, "name": f"Jugador {team}1",
                                  "team_id": team, "team_name": TEAMS[team][0], "is_home": side == "home", "shot_type": "miss", "situation": "regular", "body_part": "right-foot",
                                  "time": 10 + n * 30, "x": 8.0 + 6 * n, "y": 45.0 + 5 * n, "is_goal": int(n == 0 and side == "home" and row.home_score > 0), "xg": 0.1 + 0.2 * n, "xg_source": "oos"})
                lineups.append({"season": season, "match_id": row.match_id, "side": side, "team_id": team + LINEUP_ID_OFFSET, "formation": "4-3-3", "confirmed": True, "expected": "4-3-3", "counted": "4-3-3",
                                "diff": "", "consistent": True, "defenders_ok": not (season == 2026 and row.match_id == played[2026][0] and side == "away"), "reason": ""})
        for tournament in ("Apertura", "Clausura"):
            names = matches[matches["tournament"] == f"Liga 1, {tournament}"]
            seen: dict[int, int] = {}
            for row in names.sort_values(["round_number", "match_id"]).itertuples():
                if row.match_id not in played[season]:
                    continue
                for team in (row.home_id, row.away_id):
                    before = seen.get(team, 0)
                    importance.append({"season": season, "tour": tournament, "match_id": row.match_id, "round_number": row.round_number, "date": pd.NaT, "team_id": team, "matches_before": before,
                                       "points_before": before * 1.0, "matches_remaining": 3 - before, "threshold_used": 40.0 if before < 2 else 37.0, "points_needed": 40.0 - before,
                                       "lives": 3 - before, "band": 1, "band_name": "Baja", "team_name": TEAMS[team][0]})
                    seen[team] = before + 1
            for team in TEAMS:  # probabilidad tras cada partido del equipo (k = partidos jugados); 0,1 · (k + 1) basta para probar el antes y el después
                own = [row.match_id for row in names.sort_values(["round_number", "match_id"]).itertuples() if row.match_id in played[season] and team in (row.home_id, row.away_id)]
                for k in range(len(own) + 1):
                    probability.append({"season": season, "tour": tournament, "match_id": float("nan") if k == 0 else float(own[k - 1]), "team_id": team, "k": k, "p_title": round(0.1 * (k + 1), 2),
                                        "points": k, "rating": 1450.0, "team_name": TEAMS[team][0]})

    for folder_name, frame, filename in (("xg-prototipo", pd.DataFrame(shots), "xg_tiros.parquet"), ("title-race", pd.DataFrame(importance), "importancia_equipo_partido.parquet"),
                                         ("title-race", pd.DataFrame(probability), "probabilidad_titulo.parquet"), ("formaciones", pd.DataFrame(lineups), "formaciones_equipo_partido.parquet")):
        (analytics_dir / folder_name).mkdir(parents=True, exist_ok=True)
        frame.to_parquet(analytics_dir / folder_name / filename, index=False)
    pd.DataFrame([{"season": s, "tiros_modelo": 10, "log_loss_modelo": 0.25, "log_loss_solo_distancia": 0.26, "log_loss_constante": 0.3, "auc": 0.79, "brier": 0.07, "xG_total": 5.0, "goles": 5} for s in SEASONS]).to_csv(
        analytics_dir / "xg-prototipo" / "xg_validacion.csv", index=False
    )
    (analytics_dir / "title-race" / "parametros_elo.json").write_text(
        json.dumps({"params": {"k": 20, "home": 70, "altitude": 60, "regression": 0.0, "draw_max": 0.32, "initial": 1450}, "sigma": 120.0, "n_sim": 3000, "fit_seasons": [2025], "perdida_ajuste": 0.94, "fuera_de_muestra": {}}), encoding="utf-8"
    )
    pd.DataFrame(
        [{"estadio": f"Estadio {name}", "ciudad_en_el_maestro": f"Ciudad {name}", "latitud": -12.0, "longitud": -77.0, "precision_ubicacion": "estadio", "altitud_msnm": 100 * team, "fuente_altitud": "prueba"} for team, (name, _, _) in TEAMS.items()]
    ).to_csv(analytics_dir / "altitud_estadios_medida.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame([{"team_id": 3, "equipo": "Gama", "nivel_asignado": "Promedio", "origen": "prueba"}, {"team_id": 4, "equipo": "Delta", "nivel_asignado": "Descenso", "origen": "prueba"}]).to_csv(
        analytics_dir / "nivel_competitividad_faltante.csv", index=False, encoding="utf-8-sig"
    )
    pd.DataFrame([{"season": 2026, "tournament": "Apertura", "team_id": 4, "team": "Delta", "pj": 0, "pg": 0, "pe": 0, "pp": 0, "gf": 0, "gc": 0, "points": -3, "motivo": "deuda", "fuente": "prueba"}]).to_csv(
        data_dir / "ajustes_tabla.csv", index=False
    )
    pd.DataFrame([{"season": 2026, "kind": "venue", "scope": "partidos de local de Delta", "reason": "sin estadio en origen", "source": "prueba"}]).to_csv(data_dir / "known_gaps.csv", index=False)
    pd.DataFrame([{"liga": "liga-1", "temporada": 2025, "partido": NOTED_MATCH, "motivo": NOTE_MOTIVO, "fuente": NOTE_FUENTE, "url": "", "consultado": "2026-12-19"}]).to_csv(
        analytics_dir / "partidos_motivos.csv", index=False, encoding="utf-8-sig"
    )
    _write_dechalaca(data_dir, analytics_dir)
    return WebInputs(data_dir, analytics_dir, images_dir, played)
