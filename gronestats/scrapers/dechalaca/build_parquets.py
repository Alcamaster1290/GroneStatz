from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from .normalize import (
    attach_player_keys,
    drop_excluded_players,
    canonical_club,
    fold,
    load_player_aliases,
    load_unassigned_dorsals,
    parse_fecha_iso,
    resolve_people,
    resolve_players,
    unassign_dorsals,
)
from .quality import audit
from .util import match_stem

_MATCH_COLS = ["match_id", "fase", "fecha", "local", "visitante",
               "goles_local", "goles_visitante", "penales_local", "penales_visitante", "arbitro", "estadio",
               "dt_local", "dt_visitante", "url", "walkover", "articulo_goles_local", "articulo_goles_visitante"]
_MATCH_EXTRA = ["match_uid", "fecha_iso", "dia_semana_ok", "match_key",
                "dt_local_key", "dt_local_display", "dt_visitante_key", "dt_visitante_display"]
_UID = "match_uid"  # fase + slug: el slug solo puede repetirse entre fases o ligas, esto no
_GOAL_COLS = ["match_id", "equipo", "jugador", "minuto", "es_autogol", "equipo_jugador"]  # `equipo` = a quién se acredita; `equipo_jugador` = club del anotador
_LINEUP_COLS = ["match_id", "equipo", "jugador", "dorsal", "posicion",
                "es_titular", "min_entra", "min_sale", "nota"]
_CARD_COLS = ["match_id", "equipo", "jugador", "tipo", "minuto"]
_KEY_COLS = ["player_key", "jugador_display"]
_PLAYER_COLS = ["equipo", "player_key", "jugador_display", "variantes", "dorsales", "partidos"]
_COACH_COLS = ["coach_key", "coach_display", "variantes", "clubes", "partidos", "primera_fecha", "ultima_fecha"]


def _load_records(staging_dir: Path) -> list[dict]:
    return [json.loads(p.read_text(encoding="utf-8"))
            for p in sorted(staging_dir.glob("*.json"))]


def _with_canonical_clubs(rec: dict, aliases: dict[str, str]) -> dict:
    """El registro con el nombre normalizado de cada club (partido, goles, alineaciones y tarjetas); el staging conserva lo que escribió el sitio."""
    if not aliases:
        return rec
    fix = lambda name: canonical_club(name, aliases)  # noqa: E731
    return {
        **rec,
        "local": fix(rec["local"]),
        "visitante": fix(rec["visitante"]),
        **{key: [{**row, "equipo": fix(row.get("equipo"))} for row in rec.get(key, [])] for key in ("goals", "lineups", "cards")},
    }


def _enrich_matches(matches: pd.DataFrame, coach_aliases: dict[tuple[str, str], tuple[str, str]] | None = None) -> pd.DataFrame:
    """Fecha en ISO, clave estable del partido (fecha + clubes, no el slug) y técnicos con su clave (con los alias de técnico de cada club)."""
    parsed = [parse_fecha_iso(f) for f in matches["fecha"]]
    matches["fecha_iso"] = [d.isoformat() if d else None for d, _ in parsed]
    matches["dia_semana_ok"] = pd.Series([ok for _, ok in parsed], dtype="object")
    matches["match_key"] = [f"{d or ''}|{fold(lo)}|{fold(vi)}" for d, lo, vi in zip(matches["fecha_iso"], matches["local"], matches["visitante"])]
    people = resolve_people(pd.concat([matches["dt_local"], matches["dt_visitante"]], ignore_index=True))
    for side in ("local", "visitante"):
        col = f"dt_{side}"
        matches[f"{col}_key"] = [people.get(n, ("", None))[0] if isinstance(n, str) else "" for n in matches[col]]
        matches[f"{col}_display"] = [people.get(n, ("", None))[1] if isinstance(n, str) else None for n in matches[col]]
        for i, (club, key) in enumerate(zip(matches[side], matches[f"{col}_key"])):
            hit = (coach_aliases or {}).get((fold(club), key))
            if hit:
                matches.iloc[i, matches.columns.get_loc(f"{col}_key")], matches.iloc[i, matches.columns.get_loc(f"{col}_display")] = hit
    return matches


def _without_doubtful_penalties(matches: pd.DataFrame) -> pd.DataFrame:
    """Deja vacíos los dos penales de un partido cuya tanda no es coherente (solo un lado con valor, iguales o negativos).

    `matches.parquet` garantiza que los penales vienen ambos con valor o ambos vacíos, y que una tanda con valor tiene ganador; lo dudoso se avisa en el reporte (`audit`, comprobación `penales`)."""
    local, visitante = matches["penales_local"], matches["penales_visitante"]
    coherente = (local.notna() & visitante.notna() & (local >= 0) & (visitante >= 0) & (local != visitante)).fillna(False).astype(bool)
    dudoso = (local.notna() | visitante.notna()) & ~coherente
    matches.loc[dudoso, ["penales_local", "penales_visitante"]] = pd.NA
    return matches


def _coaches(matches: pd.DataFrame) -> pd.DataFrame:
    sides = pd.concat(
        [
            matches[["match_id", "fecha_iso", "local", "dt_local", "dt_local_key", "dt_local_display"]].set_axis(["match_id", "fecha_iso", "club", "dt", "coach_key", "coach_display"], axis=1),
            matches[["match_id", "fecha_iso", "visitante", "dt_visitante", "dt_visitante_key", "dt_visitante_display"]].set_axis(["match_id", "fecha_iso", "club", "dt", "coach_key", "coach_display"], axis=1),
        ],
        ignore_index=True,
    )
    sides = sides[sides["coach_key"].astype(bool)]
    if sides.empty:
        return pd.DataFrame(columns=_COACH_COLS)
    return (
        sides.groupby("coach_key")
        .agg(
            coach_display=("coach_display", "first"),
            variantes=("dt", lambda s: " | ".join(sorted(set(s)))),
            clubes=("club", lambda s: " | ".join(sorted(set(s)))),
            partidos=("match_id", "nunique"),
            primera_fecha=("fecha_iso", lambda s: s.dropna().min() if s.notna().any() else None),
            ultima_fecha=("fecha_iso", lambda s: s.dropna().max() if s.notna().any() else None),
        )
        .reset_index()[_COACH_COLS]
    )


def build_parquets(*, staging_dir: Path, curated_dir: Path, player_aliases_path: Path | None = None, unassigned_dorsals_path: Path | None = None,
                  excluded_players: set[tuple[str, str]] | None = None, season: int | None = None, club_aliases: dict[str, str] | None = None,
                  coach_aliases: dict[tuple[str, str], tuple[str, str]] | None = None) -> dict:
    """Staging JSON -> parquets curados con claves normalizadas, tablas de jugadores y técnicos y reporte de calidad.

    Las columnas originales se conservan tal cual; lo normalizado va en columnas nuevas. Devuelve un resumen."""
    curated_dir.mkdir(parents=True, exist_ok=True)
    club_aliases = club_aliases or {}
    records = [_with_canonical_clubs(r, club_aliases) for r in _load_records(staging_dir)]

    matches, goals, lineups, cards = [], [], [], []
    for r in records:
        meta = r.get("meta", {})
        uid = match_stem(r["fase"], r["match_id"])
        matches.append({
            "match_uid": uid,
            "match_id": r["match_id"], "fase": r["fase"], "fecha": meta.get("fecha"),
            "local": r["local"], "visitante": r["visitante"],
            "goles_local": r["goles_local"], "goles_visitante": r["goles_visitante"],
            "penales_local": r.get("penales_local"), "penales_visitante": r.get("penales_visitante"),   # los staging anteriores a la tanda de penales no los traen
            "arbitro": meta.get("arbitro"), "estadio": meta.get("estadio"),
            "dt_local": meta.get("dt_local"), "dt_visitante": meta.get("dt_visitante"),
            "url": r["url"], "walkover": bool(r.get("walkover", False)),
            "articulo_goles_local": (r.get("articulo_goles") or [None, None])[0], "articulo_goles_visitante": (r.get("articulo_goles") or [None, None])[1],
        })
        for g in r.get("goals", []):
            own = bool(g.get("es_autogol"))
            rival = r["visitante"] if g.get("equipo") == r["local"] else r["local"]
            goals.append({"match_uid": uid, "match_id": r["match_id"], **{k: g.get(k) for k in ("equipo", "jugador", "minuto")},
                          "es_autogol": own, "equipo_jugador": rival if own else g.get("equipo")})
        for l in r.get("lineups", []):
            lineups.append({"match_uid": uid, "match_id": r["match_id"], **{k: l.get(k) for k in
                            ("equipo", "jugador", "dorsal", "posicion", "es_titular", "min_entra", "min_sale", "nota")}})
        for c in r.get("cards", []):
            cards.append({"match_uid": uid, "match_id": r["match_id"], **{k: c.get(k) for k in ("equipo", "jugador", "tipo", "minuto")}})

    df_matches = _enrich_matches(pd.DataFrame(matches, columns=[_UID] + _MATCH_COLS), coach_aliases)
    for col in ("articulo_goles_local", "articulo_goles_visitante", "penales_local", "penales_visitante"):   # goles que cuenta el artículo (vacío si no se pudo atribuir) y goles de la tanda (vacío sin tanda)
        df_matches[col] = pd.to_numeric(df_matches[col], errors="coerce").astype("Int64")
    df_lineups = pd.DataFrame(lineups, columns=[_UID] + _LINEUP_COLS)
    df_goals = pd.DataFrame(goals, columns=[_UID] + _GOAL_COLS)
    df_cards = pd.DataFrame(cards, columns=[_UID] + _CARD_COLS)
    # una columna entera de vacíos llega como `object`; se fuerza el tipo numérico para que las comparaciones y el parquet sean estables
    for frame, columns in ((df_lineups, ("dorsal", "min_entra", "min_sale", "nota")), (df_goals, ("minuto",)), (df_cards, ("minuto",))):
        for col in columns:
            frame[col] = pd.to_numeric(frame[col], errors="coerce")
    df_lineups = unassign_dorsals(df_lineups, load_unassigned_dorsals(unassigned_dorsals_path, club_aliases))
    df_lineups = drop_excluded_players(df_lineups, excluded_players or set())

    if df_lineups.empty:
        for frame in (df_lineups, df_goals, df_cards):
            for col in _KEY_COLS:
                frame[col] = pd.Series(dtype="object")
        players, review = pd.DataFrame(columns=_PLAYER_COLS), pd.DataFrame()
    else:
        player_aliases = load_player_aliases(player_aliases_path, club_aliases)
        df_lineups, players, review = resolve_players(df_lineups, aliases=player_aliases)
        df_goals = attach_player_keys(df_goals, df_lineups, club_col="equipo_jugador", aliases=player_aliases)
        df_cards = attach_player_keys(df_cards, df_lineups, aliases=player_aliases)

    coaches = _coaches(df_matches)
    report = audit(df_matches, df_goals, df_lineups, df_cards, season=season)
    df_matches = _without_doubtful_penalties(df_matches)   # después de auditar: el reporte dice qué se dejó vacío y por qué

    df_matches[[_UID] + _MATCH_COLS + [c for c in _MATCH_EXTRA if c != _UID]].to_parquet(curated_dir / "matches.parquet", index=False)
    df_goals.to_parquet(curated_dir / "goals.parquet", index=False)
    df_lineups.to_parquet(curated_dir / "lineups.parquet", index=False)
    df_cards.to_parquet(curated_dir / "cards.parquet", index=False)
    players[_PLAYER_COLS].to_parquet(curated_dir / "players.parquet", index=False)
    coaches.to_parquet(curated_dir / "coaches.parquet", index=False)
    report.to_csv(curated_dir / "quality_report.csv", index=False, encoding="utf-8-sig")
    review.to_csv(curated_dir / "players_review.csv", index=False, encoding="utf-8-sig")

    return {
        "matches": len(df_matches),
        "errors": int((report["severity"] == "error").sum()),
        "warnings": int((report["severity"] == "warn").sum()),
        "players_to_review": len(review),
    }
