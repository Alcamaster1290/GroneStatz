"""Genera UNA VEZ ``partidos_motivos.csv``: el motivo y la fuente de cada walkover, anulación o adjudicación que ya tenemos en memoria.

Después de generarlo el CSV es la fuente de verdad: se corrige y se amplía a mano, y este script no lo pisa (ver «Idempotente»).

De dónde sale cada dato (todo ya está en el repo; aquí no se busca nada en la web):

* Liga 2 y 3: ``movimientos_clubes.csv`` (columna ``partidos_afectados``: los ``slug`` de los partidos, y ``fuentes``: las URL y la fecha de consulta) más el detalle por club de
  ``docs/recursos-dashboard/movimientos-de-clubes-fuentes.md``. El tercer walkover de Diablos Rojos de Juliaca (03-08-2025) no está en ``partidos_afectados``: su motivo es el de
  ``competiciones_huecos.csv`` y sus URL son las de su fila de movimientos.
* Liga 1: los cinco partidos anulados de Binacional (``movimientos_clubes.csv``, con el número de fecha de ``resultados_oficiales.csv``) y el Ayacucho-Comerciantes Unidos adjudicado
  (``resultados_oficiales.csv``: su única fuente es Wikipedia y la fuente lo dice).

Los textos de cada club están escritos a mano abajo (``GROUPS``): cada frase dice lo que dicen las fuentes y nada más; si una fuente es Wikipedia o el dato es de confianza media,
lo dice. Para cada partido de Liga 2 y 3 el script comprueba además, contra el release de competiciones, que el partido existe, es un walkover y lo pierde el club al que
se refiere el texto; para Liga 1, que el partido existe con su estado.

Sin nombrar a DeChalaca ni a SofaScore (la web pública no los nombra): una URL de esos sitios se deja fuera y las reglas de ``match_notes`` rechazan esas palabras en el motivo y la fuente.

Idempotente: con el mismo origen produce el mismo archivo byte a byte. Si el CSV ya existe e igual al generado dice «sin cambios»; si existe y es distinto (se editó a mano) NO lo pisa
y sale con error, salvo ``--force``.

Uso (desde la raíz del repo)::

    py -3.11 scripts/generar_partidos_motivos.py            # escribe docs/recursos-dashboard/datos-de-apoyo/partidos_motivos.csv
    py -3.11 scripts/generar_partidos_motivos.py --dry-run  # solo valida e imprime la cobertura
"""

from __future__ import annotations

import argparse
import csv
import io
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from gronestats.web_bundle.match_notes import COLUMNS, NOTES_FILE, forbidden_word, load_match_notes  # noqa: E402

SUPPORT = REPO / "docs" / "recursos-dashboard" / "datos-de-apoyo"
OFFICIAL = REPO / "gronestats" / "data" / "Liga 1 Peru" / "resultados_oficiales.csv"
COMPETITIONS_RELEASE = REPO / "gronestats" / "data" / "competiciones" / "web" / "current"
LIGA1_RELEASE = REPO / "gronestats" / "data" / "Liga 1 Peru" / "web" / "current"
CONSULTED = re.compile(r"\s*\(consultado (\d{4}-\d{2}-\d{2})\)\s*$")

WIKI_PRESS = "futbolperuano.com y Wikipedia, consultado 2026-12-16"


@dataclass
class Group:
    """Los partidos de un club en una edición: ``individual`` son los de texto propio (``slug``: motivo) y ``default`` el del resto de ``partidos_afectados``."""
    club_id: str                  # club_id de la fila de movimientos_clubes.csv de la que salen las URL y la fecha de consulta
    liga: str
    season: int
    club: str                     # club_key del que pierde, para comprobar contra el release
    fuente: str
    default: str
    individual: dict[str, str] = field(default_factory=dict)


# Dos partidos con el mismo rival de los que las fuentes citan uno solo (y no dicen cuál): el texto vale para los dos y no atribuye a ninguno lo que es del otro.
RAUKER_UDA = (
    "Uno de los dos partidos de Rauker FC ante UDA fue su walkover de la fecha 3; el otro se dio por perdido 3-0 tras su descenso (la FPF le dio por perdidos los partidos desde la fecha 4). "
    "Las fuentes no precisan cuál."
)
CORAZON_MELGAR = (
    "Uno de los dos partidos de Corazón de León ante FBC Melgar B fue su primer walkover (12 jul 2026, falta de ambulancia); el otro se dio por perdido tras quedar fuera del torneo. "
    "Las fuentes no precisan cuál."
)

GROUPS = (
    Group(
        "411450", "liga-2", 2023, "alfonso-ugarte", "RPP y Wikipedia, consultado 2026-12-16",
        "La Comisión Disciplinaria de la FPF descendió a Alfonso Ugarte el 14 sep 2023 por dos walkovers y lo declaró perdedor 0-3 en todos los partidos que le quedaban.",
        {
            "2023-08-17-alfonso-ugarte-union-huaral": "Walkover de Alfonso Ugarte ante Unión Huaral (fecha 20). Junto con el de Carlos Stein, la Comisión Disciplinaria de la FPF lo descendió administrativamente el 14 sep 2023.",
            "2023-09-05-carlos-stein-alfonso-ugarte": "Walkover de Alfonso Ugarte ante Carlos Stein (fecha 23). Junto con el de Unión Huaral, la Comisión Disciplinaria de la FPF lo descendió administrativamente el 14 sep 2023.",
        },
    ),
    Group(
        "7031", "liga-2", 2024, "deportivo-municipal", "Infobae y Wikipedia, consultado 2026-12-16",
        "A Deportivo Municipal se le dieron por perdidos partidos de la Liga 2 2024 por sanciones de licencia: según Infobae tuvo suspensiones parciales y luego la FPF le revocó la Licencia A por deudas (Res. 157-CL-FPF-2024).",
    ),
    Group(
        "1092534", "liga-3", 2025, "rauker-fc", WIKI_PRESS,
        "Rauker FC acumuló walkovers (fechas 2 y 3); la Comisión Disciplinaria de la FPF lo descendió y le dio por perdidos 3-0 los partidos desde la fecha 4.",
        {
            "2025-05-04-nuevo-san-cristobal-rauker-fc": "Walkover de Rauker FC ante Nuevo San Cristóbal (fecha 2). Tras acumular walkovers, la Comisión Disciplinaria de la FPF lo descendió y le dio por perdidos 3-0 los partidos desde la fecha 4.",
            **dict.fromkeys(("w-o-uda-rauker-fc", "w-o-rauker-fc-uda"), RAUKER_UDA),
        },
    ),
    Group(
        "511208", "liga-2", 2026, "fc-san-marcos", WIKI_PRESS,
        "FC San Marcos renunció al torneo el 16 abr 2026 y la Liga de Fútbol Profesional dio por perdidos 3-0 sus partidos restantes; el 20 ago la Comisión Disciplinaria lo excluyó de la Liga 2 por dos temporadas.",
    ),
    Group(
        "1121507", "liga-3", 2026, "defensor-arguedas", WIKI_PRESS,
        "Según el club y Futbolperuano, la LINFA excluyó a Defensor José María Arguedas de la Liga 3 2026 (anunciado el 27 jun 2026) por los incidentes del 30 de mayo ante Sporting Company. Su resolución no consta en las fuentes.",
    ),
    Group(
        "1106447", "liga-3", 2026, "sporting-company", "Correo, futbolperuano.com y Wikipedia, consultado 2026-12-16",
        "La LINFA excluyó a Sporting Company (Res. 002-LINFA-CD-2026, por los incidentes del 30 de mayo; el club apeló y fue reincorporado después). Este partido ante FBC Melgar B (fecha 3) se registró 3-0 de oficio.",
    ),
    Group(
        "1106442", "liga-3", 2026, "corazon-de-leon", WIKI_PRESS,
        "Corazón de León quedó fuera de la Liga 3 2026 tras su segundo walkover (2 ago, ante Sporting Company, por falta de policías; el primero fue ante Melgar por falta de ambulancia). La resolución de la LINFA no consta en las fuentes.",
        {
            **dict.fromkeys(("w-o-corazon-de-leon-fbc-melgar-b", "w-o-fbc-melgar-b-corazon-de-leon"), CORAZON_MELGAR),
            "2026-08-02-corazon-de-leon-sporting-company": "El 2 ago 2026 el comisario y los árbitros suspendieron en Puerto Maldonado el partido ante Sporting Company por falta de policías; la tabla lo registró 0-3. Fue el segundo walkover de Corazón de León.",
        },
    ),
)

DIABLOS_MATCH = "2025-08-03-diablos-rojos-de-juliaca-fbc-melgar-b"
DIABLOS_MOTIVO = (
    "Diablos Rojos de Juliaca no se presentó ante FBC Melgar B en la última fecha (3 ago 2025). Futbolperuano lo cuenta como su tercer walkover (Wikipedia, el segundo); "
    "multa de 20 UIT y 3 años fuera de toda competición oficial."
)
BINACIONAL = (
    "La FPF excluyó a Binacional de la Liga 1 2025 el 19 ago 2025, tras revocarse la medida cautelar que lo mantenía, y anuló sus partidos del Clausura. Fecha {round}."
)
BINACIONAL_FUENTE = "La República, ESPN y Wikipedia, consultado 2026-12-16"
AYACUCHO_MATCH = "14935675"
AYACUCHO_MOTIVO = "Ayacucho 1-0 Comerciantes Unidos se suspendió en el descuento por desorden del público; el 20 nov 2025 la FPF lo adjudicó 3-0 a Comerciantes Unidos."
AYACUCHO_FUENTE = "Wikipedia (sin segunda fuente), consultado 2026-11-26"


def _urls(fuentes: str) -> tuple[list[str], list[str]]:
    """Las URL de una celda ``url (consultado AAAA-MM-DD) | url ...`` sin la parte de la consulta, y las fechas de consulta. Una URL de DeChalaca o SofaScore se deja fuera."""
    urls, dates = [], []
    for part in (piece.strip() for piece in fuentes.split(" | ") if piece.strip()):
        found = CONSULTED.search(part)
        url = CONSULTED.sub("", part).strip()
        if found:
            dates.append(found.group(1))
        if not forbidden_word(url):
            urls.append(url)
    return urls, dates


def _movements() -> pd.DataFrame:
    return pd.read_csv(SUPPORT / "movimientos_clubes.csv", encoding="utf-8-sig", dtype=str).fillna("")


def _row(liga: str, season: int, match: str, motivo: str, fuente: str, fuentes: str) -> dict[str, str]:
    urls, dates = _urls(fuentes)
    return {"liga": liga, "temporada": str(season), "partido": match, "motivo": motivo, "fuente": fuente, "url": " | ".join(urls), "consultado": max(dates) if dates else ""}


def build_rows() -> tuple[list[dict[str, str]], list[str]]:
    """Las filas del CSV y los errores de origen (un partido citado que no está, un club que no coincide)."""
    movements = _movements()
    rows: list[dict[str, str]] = []
    errors: list[str] = []
    for group in GROUPS:
        found = movements[(movements["club_id"] == group.club_id) & (movements["liga"] == group.liga) & (movements["temporada"] == str(group.season)) & (movements["partidos_afectados"] != "")]
        if len(found) != 1:
            errors.append(f"movimientos_clubes.csv: {len(found)} filas con partidos afectados para el club {group.club_id} en {group.liga} {group.season} (se esperaba 1)")
            continue
        row = found.iloc[0]
        slugs = [slug.strip() for slug in row["partidos_afectados"].split(";") if slug.strip()]
        for slug in group.individual:
            if slug not in slugs:
                errors.append(f"{group.liga} {group.season}: el partido {slug!r} del texto propio no está en partidos_afectados de movimientos_clubes.csv")
        for slug in slugs:
            rows.append(_row(group.liga, group.season, slug, group.individual.get(slug, group.default), group.fuente, row["fuentes"]))
    diablos = movements[movements["fuentes"].str.contains("diablos-rojos-sufre-dura-sancion", regex=False)]
    if len(diablos) != 1:
        errors.append("movimientos_clubes.csv: no se halló la fila de Diablos Rojos de Juliaca (liga-3 2025) para las URL del walkover del 03-08-2025")
    else:
        rows.append(_row("liga-3", 2025, DIABLOS_MATCH, DIABLOS_MOTIVO, WIKI_PRESS, diablos.iloc[0]["fuentes"]))
    binacional = movements[(movements["club_id"] == "275839") & (movements["liga"] == "liga-1") & (movements["partidos_afectados"] != "")]
    official = pd.read_csv(OFFICIAL, encoding="utf-8-sig", dtype=str).fillna("")
    if len(binacional) != 1:
        errors.append("movimientos_clubes.csv: no se halló la fila de la exclusión de Binacional (liga-1 2025)")
    else:
        for match in (slug.strip() for slug in binacional.iloc[0]["partidos_afectados"].split(";")):
            line = official[official["match_id"] == match]
            number = re.search(r"jornada (\d+)", line.iloc[0]["motivo"]) if len(line) == 1 else None
            if number is None:
                errors.append(f"resultados_oficiales.csv: el partido {match} de Binacional no trae su jornada en el motivo")
                continue
            rows.append(_row("liga-1", 2025, match, BINACIONAL.format(round=number.group(1)), BINACIONAL_FUENTE, binacional.iloc[0]["fuentes"]))
    ayacucho = official[official["match_id"] == AYACUCHO_MATCH]
    if len(ayacucho) != 1 or "comerciantes unidos" not in ayacucho.iloc[0]["motivo"].casefold():
        errors.append(f"resultados_oficiales.csv: no se halló el partido {AYACUCHO_MATCH} (Ayacucho - Comerciantes Unidos)")
    else:
        url = re.search(r"https?://\S+", ayacucho.iloc[0]["fuente"])
        day = re.search(r"\d{4}-\d{2}-\d{2}", ayacucho.iloc[0]["fuente"])
        rows.append(_row("liga-1", 2025, AYACUCHO_MATCH, AYACUCHO_MOTIVO, AYACUCHO_FUENTE, f"{url.group(0) if url else ''} (consultado {day.group(0) if day else ''})"))
    rows.sort(key=lambda r: (r["liga"], int(r["temporada"]), r["partido"]))
    return rows, errors


def verify(rows: list[dict[str, str]], competitions: Path, liga1: Path) -> list[str]:
    """Contra los releases actuales: cada partido existe y, en Liga 2 y 3, es un walkover que pierde el club del texto; en Liga 1, anulado o adjudicado."""
    errors: list[str] = []
    owner = {(g.liga, g.season, slug): g.club for g in GROUPS for slug in _slugs_of(g)}
    owner[("liga-3", 2025, DIABLOS_MATCH)] = "diablos-rojos-de-juliaca"
    matches = pd.read_parquet(competitions / "matches.parquet") if (competitions / "matches.parquet").exists() else None
    liga1_matches = pd.read_parquet(liga1 / "matches.parquet") if (liga1 / "matches.parquet").exists() else None
    for row in rows:
        liga, season, match = row["liga"], int(row["temporada"]), row["partido"]
        if liga == "liga-1":
            if liga1_matches is None:
                errors.append(f"no hay release de Liga 1 en {liga1} para comprobar {match}")
                continue
            hit = liga1_matches[liga1_matches["match_id"].astype("int64") == int(match)]
            if len(hit) != 1 or int(hit.iloc[0]["season"]) != season or str(hit.iloc[0]["status"]) not in ("annulled", "awarded"):
                errors.append(f"liga-1 {season} {match}: no es un partido anulado o adjudicado del release")
            continue
        if matches is None:
            errors.append(f"no hay release de competiciones en {competitions} para comprobar {match}")
            continue
        hit = matches[(matches["liga"] == liga) & (matches["season"].astype("int64") == season) & (matches["slug"] == match)]
        if len(hit) != 1 or not bool(hit.iloc[0]["walkover"]):
            errors.append(f"{liga} {season} {match}: no es un walkover del release")
            continue
        m = hit.iloc[0]
        loser = m["home_key"] if m["home_score"] < m["away_score"] else m["away_key"]
        if loser != owner[(liga, season, match)]:
            errors.append(f"{liga} {season} {match}: lo pierde {loser}, y el texto habla de {owner[(liga, season, match)]}")
    return errors


def _slugs_of(group: Group) -> list[str]:
    row = _movements()
    row = row[(row["club_id"] == group.club_id) & (row["liga"] == group.liga) & (row["temporada"] == str(group.season)) & (row["partidos_afectados"] != "")]
    return [slug.strip() for slug in row.iloc[0]["partidos_afectados"].split(";") if slug.strip()] if len(row) == 1 else []


def render(rows: list[dict[str, str]]) -> bytes:
    """El CSV como bytes: UTF-8 con BOM y saltos LF (el formato del índice de git), igual en cada corrida."""
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=list(COLUMNS), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return b"\xef\xbb\xbf" + buffer.getvalue().encode("utf-8")


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out", type=Path, default=SUPPORT / NOTES_FILE)
    parser.add_argument("--competitions-release", type=Path, default=COMPETITIONS_RELEASE)
    parser.add_argument("--liga1-release", type=Path, default=LIGA1_RELEASE)
    parser.add_argument("--dry-run", action="store_true", help="Valida e imprime la cobertura sin escribir.")
    parser.add_argument("--force", action="store_true", help="Pisa un CSV existente que difiere del generado (borra lo editado a mano).")
    args = parser.parse_args(argv)

    rows, errors = build_rows()
    errors += verify(rows, args.competitions_release, args.liga1_release)
    content = render(rows)
    scratch = args.out.with_suffix(".validando.tmp")
    scratch.write_bytes(content)
    try:
        _, rule_errors = load_match_notes(scratch)
    finally:
        scratch.unlink()
    errors += rule_errors
    if errors:
        print("ERRORES:")
        print("\n".join(f"  - {error}" for error in errors))
        return 1
    by = pd.DataFrame(rows).groupby(["liga", "temporada"]).size()
    print("Filas por liga y temporada:")
    for (liga, season), count in by.items():
        print(f"  {liga} {season}: {count}")
    print(f"Total: {len(rows)}; el motivo más largo mide {max(len(r['motivo']) for r in rows)} y la fuente más larga {max(len(r['fuente']) for r in rows)}")
    if args.dry_run:
        return 0
    if args.out.exists():
        if args.out.read_bytes() == content:
            print(f"sin cambios: {args.out}")
            return 0
        if not args.force:
            print(f"ERROR: {args.out} existe y difiere del generado (¿se editó a mano?). El CSV es la fuente de verdad: no se pisa sin --force.")
            return 1
    args.out.write_bytes(content)
    print(f"escrito: {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
