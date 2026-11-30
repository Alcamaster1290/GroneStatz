from __future__ import annotations

import argparse
import csv
from pathlib import Path

from . import config
from .build_parquets import build_parquets
from .fetch import fetch_html
from .ficha_parser import parse_goals
from .ficha_sheet import extract_sheet_url, parse_ficha_sheet
from .index_scraper import parse_index
from .models import Match
from .staging import build_match_record, validate_record, write_record
from .util import safe_stem


def _log_row(path: Path, header: list[str], row: list) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    new = not path.exists()
    with path.open("a", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        if new:
            w.writerow(header)
        w.writerow(row)


def discover_matches(layout, *, force: bool = False) -> list[Match]:
    matches: list[Match] = []
    for fase, base_url in config.PHASES.items():
        cache = layout.raw_dir / "index" / f"{fase}.html"
        html = fetch_html(base_url, cache, force=force)
        matches.extend(parse_index(html, fase=fase, base_url=base_url))
    return matches


def write_manifest(matches: list[Match], layout) -> Path:
    manifest = layout.raw_dir / "matches_manifest.csv"
    manifest.parent.mkdir(parents=True, exist_ok=True)
    with manifest.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["match_id", "fase", "local", "visitante", "goles_local", "goles_visitante", "url"])
        for m in matches:
            w.writerow([m.match_id, m.fase, m.local, m.visitante, m.goles_local, m.goles_visitante, m.url])
    return manifest


def process_match(m: Match, layout, *, force: bool = False) -> list[str]:
    """Descarga ficha + sheet, parsea capa1+capa2, valida y escribe staging JSON.

    Devuelve la lista de issues de validación (vacía si todo ok).
    """
    stem = safe_stem(m.match_id)
    article_html = fetch_html(m.url, layout.raw_dir / "fichas" / f"{stem}.html", force=force)
    static_goals = parse_goals(article_html, match_id=m.match_id)

    sheet_url = extract_sheet_url(article_html)
    if sheet_url:
        sheet_html = fetch_html(sheet_url, layout.raw_dir / "sheets" / f"{stem}.html", force=force)
        capa2 = parse_ficha_sheet(sheet_html, match=m)
    else:
        capa2 = {"meta": {}, "goals": [], "lineups": [], "cards": []}
        _log_row(layout.raw_dir / "fallback_needed.csv",
                 ["match_id", "motivo"], [m.match_id, "sin google sheet embebido"])

    rec = build_match_record(m, static_goals=static_goals, capa2=capa2)
    write_record(rec, layout.staging_dir)
    return validate_record(rec)


def main() -> None:
    ap = argparse.ArgumentParser(description="Scraper Liga 3 2025 (AL B / U B) desde dechalaca")
    ap.add_argument("--layer1-only", action="store_true",
                    help="solo descubrir + descargar fichas estáticas (sin sheets ni staging)")
    ap.add_argument("--no-build", action="store_true", help="no construir parquets al final")
    ap.add_argument("--force", action="store_true", help="ignora cache y re-descarga")
    args = ap.parse_args()

    layout = config.layout()
    matches = discover_matches(layout, force=args.force)
    manifest = write_manifest(matches, layout)
    print(f"Partidos objetivo descubiertos: {len(matches)} -> {manifest}")

    if args.layer1_only:
        for m in matches:
            stem = safe_stem(m.match_id)
            try:
                fetch_html(m.url, layout.raw_dir / "fichas" / f"{stem}.html", force=args.force)
            except Exception as err:  # noqa: BLE001
                _log_row(layout.raw_dir / "errors.csv", ["match_id", "stage", "error"],
                         [m.match_id, "fetch_ficha", repr(err)])
        print("Fichas estáticas descargadas (cache en raw/fichas/).")
        return

    review = layout.staging_dir / "review_manual.csv"
    processed = 0
    for m in matches:
        try:
            issues = process_match(m, layout, force=args.force)
            processed += 1
            for i in issues:
                _log_row(review, ["match_id", "issue"], [m.match_id, i])
        except Exception as err:  # noqa: BLE001
            _log_row(layout.raw_dir / "errors.csv", ["match_id", "stage", "error"],
                     [m.match_id, "process", repr(err)])
    print(f"Partidos procesados a staging: {processed}/{len(matches)}")

    if not args.no_build:
        build_parquets(staging_dir=layout.staging_dir, curated_dir=layout.curated_dir)
        print(f"Parquets curated escritos en {layout.curated_dir}")


if __name__ == "__main__":
    main()
