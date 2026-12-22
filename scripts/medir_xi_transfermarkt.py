"""T5: mide el XI estimado de Liga 2/3 (`gronestats/analysis/xi_estimate.py`) contra la posición fina por titular de la muestra privada. Solo lee archivos locales; sin red.

Uso privado (plan `docs/superpowers/plans/2026-12-21-transfermarkt-referencia-privada.md`, Fase 2). Este archivo no lleva ningún dato de la muestra: lee las fichas guardadas en
`gronestats/data/transfermarkt/muestra/` (ignorada por git) y escribe sus resultados en `gronestats/data/transfermarkt/informe/xi_t5_resultados.json` (también ignorada).

    py -3.11 scripts/medir_xi_transfermarkt.py

Qué hace:
1. Lee cada ficha con `tm_lector_partidos.leer_ficha` y la cruza con su partido del paquete de competiciones (misma liga, fecha a ±1 día, mismo marcador y los dos clubes con todas sus
   palabras significativas contenidas en la clave del club). Solo se acepta un candidato único; si no, la ficha se descarta y se dice por qué.
2. Cruza a cada titular con su fila de `lineups` (mismo club, mismo dorsal, dorsal único en ambos lados y al menos una palabra de 3+ letras del nombre en común). Una alineación entra
   solo si el paquete trae 11 titulares con `seq` distintos (la regla con la que `estimate_positions` decide si dibuja).
3. Línea real: la posición fina pasada a G/D/M/F (`LINEA`; los extremos van a delantera según el agrupamiento de la propia fuente, y se repite todo con los extremos en el medio).
4. Línea del modelo: `estimate_positions` da un par (x, y) por lugar. Se convierte a línea con un discriminante cuadrático sobre (x, |y - 50|) ajustado con las posiciones medias
   reales de Liga 1 y su posición de SofaScore (G/D/M/F); se informa su acierto en Liga 1 para justificarlo.
5. Candidatos (todos asignan una línea fija por lugar de la lista, porque Liga 2/3 no trae nada más por partido): C0 el modelo actual; C1 la formación más frecuente de Liga 1
   (d-m-f con m = 10 - d - f) cortando la lista por conteos; C2 la formación más frecuente de Liga 2/3 dejando fuera el partido; C3 la línea más frecuente por lugar en Liga 2/3 dejando
   fuera el partido; y ORACULO (cortar con el conteo real de cada alineación: el techo de cualquier método que solo elija la formación).
6. Umbral fijado ANTES de mirar los resultados (ver `UMBRAL_PP`): un candidato gana solo si, en acierto de línea de los jugadores de campo emparejados, supera a C0 por 5 puntos o más con el
   intervalo bootstrap al 95 % (remuestreando partidos) por encima de 0, con LAS DOS convenciones de extremos, y no empeora a C0 más de 1 punto en el control de Liga 1.
"""

from __future__ import annotations

import json
import sys
import unicodedata
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
for path in (ROOT, ROOT / "scripts"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from gronestats.analysis.xi_estimate import XI_TABLE, estimate_positions  # noqa: E402
import fit_xi_estimate  # noqa: E402
from tm_lector_partidos import leer_ficha  # noqa: E402

MUESTRA = ROOT / "gronestats" / "data" / "transfermarkt" / "muestra"
INFORME = ROOT / "gronestats" / "data" / "transfermarkt" / "informe"
COMPETICIONES = ROOT / "gronestats" / "data" / "competiciones" / "web" / "current"
LIGA1 = ROOT / "gronestats" / "data" / "Liga 1 Peru" / "web" / "current"

UMBRAL_PP = 5.0          # mejora mínima en puntos porcentuales sobre C0 (fijada antes de medir)
TOLERANCIA_LIGA1_PP = 1.0
BOOTSTRAP = 4000
SEMILLA = 20261222

# Posición fina → línea. Vocabulario genérico de posiciones (no datos de la muestra). Una posición desconocida falla.
_BASE = {
    "portero": "G",
    "libero": "D", "defensa central": "D", "lateral izquierdo": "D", "lateral derecho": "D", "carrilero izquierdo": "D", "carrilero derecho": "D",
    "pivote": "M", "mediocentro": "M", "interior izquierdo": "M", "interior derecho": "M", "mediocentro ofensivo": "M", "mediapunta": "M",
    "interior": "M", "volante": "M",
    "extremo izquierdo": "F", "extremo derecho": "F", "delantero centro": "F", "segundo delantero": "F", "delantero": "F",
}
EXTREMOS = ("extremo izquierdo", "extremo derecho")
CONVENCIONES = {"extremos_delantera": _BASE, "extremos_medio": {**_BASE, **{e: "M" for e in EXTREMOS}}}
LINEAS = "GDMF"
PARADAS = {"club", "cd", "fc", "fbc", "sc", "ad", "ac", "de", "la", "el", "del", "cf", "ca", "sd", "cs"}


def plano(texto: str) -> str:
    sin_tildes = unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode()
    return "".join(c if c.isalnum() else " " for c in sin_tildes.lower())


def palabras_club(nombre: str) -> set[str]:
    return {"b" if t == "ii" else t for t in plano(nombre).split() if t not in PARADAS}


def palabras_nombre(nombre: str) -> set[str]:
    return {t for t in plano(nombre).split() if len(t) >= 3}


def linea_fina(posicion: str | None, mapa: dict[str, str]) -> str:
    clave = plano(posicion or "").strip()
    clave = " ".join(clave.split())
    if clave not in mapa:
        raise ValueError(f"posición fina desconocida: {posicion!r}")
    return mapa[clave]


def liga_de(competicion: str | None) -> str | None:
    texto = plano(competicion or "")
    for numero in ("1", "2", "3"):
        if texto.split()[:2] == ["liga", numero]:
            return f"liga-{numero}"
    return None


# ---------- cruce con el paquete de competiciones ----------

def cruzar_partido(ficha: dict, matches: pd.DataFrame) -> tuple[pd.Series | None, str]:
    liga = liga_de(ficha["competicion"])
    if liga not in ("liga-2", "liga-3"):
        return None, f"liga {ficha['competicion']!r} fuera de Liga 2/3"
    fecha = pd.Timestamp(ficha["fecha"])
    cerca = matches[(matches["liga"] == liga) & ((pd.to_datetime(matches["date"]) - fecha).abs() <= pd.Timedelta(days=1))]
    local, visita = palabras_club(ficha["local"]), palabras_club(ficha["visitante"])
    ok = cerca[cerca.apply(lambda r: local <= set(str(r["home_key"]).split("-")) and visita <= set(str(r["away_key"]).split("-")), axis=1)] if len(cerca) else cerca
    if ficha["goles_local"] is not None:
        ok = ok[(ok["home_score"] == ficha["goles_local"]) & (ok["away_score"] == ficha["goles_visitante"])]
    if len(ok) != 1:
        return None, f"{len(ok)} candidatos"
    return ok.iloc[0], "ok"


def cruzar_titulares(tm: list[dict], paquete: pd.DataFrame) -> tuple[list[tuple[dict, int]], dict[str, int]]:
    """Pares (titular de la ficha, lugar 0-10 en la lista del paquete) y los motivos de descarte."""
    motivos: Counter = Counter()
    titulares = paquete[paquete["starter"].fillna(False).astype(bool)].sort_values("seq")
    if len(titulares) != 11 or titulares["seq"].isna().any() or titulares["seq"].nunique() != 11 or estimate_positions(titulares["seq"].tolist()) is None:
        motivos["alineacion_sin_11_seq"] += len(tm)
        return [], dict(motivos)
    titulares = titulares.assign(lugar=range(11))
    dorsales_tm = Counter(j["dorsal"] for j in tm)
    dorsales_pq = Counter(titulares["shirt"].dropna().astype(int))
    pares = []
    for jugador in tm:
        d = jugador["dorsal"]
        if d is None or dorsales_tm[d] != 1 or dorsales_pq.get(d, 0) != 1:
            motivos["dorsal_ausente_o_repetido"] += 1
            continue
        fila = titulares[titulares["shirt"] == d].iloc[0]
        if not (palabras_nombre(jugador["nombre"]) & palabras_nombre(str(fila["player"]))):
            motivos["nombre_no_coincide"] += 1
            continue
        pares.append((jugador, int(fila["lugar"])))
    return pares, dict(motivos)


def cargar_muestra() -> tuple[list[dict], list[dict], list[dict]]:
    """(alineaciones de Liga 2/3 cruzadas, descartes, fichas de Liga 1 sin cruzar)."""
    matches = pd.read_parquet(COMPETICIONES / "matches.parquet")
    lineups = pd.read_parquet(COMPETICIONES / "lineups.parquet")
    alineaciones, descartes, liga1 = [], [], []
    for archivo in sorted(MUESTRA.glob("*.html")):
        html = archivo.read_bytes().decode("utf-8")
        try:
            ficha = leer_ficha(html)
        except ValueError:
            continue   # no es una ficha de partido (plantillas, perfiles, inicio de liga)
        if liga_de(ficha["competicion"]) == "liga-1":
            liga1.append(ficha)
            continue
        partido, motivo = cruzar_partido(ficha, matches)
        if partido is None:
            descartes.append({"archivo": archivo.name, "motivo": motivo})
            continue
        for equipo, clave in zip(ficha["equipos"], (partido["home_key"], partido["away_key"])):
            propia = lineups[(lineups["match_id"] == partido["match_id"]) & (lineups["club_key"] == clave)]
            pares, motivos = cruzar_titulares(equipo["titulares"], propia)
            alineaciones.append({
                "partido": int(partido["match_id"]), "liga": partido["liga"], "archivo": archivo.name,
                "posiciones": [j["posicion"] for j in equipo["titulares"]],
                "pares": [(j["posicion"], lugar) for j, lugar in pares], "descartes": motivos,
            })
    return alineaciones, descartes, liga1


# ---------- convertir (x, y) a línea ----------

class Discriminante:
    """Discriminante cuadrático gaussiano sobre (x, |y - 50|) con las proporciones de cada línea como previa."""

    def __init__(self, x: np.ndarray, etiquetas: np.ndarray):
        self.clases = [c for c in LINEAS if (etiquetas == c).any()]
        self.params = []
        for c in self.clases:
            parte = x[etiquetas == c]
            cov = np.cov(parte.T) + np.eye(2) * 1e-6
            self.params.append((parte.mean(axis=0), np.linalg.inv(cov), np.log(np.linalg.det(cov)), np.log(len(parte) / len(x))))

    def predecir(self, x: np.ndarray) -> np.ndarray:
        puntajes = []
        for media, inv, logdet, previa in self.params:
            d = x - media
            puntajes.append(-0.5 * np.einsum("ij,jk,ik->i", d, inv, d) - 0.5 * logdet + previa)
        return np.array(self.clases)[np.argmax(np.array(puntajes), axis=0)]


def rasgos(xy: np.ndarray) -> np.ndarray:
    return np.column_stack([xy[:, 0], np.abs(xy[:, 1] - 50.0)])


# ---------- candidatos ----------

def corte(d: int, m: int, f: int) -> list[str]:
    return ["G"] + ["D"] * d + ["M"] * m + ["F"] * f


def formacion(lineas: list[str]) -> tuple[int, int, int]:
    c = Counter(lineas)
    return c["D"], c["M"], c["F"]


def acierto(alineaciones: list[dict], mapas: list[list[str]], mapa_conv: dict[str, str]) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Por jugador de campo emparejado: (acierto 0/1, lugar, índice de partido)."""
    hits, lugares, grupos = [], [], []
    partidos = sorted({a["partido"] for a in alineaciones})
    for a, mapa in zip(alineaciones, mapas):
        for posicion, lugar in a["pares"]:
            if lugar == 0:
                continue
            hits.append(linea_fina(posicion, mapa_conv) == mapa[lugar])
            lugares.append(lugar)
            grupos.append(partidos.index(a["partido"]))
    return np.array(hits, float), np.array(lugares), np.array(grupos)


def bootstrap_diferencia(h_a: np.ndarray, h_b: np.ndarray, grupos: np.ndarray, rng: np.random.Generator) -> tuple[float, float]:
    ids = np.unique(grupos)
    por = [(h_a[grupos == g].sum(), h_b[grupos == g].sum(), (grupos == g).sum()) for g in ids]
    por = np.array(por, float)
    difs = []
    for _ in range(BOOTSTRAP):
        s = por[rng.integers(0, len(ids), len(ids))]
        difs.append((s[:, 0].sum() - s[:, 1].sum()) / s[:, 2].sum())
    return float(np.percentile(difs, 2.5) * 100), float(np.percentile(difs, 97.5) * 100)


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return float("nan"), float("nan")
    p = k / n
    centro = (p + z * z / (2 * n)) / (1 + z * z / n)
    margen = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return centro - margen, centro + margen


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")   # type: ignore[attr-defined]
    rng = np.random.default_rng(SEMILLA)
    resultados: dict = {"umbral_pp": UMBRAL_PP, "tolerancia_liga1_pp": TOLERANCIA_LIGA1_PP}

    alineaciones, descartes, fichas_liga1 = cargar_muestra()
    total_desc = Counter()
    for a in alineaciones:
        total_desc.update(a["descartes"])
    resultados["cruce"] = {
        "fichas_descartadas": descartes, "alineaciones": len(alineaciones), "partidos": len({a["partido"] for a in alineaciones}),
        "titulares_emparejados": sum(len(a["pares"]) for a in alineaciones), "titulares_descartados": dict(total_desc),
        "por_liga": dict(Counter(a["liga"] for a in alineaciones)),
    }
    print("cruce:", resultados["cruce"])

    # Control de Liga 1: titulares con posición media real y posición de SofaScore
    l1 = fit_xi_estimate.load_starters()
    disc = Discriminante(rasgos(l1[["average_x", "average_y"]].to_numpy()), l1["position"].to_numpy())
    pred_real = disc.predecir(rasgos(l1[["average_x", "average_y"]].to_numpy()))
    campo = (l1["rank"] > 0).to_numpy()
    resultados["conversor"] = {
        "acierto_liga1_todos": float((pred_real == l1["position"].to_numpy()).mean()),
        "acierto_liga1_campo": float((pred_real[campo] == l1["position"].to_numpy()[campo]).mean()),
        "n": int(len(l1)),
    }
    mapa_c0 = list(disc.predecir(rasgos(np.array(XI_TABLE))))
    resultados["mapa_c0"] = "".join(mapa_c0)
    print("conversor (x,|y-50|) → línea, acierto en Liga 1 con la posición media REAL:", resultados["conversor"], "· XI_TABLE →", "".join(mapa_c0))

    formaciones_l1 = pd.read_parquet(LIGA1 / "lineups.parquet")["formation"].dropna()
    def colapsar(texto: str) -> tuple[int, int, int] | None:
        partes = [int(p) for p in str(texto).split("-") if p.isdigit()]
        if len(partes) < 2 or sum(partes) != 10:
            return None
        return partes[0], 10 - partes[0] - partes[-1], partes[-1]
    l1_dmf = Counter(c for c in (colapsar(t) for t in formaciones_l1) if c)
    moda_l1 = l1_dmf.most_common(1)[0][0]
    mapa_c1 = corte(*moda_l1)
    resultados["moda_liga1"] = "-".join(map(str, moda_l1))

    # Control de Liga 1 de un mapa fijo: su línea por lugar frente a la posición de SofaScore
    def control_l1(mapa: list[str]) -> float:
        pred = np.array(mapa)[l1["rank"].to_numpy()]
        return float((pred[campo] == l1["position"].to_numpy()[campo]).mean())

    resultados["convenciones"] = {}
    for nombre_conv, mapa_conv in CONVENCIONES.items():
        reales = [[linea_fina(p, mapa_conv) for p in a["posiciones"]] for a in alineaciones]
        dmf = [formacion(r) for r in reales]
        res: dict = {"formaciones_reales": {"-".join(map(str, k)): v for k, v in Counter(dmf).most_common()}}
        # orden: ¿la lista del paquete respeta las líneas (G ≤ D ≤ M ≤ F)?
        monotonas = 0
        for a in alineaciones:
            if len(a["pares"]) == 11:
                lin = [LINEAS.index(linea_fina(p, mapa_conv)) for p, _ in sorted(a["pares"], key=lambda t: t[1])]
                monotonas += lin == sorted(lin)
        res["listas_completas_monotonas"] = [monotonas, sum(len(a["pares"]) == 11 for a in alineaciones)]

        mapas: dict[str, list[list[str]]] = {"C0": [mapa_c0] * len(alineaciones), "C1": [mapa_c1] * len(alineaciones), "C2": [], "C3": [], "ORACULO": [corte(*d) for d in dmf]}
        for i, a in enumerate(alineaciones):
            otras = [j for j, b in enumerate(alineaciones) if b["partido"] != a["partido"]]
            moda = Counter(dmf[j] for j in otras).most_common(1)[0][0]
            mapas["C2"].append(corte(*moda))
            por_lugar = {k: Counter() for k in range(11)}
            for j in otras:
                for p, lugar in alineaciones[j]["pares"]:
                    por_lugar[lugar][linea_fina(p, mapa_conv)] += 1
            mapas["C3"].append([por_lugar[k].most_common(1)[0][0] if por_lugar[k] else mapa_c0[k] for k in range(11)])

        base, lugares, grupos = acierto(alineaciones, mapas["C0"], mapa_conv)
        res["n_campo"] = int(len(base))
        res["candidatos"] = {}
        for clave, lista in mapas.items():
            h, _, _ = acierto(alineaciones, lista, mapa_conv)
            formacion_ok = float(np.mean([formacion(lista[i][1:]) == dmf[i] for i in range(len(alineaciones))]))
            entrada = {
                "acierto_campo": float(h.mean()), "acierto_formacion": formacion_ok,
                "por_lugar": {int(k): round(float(h[lugares == k].mean()), 3) for k in range(1, 11) if (lugares == k).any()},
            }
            if clave != "C0":
                lo, hi = bootstrap_diferencia(h, base, grupos, rng)
                entrada["dif_pp"] = float((h.mean() - base.mean()) * 100)
                entrada["ic95_pp"] = [lo, hi]
            res["candidatos"][clave] = entrada
        # mapas finales (con toda la muestra) para el control de Liga 1
        moda_todo = Counter(dmf).most_common(1)[0][0]
        por_lugar_todo = {k: Counter() for k in range(11)}
        for a in alineaciones:
            for p, lugar in a["pares"]:
                por_lugar_todo[lugar][linea_fina(p, mapa_conv)] += 1
        mapa_c3_todo = [por_lugar_todo[k].most_common(1)[0][0] for k in range(11)]
        res["mapas"] = {"C0": "".join(mapa_c0), "C1": "".join(mapa_c1), "C2_todo": "".join(corte(*moda_todo)), "C3_todo": "".join(mapa_c3_todo)}
        res["control_liga1"] = {"C0": control_l1(mapa_c0), "C1": control_l1(mapa_c1), "C2_todo": control_l1(corte(*moda_todo)), "C3_todo": control_l1(mapa_c3_todo)}
        res["moda_liga23"] = "-".join(map(str, moda_todo))
        resultados["convenciones"][nombre_conv] = res
        print(f"\n[{nombre_conv}] n={res['n_campo']} · listas monótonas {res['listas_completas_monotonas']} · moda L2/3 {res['moda_liga23']}")
        for clave, e in res["candidatos"].items():
            extra = f" · dif {e['dif_pp']:+.1f} pp IC95 [{e['ic95_pp'][0]:+.1f}, {e['ic95_pp'][1]:+.1f}]" if "dif_pp" in e else ""
            print(f"  {clave}: línea {e['acierto_campo']:.1%} · formación {e['acierto_formacion']:.0%}{extra}")
        print("  control Liga 1:", {k: f"{v:.1%}" for k, v in res["control_liga1"].items()})

    # ¿Distribución de defensas compatible con Liga 1? (la única parte de d-m-f que no depende de cómo cada fuente cuenta a los extremos)
    reales = [[linea_fina(p, _BASE) for p in a["posiciones"]] for a in alineaciones]
    defensas = Counter(formacion(r)[0] for r in reales)
    l1_def = Counter(c[0] for c in (colapsar(t) for t in formaciones_l1) if c)
    n23, n1 = sum(defensas.values()), sum(l1_def.values())
    k4 = defensas.get(4, 0)
    resultados["defensas"] = {
        "liga23": dict(defensas), "liga1": dict(l1_def),
        "linea_de_4_liga23": [k4, n23, *wilson(k4, n23)], "linea_de_4_liga1": l1_def.get(4, 0) / n1,
    }
    print("\ndefensas por alineación: L2/3", dict(defensas), f"· línea de 4: {k4}/{n23} IC95 {wilson(k4, n23)[0]:.0%}-{wilson(k4, n23)[1]:.0%} · Liga 1 {l1_def.get(4, 0) / n1:.0%} (n={n1})")

    # Diagnóstico con las fichas de Liga 1 de la muestra: posición fina frente a la posición de SofaScore y su x media real
    resultados["liga1_muestra"] = diagnostico_liga1(fichas_liga1)
    print("Liga 1 de la muestra (posición fina → posición SofaScore):", resultados["liga1_muestra"].get("cruce"))

    INFORME.mkdir(parents=True, exist_ok=True)
    (INFORME / "xi_t5_resultados.json").write_text(json.dumps(resultados, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    print("\nescrito:", INFORME / "xi_t5_resultados.json")
    return 0


def diagnostico_liga1(fichas: list[dict]) -> dict:
    if not fichas:
        return {}
    matches, teams = pd.read_parquet(LIGA1 / "matches.parquet"), pd.read_parquet(LIGA1 / "teams.parquet")
    pos = pd.read_parquet(LIGA1 / "average_positions.parquet")
    form = pd.read_parquet(LIGA1 / "lineups.parquet")
    nombres = {int(r.team_id): palabras_club(f"{r.name} {r.full_name}") for r in teams.itertuples()}
    filas, formaciones, descartes = [], [], 0
    for ficha in fichas:
        fecha = pd.Timestamp(ficha["fecha"])
        fechas = pd.to_datetime(matches["date"], errors="coerce", utc=True).dt.tz_localize(None).dt.normalize()
        cerca = matches[(fechas - fecha).abs() <= pd.Timedelta(days=1)]
        ok = cerca[cerca.apply(lambda r: palabras_club(ficha["local"]) <= nombres.get(int(r["home_id"]), set())
                               and palabras_club(ficha["visitante"]) <= nombres.get(int(r["away_id"]), set()), axis=1)] if len(cerca) else cerca
        if len(ok) != 1:
            descartes += 1
            continue
        partido = ok.iloc[0]
        for equipo, team_id in zip(ficha["equipos"], (partido["home_id"], partido["away_id"])):
            propias = pos[(pos["match_id"] == partido["match_id"]) & (pos["team_id"] == team_id) & pos["is_starter"]]
            f = form[(form["match_id"] == partido["match_id"]) & (form["team_id"] == team_id)]["formation"]
            formaciones.append({"real": "-".join(map(str, formacion([linea_fina(j["posicion"], _BASE) for j in equipo["titulares"]]))),
                                "sofascore": f.iloc[0] if len(f) else None})
            for j in equipo["titulares"]:
                fila = propias[propias["shirt_number"] == j["dorsal"]]
                if len(fila) == 1:
                    filas.append({"fina": j["posicion"], "sofascore": fila["position"].iloc[0], "x": float(fila["average_x"].iloc[0])})
    tabla = pd.DataFrame(filas)
    cruce = {} if tabla.empty else {
        fina: {"n": int(len(g)), "sofascore": dict(Counter(g["sofascore"])), "x_media": round(float(g["x"].mean()), 1)} for fina, g in tabla.groupby("fina")
    }
    return {"partidos_descartados": descartes, "cruce": cruce, "formaciones": formaciones}


if __name__ == "__main__":
    raise SystemExit(main())
