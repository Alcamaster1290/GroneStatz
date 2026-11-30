from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

_MATCH_COLS = ["match_id", "fase", "fecha", "local", "visitante",
               "goles_local", "goles_visitante", "arbitro", "estadio",
               "dt_local", "dt_visitante", "url"]
_GOAL_COLS = ["match_id", "equipo", "jugador", "minuto"]
_LINEUP_COLS = ["match_id", "equipo", "jugador", "dorsal", "posicion",
                "es_titular", "min_entra", "min_sale", "nota"]
_CARD_COLS = ["match_id", "equipo", "jugador", "tipo", "minuto"]


def _load_records(staging_dir: Path) -> list[dict]:
    return [json.loads(p.read_text(encoding="utf-8"))
            for p in sorted(staging_dir.glob("*.json"))]


def build_parquets(*, staging_dir: Path, curated_dir: Path) -> None:
    curated_dir.mkdir(parents=True, exist_ok=True)
    records = _load_records(staging_dir)

    matches, goals, lineups, cards = [], [], [], []
    for r in records:
        meta = r.get("meta", {})
        matches.append({
            "match_id": r["match_id"], "fase": r["fase"], "fecha": meta.get("fecha"),
            "local": r["local"], "visitante": r["visitante"],
            "goles_local": r["goles_local"], "goles_visitante": r["goles_visitante"],
            "arbitro": meta.get("arbitro"), "estadio": meta.get("estadio"),
            "dt_local": meta.get("dt_local"), "dt_visitante": meta.get("dt_visitante"),
            "url": r["url"],
        })
        for g in r.get("goals", []):
            goals.append({"match_id": r["match_id"], **{k: g.get(k) for k in ("equipo", "jugador", "minuto")}})
        for l in r.get("lineups", []):
            lineups.append({"match_id": r["match_id"], **{k: l.get(k) for k in
                            ("equipo", "jugador", "dorsal", "posicion", "es_titular", "min_entra", "min_sale", "nota")}})
        for c in r.get("cards", []):
            cards.append({"match_id": r["match_id"], **{k: c.get(k) for k in ("equipo", "jugador", "tipo", "minuto")}})

    pd.DataFrame(matches, columns=_MATCH_COLS).to_parquet(curated_dir / "matches.parquet", index=False)
    pd.DataFrame(goals, columns=_GOAL_COLS).to_parquet(curated_dir / "goals.parquet", index=False)
    pd.DataFrame(lineups, columns=_LINEUP_COLS).to_parquet(curated_dir / "lineups.parquet", index=False)
    pd.DataFrame(cards, columns=_CARD_COLS).to_parquet(curated_dir / "cards.parquet", index=False)
