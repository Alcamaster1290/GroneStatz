"""Parejas candidatas a alias de jugador más allá de `players_review.csv`, clasificadas con evidencia local y sin adivinar.

Por qué existe: `alias_proposals.propose_aliases` solo lee `players_review.csv`, que exige un parecido de claves >= 0,88; con
los alias ya aplicados esa lista queda casi vacía (10 parejas en las 16 temporadas) y no ve las parejas con nombres de pila
distintos (`Gianfranco` / `Gianmarco Gambetta`) que la revisión por pares de la ronda 4 dejó en duda. Este módulo regenera
esa lista desde las alineaciones curadas y la clasifica.

Candidata (regla de la ronda 4): dos claves de persona distintas (ya con los alias aplicados) del mismo club y liga que
1. comparten al menos una palabra de la clave, o tienen un parecido >= 0,88;
2. llevan el mismo dorsal en alguna temporada en la que aparecen las dos, o tienen un parecido >= 0,88;
3. nunca figuran en un mismo partido de ese club (en ninguna liga ni temporada: el alias vale para todo el club).
Las que sí coinciden en un partido no son candidatas: son dos personas (grupo B por construcción) y solo se cuentan.

Clasificación (criterio exacto):
- **A, mismo jugador con evidencia fuerte**, si se cumplen todas:
  1. dorsal: en cada temporada en la que aparecen las dos variantes, todos los dorsales (no vacíos) de la variante con menos
     partidos están entre los dorsales de la otra en esa temporada, y hay al menos una temporada común con dorsal;
  2. nombre, UNA de estas dos (nunca las dos a la vez):
     a. variante ortográfica: cada palabra distinta se empareja con otra por una errata de `alias_proposals.diff_kind`
        (dos letras contiguas cambiadas de sitio, letra repetida, grafía fonética `h`, `y`/`i`, `k`/`c`, `z`/`s`, `v`/`b`,
        o una letra interna de más o de menos) o por un hipocorístico de la tabla `_DIMINUTIVOS` (`Jhon`/`John`,
        `Jeferson`/`Jefferson`), o dos palabras escritas juntas (`Gian Carlo` / `Giancarlo`); `Rolando`/`Ronaldo`
        (mismas letras, no contiguas) no vale;
     b. subconjunto exacto: la clave corta son palabras de la larga, que trae nombres de más (`Miguel` / `Miguel Ángel`);
        la corta tiene al menos dos palabras y no cabe en ninguna otra clave del club (si cabe en dos, es ambigua);
  3. veto de SofaScore (solo Liga 1, con los `players.parquet` locales 2020-2026; un nombre casa con un id si su clave
     es la del id o está contenida en ella): no es A si las dos claves casan solo con ids distintos, o si en un subconjunto
     la clave corta casa con dos o más ids (homónimos);
  4. posición y minutos: no se usan. La columna `posicion` está vacía en todas las alineaciones de DeChalaca, y el patrón
     de minutos no basta solo: un nombre de pila realmente distinto queda en C aunque juegue igual.
- **B, distinto jugador con evidencia fuerte**: coinciden en un partido (se excluyen al generar y solo se cuentan) o tienen
  dorsales incompatibles de forma estable: en una temporada común las dos tienen >= 3 partidos, cada una con un dorsal
  único en todos ellos, y esos dorsales son distintos.
- **C, duda**: todo lo demás (una letra sustituida, una letra de más en un extremo `Marco`/`Marcos`, nombres de pila
  distintos, apellidos distintos, dorsal no compartido en todas las temporadas, subconjunto ambiguo o de una sola palabra).

Uso: `py -3.11 -m gronestats.scrapers.dechalaca.alias_candidates --out <csv>` escribe todas las candidatas con su grupo.
"""
from __future__ import annotations

import argparse
import csv
import difflib
from collections import Counter, defaultdict
from pathlib import Path

import pandas as pd

from .alias_proposals import AUTO_KINDS, _word_kind
from .normalize import FUZZY_MIN_RATIO, fold, load_club_aliases, load_player_aliases, person_key

REPO = Path(__file__).resolve().parents[3]
DATA = REPO / "gronestats" / "data"
SUPPORT = REPO / "docs" / "recursos-dashboard" / "datos-de-apoyo"
LEAGUES = ("Liga 1 Peru", "Liga 2 Peru", "Liga 3 Peru")

# hipocorísticos y formas cortas establecidas (sin tildes, en minúscula, como en la clave)
_DIMINUTIVOS = {
    frozenset(p) for p in (
        ("alex", "alejandro"), ("alex", "alexander"), ("alex", "alexis"), ("manu", "manuel"), ("fran", "francisco"),
        ("pancho", "francisco"), ("nacho", "ignacio"), ("pepe", "jose"), ("beto", "alberto"), ("tono", "antonio"),
        ("lucho", "luis"), ("kike", "enrique"), ("cris", "cristian"), ("chris", "christian"), ("santi", "santiago"),
        ("seba", "sebastian"), ("rafa", "rafael"), ("memo", "guillermo"), ("toto", "ernesto"),
    )
}


def _adjacent_swap(x: str, y: str) -> bool:
    diff = [i for i in range(len(x)) if x[i] != y[i]] if len(x) == len(y) else []
    return len(diff) == 2 and diff[1] == diff[0] + 1 and x[diff[0]] == y[diff[1]] and x[diff[1]] == y[diff[0]]


def word_variant(x: str, y: str) -> str | None:
    """Tipo de variante entre dos palabras plegadas, o None si son palabras distintas.

    Más estricto que `alias_proposals`: «las mismas letras en otro orden» solo vale si son dos letras contiguas, porque
    `Rolando` / `Ronaldo` son dos nombres reales."""
    if x == y:
        return "igual"
    if frozenset((x, y)) in _DIMINUTIVOS:
        return "hipocoristico"
    kind = _word_kind(x, y)
    if kind == "transposicion" and not _adjacent_swap(x, y):
        return None
    return kind if kind in AUTO_KINDS else None


def name_relation(key_a: str, key_b: str) -> tuple[bool, str]:
    """(son variantes del mismo nombre, descripción). Ver el punto 2 del grupo A."""
    short, long_ = sorted((key_a.split(), key_b.split()), key=lambda w: (len(w), w))
    only_s, only_l = sorted((Counter(short) - Counter(long_)).elements()), sorted((Counter(long_) - Counter(short)).elements())
    if len(only_s) == 1 and len(only_l) == 2 and only_s[0] in (only_l[0] + only_l[1], only_l[1] + only_l[0]):
        return True, "palabras unidas"   # `Gian Carlo` / `Giancarlo`
    rest = list(long_)
    kinds: list[str] = []
    for word in short:
        if word in rest:
            rest.remove(word)
            continue
        hit = next(((w, k) for w in rest if (k := word_variant(word, w))), None)
        if hit is None:
            return False, "palabra sin variante: " + word
        rest.remove(hit[0])
        kinds.append(hit[1])
    if rest and len(short) < 2:
        return False, "subconjunto de una sola palabra"
    if rest and kinds:
        return False, "errata y nombre de más a la vez"
    parts = sorted(set(kinds)) + (["nombre de más"] if rest else [])
    return True, ", ".join(parts) if parts else "igual"


def load_lineups(leagues: tuple[str, ...] = LEAGUES, data: Path = DATA, aliases_path: Path = SUPPORT / "dechalaca_alias_jugadores.csv",
                 clubs_path: Path = SUPPORT / "dechalaca_alias_clubes.csv") -> pd.DataFrame:
    """Alineaciones curadas de las ligas con `liga, temporada` y la clave recalculada con los alias vigentes del CSV."""
    frames = []
    for league in leagues:
        aliases = load_player_aliases(aliases_path, load_club_aliases(clubs_path, league))
        for path in sorted((data / league).glob("*/dechalaca/curated/lineups.parquet")):
            df = pd.read_parquet(path, columns=["match_uid", "equipo", "jugador", "dorsal", "es_titular", "min_entra", "min_sale"])
            df["liga"], df["temporada"] = league, int(path.parts[-4])
            df["player_key"] = [aliases.get((fold(c), person_key(n)), person_key(n)) for c, n in zip(df["equipo"], df["jugador"])]
            frames.append(df)
    return pd.concat(frames, ignore_index=True)


def load_sofascore_ids(data: Path = DATA) -> dict[str, set[int]]:
    """{clave de persona: ids de SofaScore} con los jugadores de Liga 1 que el proyecto ya tiene en local (2020-2026)."""
    out: dict[str, set[int]] = defaultdict(set)
    for path in sorted((data / "Liga 1 Peru").glob("*/curated/players.parquet")):
        df = pd.read_parquet(path, columns=["player_id", "name"])
        for pid, name in zip(df["player_id"], df["name"]):
            out[person_key(name)].add(int(pid))
    return dict(out)


def _sofascore_ids(key: str, sofascore: dict[str, set[int]]) -> set[int]:
    """Ids de SofaScore cuyo nombre es la clave o la contiene entera (`Carlos Daniel Gómez Cassani` contiene `Carlos Daniel Gómez`)."""
    words = Counter(key.split())
    return set().union(*(ids for name, ids in sofascore.items() if words <= Counter(name.split())), set())


def sofascore_veto(key_a: str, key_b: str, sofascore: dict[str, set[int]]) -> str | None:
    """Razón para no unir según SofaScore, o None: las dos claves solo casan con ids distintos, o la clave corta de un
    subconjunto (nombre de más) casa con dos o más ids (homónimos: no se sabe a cuál de ellos corresponde)."""
    ids_a, ids_b = _sofascore_ids(key_a, sofascore), _sofascore_ids(key_b, sofascore)
    if ids_a and ids_b and not ids_a & ids_b:
        return f"SofaScore tiene ids distintos ({min(ids_a)} y {min(ids_b)})"
    short = min((key_a, key_b), key=lambda k: len(k.split()))
    if len(key_a.split()) != len(key_b.split()) and len(_sofascore_ids(short, sofascore)) >= 2:
        return f"homónimos en SofaScore para «{short}» ({len(_sofascore_ids(short, sofascore))} ids)"
    return None


def _stable_dorsal(dorsals: list[float]) -> int | None:
    vals = [int(d) for d in dorsals if pd.notna(d)]
    return vals[0] if len(vals) >= 3 and len(vals) == len(dorsals) and len(set(vals)) == 1 else None


def classify(a: dict, b: dict) -> tuple[str, str]:
    """(grupo A/B/C, razón). `a` y `b` traen `key`, `partidos` y `por_temporada` {temporada: [dorsales por partido]}."""
    minor, major = sorted((a, b), key=lambda p: (p["partidos"], p["key"]))
    common = sorted(set(a["por_temporada"]) & set(b["por_temporada"]))
    for season in common:
        sa, sb = _stable_dorsal(a["por_temporada"][season]), _stable_dorsal(b["por_temporada"][season])
        if sa is not None and sb is not None and sa != sb:
            return "B", f"dorsales estables distintos en {season} ({sa} y {sb})"
    dorsal_ok, with_dorsal = True, False
    for season in common:
        mine = {int(d) for d in minor["por_temporada"][season] if pd.notna(d)}
        theirs = {int(d) for d in major["por_temporada"][season] if pd.notna(d)}
        if mine and theirs:
            with_dorsal = True
            if not mine <= theirs:
                dorsal_ok = False
    if not common:
        return "C", "no coinciden en ninguna temporada"
    if not (dorsal_ok and with_dorsal):
        return "C", "dorsal no compartido en todas las temporadas comunes"
    ok, how = name_relation(a["key"], b["key"])
    if not ok:
        return "C", "nombre distinto (" + how + ")"
    return "A", how


def candidates(lineups: pd.DataFrame, sofascore: dict[str, set[int]] | None = None) -> tuple[pd.DataFrame, int]:
    """(candidatas clasificadas, nº de parejas parecidas descartadas por coincidir en un partido).

    `sofascore` ({clave: ids}, solo Liga 1) es un veto: si las dos claves existen en SofaScore con ids distintos, la pareja
    no puede ser A (puede ser un perfil duplicado o dos personas) y queda en C."""
    sofascore = sofascore or {}
    lineups = lineups.assign(club_key=lineups["equipo"].map(fold), uid=lineups["temporada"].astype(str) + "/" + lineups["match_uid"])
    matches_of: dict[tuple[str, str], set[str]] = defaultdict(set)
    for club, key, uid in zip(lineups["club_key"], lineups["player_key"], lineups["liga"] + "/" + lineups["uid"]):
        matches_of[(club, key)].add(uid)
    keys_of_club: dict[str, set[str]] = defaultdict(set)
    for club, key in zip(lineups["club_key"], lineups["player_key"]):
        keys_of_club[club].add(key)

    rows, together = [], 0
    for (league, club), group in lineups.groupby(["liga", "equipo"]):
        info: dict[str, dict] = {}
        for key, g in group.groupby("player_key"):
            per_season: dict[int, list[float]] = defaultdict(list)
            for season, uid, dorsal in g.drop_duplicates("uid")[["temporada", "uid", "dorsal"]].itertuples(index=False):
                per_season[season].append(dorsal)
            info[key] = {"key": key, "partidos": g["uid"].nunique(), "por_temporada": dict(per_season),
                         "grafias": Counter(g["jugador"]), "titular": float(g["es_titular"].mean())}
        keys = sorted(info)
        for i, ka in enumerate(keys):
            wa = set(ka.split())
            for kb in keys[i + 1:]:
                ratio = difflib.SequenceMatcher(None, ka, kb).ratio()
                if not (wa & set(kb.split())) and ratio < FUZZY_MIN_RATIO:
                    continue
                a, b = info[ka], info[kb]
                same_dorsal = any({int(x) for x in a["por_temporada"][s] if pd.notna(x)} & {int(x) for x in b["por_temporada"].get(s, []) if pd.notna(x)}
                                  for s in a["por_temporada"])
                if not same_dorsal and ratio < FUZZY_MIN_RATIO:
                    continue
                if matches_of[(fold(club), ka)] & matches_of[(fold(club), kb)]:
                    together += 1
                    continue
                grupo, razon = classify(a, b)
                if grupo == "A" and "nombre de más" in razon:
                    short = min((ka, kb), key=lambda k: len(k.split()))
                    rivals = [k for k in keys_of_club[fold(club)] if k not in (ka, kb) and Counter(short.split()) <= Counter(k.split())]
                    if rivals:
                        grupo, razon = "C", "subconjunto ambiguo (también cabe en " + " / ".join(sorted(rivals)) + ")"
                if grupo == "A" and league == "Liga 1 Peru" and sofascore:
                    veto = sofascore_veto(ka, kb, sofascore)
                    if veto:
                        grupo, razon = "C", veto
                rows.append({
                    "liga": league, "club": club,
                    "temporadas": " ".join(str(s) for s in sorted(set(a["por_temporada"]) | set(b["por_temporada"]))),
                    "key_a": ka, "key_b": kb,
                    "variante_a": a["grafias"].most_common(1)[0][0], "variante_b": b["grafias"].most_common(1)[0][0],
                    "parecido": round(ratio, 2),
                    "dorsales_a": " ".join(str(d) for d in sorted({int(x) for v in a["por_temporada"].values() for x in v if pd.notna(x)})),
                    "dorsales_b": " ".join(str(d) for d in sorted({int(x) for v in b["por_temporada"].values() for x in v if pd.notna(x)})),
                    "partidos_a": a["partidos"], "partidos_b": b["partidos"],
                    "titular_a": round(a["titular"], 2), "titular_b": round(b["titular"], 2),
                    "grupo": grupo, "razon": razon,
                })
    out = pd.DataFrame(rows)
    if not out.empty:
        out["impacto"] = out["partidos_a"] + out["partidos_b"]
        out = out.sort_values(["grupo", "impacto", "parecido"], ascending=[True, False, False]).reset_index(drop=True)
    return out, together


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    out, together = candidates(load_lineups(), load_sofascore_ids())
    out.to_csv(args.out, index=False, encoding="utf-8-sig", quoting=csv.QUOTE_MINIMAL)
    print(f"{len(out)} candidatas; {together} parejas parecidas descartadas por coincidir en un partido (B por construcción)")
    print(out.groupby(["liga", "grupo"]).size().unstack(fill_value=0).to_string())


if __name__ == "__main__":
    main()
