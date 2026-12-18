"""Comprobaciones de consistencia entre las tablas curadas (partidos, goles, alineaciones, tarjetas).

Cada comprobación devuelve filas `severity, check, match_uid, detail` (`match_uid` = fase + slug: el slug solo puede repetirse entre fases). `error` = la relación está rota y el dato no debe
usarse sin mirarlo; `warn` = raro pero posible (un dorsal repetido, una fecha con el día de la semana distinto).
Nada se corrige solo: el reporte alimenta la revisión manual.
"""
from __future__ import annotations

import pandas as pd

MAX_MINUTE = 130
REPORT_COLUMNS = ["severity", "check", "match_uid", "detail"]


def _row(severity: str, check: str, match_uid: str, detail: str) -> dict:
    return {"severity": severity, "check": check, "match_uid": match_uid, "detail": detail}


def audit(matches: pd.DataFrame, goals: pd.DataFrame, lineups: pd.DataFrame, cards: pd.DataFrame, *, season: int | None = None) -> pd.DataFrame:
    out: list[dict] = []
    teams = {r.match_uid: (r.local, r.visitante) for r in matches.itertuples()}

    # 1. cada equipo de goles, tarjetas y alineaciones es el local o el visitante de su partido
    for name, table in (("goles", goals), ("tarjetas", cards), ("alineaciones", lineups)):
        for r in table.itertuples():
            if r.match_uid not in teams or r.equipo not in teams[r.match_uid]:
                out.append(_row("error", "equipo_ajeno", r.match_uid, f"{name}: «{r.equipo}» no juega ese partido"))

    # 2. los goles de cada equipo cuadran con el marcador (no solo la suma)
    per_team = goals.groupby(["match_uid", "equipo"]).size()
    for m in matches.itertuples():
        if getattr(m, "walkover", False):
            continue   # resuelto de oficio: el marcador es administrativo y no hay goles que listar
        # el titular puede estar equivocado (Cantolao-Santos FC decía 2-1 y la hoja, el artículo y Wikipedia dicen 1-2): si el artículo cuenta lo mismo que la hoja, el error lo dice.
        # Solo ayuda a interpretar un error que ya existe: los artículos son demasiado irregulares para avisar por sí solos (en la práctica casi todos los desacuerdos eran del artículo).
        listed = (int(per_team.get((m.match_uid, m.local), 0)), int(per_team.get((m.match_uid, m.visitante), 0)))
        article = (getattr(m, "articulo_goles_local", pd.NA), getattr(m, "articulo_goles_visitante", pd.NA))
        hint = ""
        if not any(pd.isna(x) for x in article) and tuple(int(x) for x in article) == listed != (m.goles_local, m.goles_visitante):
            hint = f" (el artículo cuenta {listed[0]}-{listed[1]}, igual que la hoja: el titular podría estar equivocado)"
        for team, expected in ((m.local, m.goles_local), (m.visitante, m.goles_visitante)):
            got = int(per_team.get((m.match_uid, team), 0))
            if got != expected:
                out.append(_row("error", "goles_vs_marcador", m.match_uid, f"{team}: marcador {expected}, goles listados {got}{hint}"))

    # 3. goleadores y tarjetas pertenecen a la alineación del MISMO equipo
    roster = set(zip(lineups["match_uid"], lineups["equipo"], lineups["player_key"]))
    # (en un autogol el jugador es del club rival: `equipo_jugador`; las tarjetas no la traen)
    for name, table in (("gol", goals), ("tarjeta", cards)):
        for r in table.itertuples():
            club = getattr(r, "equipo_jugador", r.equipo)
            if (r.match_uid, club, r.player_key) not in roster:
                out.append(_row("error", "jugador_fuera_de_alineacion", r.match_uid, f"{name} de {r.jugador} ({club})"))

    # 4. titulares, cambios, dorsales, minutos y notas
    for (match_uid, team), group in lineups.groupby(["match_uid", "equipo"]):
        starters = int(group["es_titular"].sum())
        if starters != 11:
            out.append(_row("error" if not 10 <= starters <= 11 else "warn", "titulares", match_uid, f"{team}: {starters} titulares"))
        entran, salen = int(group["min_entra"].notna().sum()), int(group["min_sale"].notna().sum())
        if entran != salen:
            out.append(_row("warn", "cambios_no_cuadran", match_uid, f"{team}: {entran} entradas y {salen} salidas"))
        repeated = group.groupby("dorsal").filter(lambda x: len(x) > 1)
        for dorsal, same in repeated.groupby("dorsal"):
            out.append(_row("warn", "dorsal_repetido", match_uid, f"{team}: dorsal {int(dorsal)} en " + ", ".join(same["jugador"])))
        if group["player_key"].duplicated().any():
            out.append(_row("error", "jugador_repetido", match_uid, f"{team}: el mismo jugador dos veces"))
    bad_minutes = lineups[(lineups["min_entra"] > MAX_MINUTE) | (lineups["min_sale"] > MAX_MINUTE) | (lineups["min_entra"] > lineups["min_sale"])]
    for r in bad_minutes.itertuples():
        out.append(_row("error", "minutos", r.match_uid, f"{r.jugador}: entra {r.min_entra}, sale {r.min_sale}"))
    for r in lineups[(lineups["nota"] < 0) | (lineups["nota"] > 20)].itertuples():
        out.append(_row("error", "nota_fuera_de_rango", r.match_uid, f"{r.jugador}: nota {r.nota}"))
    yellows = cards[cards["tipo"] == "amarilla"].groupby(["match_uid", "equipo", "player_key"]).size()
    for (match_uid, team, _key), n in yellows[yellows > 2].items():
        out.append(_row("error", "amarillas", match_uid, f"{team}: {n} amarillas al mismo jugador"))

    # 5. fechas y unicidad del partido
    for m in matches.itertuples():
        if pd.isna(m.fecha_iso):
            out.append(_row("error", "fecha", m.match_uid, f"fecha ilegible: «{m.fecha}»"))
            continue
        if m.dia_semana_ok is False:
            out.append(_row("warn", "dia_de_la_semana", m.match_uid, f"«{m.fecha}» no coincide con el día de la semana"))
        # una ficha de otra temporada metida en el índice (p. ej. dos partidos de mayo de 2026 en «Liga1 2025 - Definiciones»); marzo del año siguiente cubre lo que se alarga
        if season is not None and not f"{season}-01-01" <= m.fecha_iso <= f"{season + 1}-03-31":
            out.append(_row("warn", "fecha_fuera_de_temporada", m.match_uid, f"«{m.fecha}» no es de la temporada {season}: ¿ficha mal etiquetada en el índice?"))
    for key, same in matches.groupby("match_key"):
        if len(same) > 1:
            out.append(_row("error", "partido_duplicado", ", ".join(same["match_uid"]), f"mismo partido en {len(same)} fichas: {key}"))

    # 6. técnicos: vacíos y uno solo dirigiendo a dos clubes el mismo día
    for r in matches.itertuples():
        for side, coach in (("local", r.dt_local_key), ("visitante", r.dt_visitante_key)):
            if not coach:
                out.append(_row("warn", "sin_tecnico", r.match_uid, f"sin técnico del {side}"))
    sides = pd.concat(
        [
            matches[["match_uid", "fecha_iso", "local", "dt_local_key"]].set_axis(["match_uid", "fecha_iso", "club", "coach"], axis=1),
            matches[["match_uid", "fecha_iso", "visitante", "dt_visitante_key"]].set_axis(["match_uid", "fecha_iso", "club", "coach"], axis=1),
        ]
    ).dropna(subset=["fecha_iso"])
    sides = sides[sides["coach"].astype(bool)]
    for (day, coach), group in sides.groupby(["fecha_iso", "coach"]):
        if group["club"].nunique() > 1:
            out.append(_row("error", "tecnico_en_dos_clubes", ", ".join(group["match_uid"]), f"{coach} dirige a {', '.join(sorted(group['club'].unique()))} el {day}"))

    # 7. penales: la tanda de un partido definido así trae ambos lados, distintos y sin negativos; `matches.parquet` deja vacíos los que no lo cumplen y aquí se dice cuáles
    if {"penales_local", "penales_visitante"} <= set(matches.columns):
        for m in matches.itertuples():
            local, visitante = m.penales_local, m.penales_visitante
            if pd.isna(local) and pd.isna(visitante):
                continue
            if pd.isna(local) != pd.isna(visitante):
                detail = f"solo un equipo tiene penales (local {'' if pd.isna(local) else int(local)}, visitante {'' if pd.isna(visitante) else int(visitante)})"
            elif local < 0 or visitante < 0:
                detail = f"penales negativos: {int(local)}-{int(visitante)}"
            elif local == visitante:
                detail = f"penales iguales ({int(local)}-{int(visitante)}): una tanda tiene ganador"
            else:
                continue
            out.append(_row("warn", "penales", m.match_uid, f"{detail}; se dejan vacíos en matches.parquet"))

    return pd.DataFrame(out, columns=REPORT_COLUMNS)
