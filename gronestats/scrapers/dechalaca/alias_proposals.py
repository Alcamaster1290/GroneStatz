"""Propuesta de alias de jugadores a partir de `players_review.csv`: une solo lo de alta precisión y deja el resto para revisión.

El sitio escribe a un mismo jugador de varias formas (`Whilder` / `Wildher` / `Torrres`). `resolve_players` ya deja fuera de
`players_review.csv` a quienes juegan juntos un partido del mismo club (son personas distintas); aquí se decide qué parejas
de las que quedan se unen sin mirarlas una a una. Regla (ver `docs/recursos-dashboard/dechalaca-normalizacion.md`):

1. mismo club y temporada, parecido de las claves >= 0,88 (lo exige `players_review.csv`);
2. las claves difieren en UNA sola palabra y esa diferencia es una errata tipográfica: letras cambiadas de sitio, una letra
   repetida de más o de menos, una grafía fonética (`h`, `y`/`i`, `k`/`c`, `z`/`s`, `v`/`b`) o una letra interna de más o de
   menos (con un dorsal en común como apoyo: el dorsal nunca decide solo);
3. no coinciden jamás en un partido del mismo equipo, tampoco por medio de otros miembros del grupo al que se unirían.

Quedan para revisión manual: una letra sustituida por otra (`Rojas` / `Rosas`), una letra de más o de menos en un extremo
de la palabra (`Marco` / `Marcos`, `Ángel` / `Ángelo`: podrían ser dos nombres reales), varias palabras distintas y todo lo
que coincide en un partido. La lista pendiente sale ordenada por impacto (partidos de cada variante).
"""
from __future__ import annotations

import difflib
from collections import Counter, defaultdict

import pandas as pd

from .normalize import person_key

AUTO_KINDS = ("transposicion", "letra_repetida", "fonetica", "letra_interna")
_PHONETIC = (("qu", "k"), ("ph", "f"), ("ck", "k"), ("ce", "se"), ("ci", "si"), ("c", "k"), ("h", ""), ("y", "i"), ("z", "s"), ("v", "b"))
PENDING_COLUMNS = ["club", "variante_a", "variante_b", "parecido", "dorsales_a", "dorsales_b", "partidos_a", "partidos_b", "razon", "impacto"]
PROPOSAL_COLUMNS = ["club", "variante", "canonico", "evidencia"]
_KIND_TEXT = {
    "transposicion": "letras cambiadas de sitio",
    "letra_repetida": "letra repetida de más o de menos",
    "fonetica": "grafía fonética",
    "letra_interna": "una letra interna de más o de menos",
}


def _phonetic(word: str) -> str:
    for old, new in _PHONETIC:
        word = word.replace(old, new)
    out: list[str] = []
    for ch in word:
        if not out or out[-1] != ch:   # letras repetidas -> una
            out.append(ch)
    return "".join(out)


def _word_kind(x: str, y: str) -> str:
    """Tipo de errata entre dos palabras plegadas distintas."""
    if len(x) == len(y):
        diff = [i for i in range(len(x)) if x[i] != y[i]]
        if len(diff) == 2 and diff[1] == diff[0] + 1 and x[diff[0]] == y[diff[1]] and x[diff[1]] == y[diff[0]]:
            return "transposicion"
        if len(x) >= 6 and sorted(x) == sorted(y):
            return "transposicion"   # las mismas letras en otro orden (`Whilder` / `Wildher`)
        if _phonetic(x) == _phonetic(y):
            return "fonetica"
        return "sustitucion" if len(diff) == 1 else "otro"
    short, long_ = sorted((x, y), key=len)
    if len(long_) - len(short) == 1:
        for i in range(len(long_)):
            if long_[:i] + long_[i + 1:] == short:
                if (i > 0 and long_[i] == long_[i - 1]) or (i + 1 < len(long_) and long_[i] == long_[i + 1]):
                    return "letra_repetida"
                if _phonetic(x) == _phonetic(y):
                    return "fonetica"
                return "letra_interna" if 0 < i < len(long_) - 1 else "letra_extremo"
    return "fonetica" if _phonetic(x) == _phonetic(y) else "otro"


def diff_kind(key_a: str, key_b: str) -> str:
    """Tipo de diferencia entre dos claves de persona (palabras plegadas y ordenadas)."""
    ca, cb = Counter(key_a.split()), Counter(key_b.split())
    if ca == cb:
        return "igual"
    only_a, only_b = list((ca - cb).elements()), list((cb - ca).elements())
    if len(only_a) != 1 or len(only_b) != 1:
        return "varias_palabras"
    return _word_kind(only_a[0], only_b[0])


def _first(variants: object) -> str:
    return str(variants).split(" | ")[0]


def propose_aliases(review: pd.DataFrame, lineups: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(alias propuestos `club, variante, canonico, evidencia`, parejas pendientes de revisión con `razon` e `impacto`).

    `review` es `players_review.csv`; `lineups` trae `match_uid, equipo, player_key` (los de `curated`)."""
    if review.empty:
        return pd.DataFrame(columns=PROPOSAL_COLUMNS), pd.DataFrame(columns=PENDING_COLUMNS)
    matches_of: dict[tuple[str, str], set[str]] = defaultdict(set)
    for uid, club, key in zip(lineups["match_uid"], lineups["equipo"], lineups["player_key"]):
        matches_of[(club, key)].add(uid)

    edges: list[dict] = []
    pending: list[dict] = []
    for r in review.to_dict("records"):
        ka, kb = person_key(_first(r["variante_a"])), person_key(_first(r["variante_b"]))
        kind = diff_kind(ka, kb)
        shared = bool(set(str(r["dorsales_a"]).split()) & set(str(r["dorsales_b"]).split()))
        if kind in ("transposicion", "letra_repetida", "fonetica") or (kind == "letra_interna" and shared):
            edges.append({**r, "ka": ka, "kb": kb, "kind": kind})
        else:
            pending.append({**r, "razon": "letra_interna_sin_dorsal_comun" if kind == "letra_interna" else kind})

    strength = {k: i for i, k in enumerate(AUTO_KINDS)}
    edges.sort(key=lambda e: (strength[e["kind"]], -e["parecido"], -(e["partidos_a"] + e["partidos_b"])))
    parent: dict[tuple[str, str], tuple[str, str]] = {}
    members: dict[tuple[str, str], set[tuple[str, str]]] = {}
    games: dict[tuple[str, str], int] = {}
    shown: dict[tuple[str, str], str] = {}

    def find(node: tuple[str, str]) -> tuple[str, str]:
        while parent[node] != node:
            parent[node] = parent[parent[node]]
            node = parent[node]
        return node

    for e in edges:
        a, b = (e["club"], e["ka"]), (e["club"], e["kb"])
        for node, name, n in ((a, e["variante_a"], e["partidos_a"]), (b, e["variante_b"], e["partidos_b"])):
            if node not in parent:
                parent[node], members[node], games[node], shown[node] = node, {node}, int(n), _first(name)
        ra, rb = find(a), find(b)
        if ra == rb:
            continue
        if any(matches_of[x] & matches_of[y] for x in members[ra] for y in members[rb]):
            pending.append({**e, "razon": "coinciden_en_el_grupo"})
            continue
        parent[rb] = ra
        members[ra] |= members.pop(rb)

    proposals: list[dict] = []
    for _root, group in sorted(members.items()):
        if len(group) < 2:
            continue
        canon = sorted(group, key=lambda node: (-games[node], node[1]))[0]
        for node in sorted(group - {canon}):
            ratio = round(difflib.SequenceMatcher(None, node[1], canon[1]).ratio(), 2)
            kind = _KIND_TEXT.get(diff_kind(node[1], canon[1]), "errata encadenada")
            proposals.append({
                "club": node[0], "variante": shown[node], "canonico": shown[canon],
                "evidencia": f"mismo club, parecido {str(ratio).replace('.', ',')}, {kind}, nunca coinciden en un partido ({games[node]} y {games[canon]} partidos)",
            })
    out = pd.DataFrame(proposals, columns=PROPOSAL_COLUMNS)
    if not pending:
        return out, pd.DataFrame(columns=PENDING_COLUMNS)
    pend = pd.DataFrame(pending)
    pend["impacto"] = pend["partidos_a"] + pend["partidos_b"]
    return out, pend.sort_values(["impacto", "parecido"], ascending=False).reset_index(drop=True)[PENDING_COLUMNS]
