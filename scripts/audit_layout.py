"""Auditoría de legibilidad de la web: texto superpuesto, texto cortado y desborde horizontal, en varios anchos y en los dos temas.

Requiere la API (127.0.0.1:8000) y la web (127.0.0.1:3000) en marcha y Edge instalado (se lanza sin ventana y se maneja por el protocolo
de depuración, con el ancho exacto del viewport y `prefers-color-scheme` emulado):
    py -3.11 scripts/audit_layout.py
    py -3.11 scripts/audit_layout.py --only comparador --widths 390,1024 --themes light --shots salida

Cada página se mide con las notas plegadas abiertas. Un problema de tipo error hace que el script termine con código 1:
- desborde-pagina / fuera-de-pantalla: la página tiene scroll horizontal o un texto sale por la derecha sin un contenedor con scroll;
- texto-superpuesto: dos textos de elementos distintos se pisan;
- lineas-pegadas: las líneas de un mismo texto se pisan porque el interlineado es menor que el cuerpo de la letra;
- texto-cortado: un contenedor oculta texto sin puntos suspensivos.
El texto truncado con puntos suspensivos (`truncate`) solo se informa.
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from collections import defaultdict
from pathlib import Path

import httpx
from websocket import create_connection

WEB = "http://127.0.0.1:3000"
API = "http://127.0.0.1:8000"
PORT = int(os.environ.get("AUDIT_PORT", "9223"))  # AUDIT_PORT permite correr varios auditores a la vez
EDGE = os.environ.get("EDGE", r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
ERRORS = {"desborde-pagina", "fuera-de-pantalla", "texto-superpuesto", "lineas-pegadas", "texto-cortado"}

DETECTOR = r"""
(() => {
  const issues = [];
  const doc = document.documentElement;
  const vw = doc.clientWidth;
  const short = (el) => {
    const tag = el.tagName.toLowerCase();
    if (el.id) return tag + '#' + el.id;
    const cls = (typeof el.className === 'string' ? el.className : '').split(/\s+/).filter(Boolean).slice(0, 3).join('.');
    return cls ? tag + '.' + cls : tag;
  };
  const path = (el) => {
    const parts = [];
    for (let e = el, i = 0; e && e !== document.body && i < 3; e = e.parentElement, i++) parts.unshift(short(e));
    return parts.join(' > ');
  };
  document.querySelectorAll('details').forEach((d) => { d.open = true; });
  const clipsX = (s) => s.overflowX !== 'visible' || s.overflowY !== 'visible';

  if (doc.scrollWidth > vw + 1) issues.push({kind: 'desborde-pagina', where: 'html', detail: doc.scrollWidth + ' px de contenido en ' + vw + ' px'});
  const outside = new Set();
  for (const el of document.querySelectorAll('body *')) {
    const r = el.getBoundingClientRect();
    if (r.width === 0 || r.height === 0 || r.right <= vw + 1) continue;
    let clipped = false;
    for (let a = el.parentElement; a && a !== document.body; a = a.parentElement) { if (clipsX(getComputedStyle(a))) { clipped = true; break; } }
    if (!clipped && getComputedStyle(el).position !== 'fixed') outside.add(el);
  }
  let reported = 0;
  for (const el of outside) {
    if (outside.has(el.parentElement) || reported >= 4) continue;
    reported++;
    issues.push({kind: 'fuera-de-pantalla', where: path(el), detail: 'llega a ' + Math.round(el.getBoundingClientRect().right) + ' px de ' + vw});
  }

  const items = [];
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (walker.nextNode()) {
    const node = walker.currentNode;
    const text = node.nodeValue.trim();
    if (!text) continue;
    const el = node.parentElement;
    if (!el || el.closest('svg, script, style, noscript, .sr-only')) continue;
    const cs = getComputedStyle(el);
    if (cs.visibility === 'hidden' || cs.display === 'none' || Number(cs.opacity) === 0) continue;
    const range = document.createRange();
    range.selectNodeContents(node);
    const rects = Array.from(range.getClientRects()).filter((r) => r.width >= 1 && r.height >= 1);
    if (!rects.length) continue;
    let clip = {l: -1e9, t: -1e9, r: 1e9, b: 1e9};
    for (let a = el; a && a !== document.body && a !== doc; a = a.parentElement) {
      if (clipsX(getComputedStyle(a))) {
        const b = a.getBoundingClientRect();
        clip = {l: Math.max(clip.l, b.left), t: Math.max(clip.t, b.top), r: Math.min(clip.r, b.right), b: Math.min(clip.b, b.bottom)};
      }
    }
    for (const r of rects) {
      const box = {l: Math.max(r.left, clip.l), t: Math.max(r.top, clip.t), r: Math.min(r.right, clip.r), b: Math.min(r.bottom, clip.b)};
      if (box.r - box.l < 1 || box.b - box.t < 1) continue;
      items.push({el, text: text.slice(0, 28), l: box.l, t: box.t, r: box.r, b: box.b});
    }
  }
  items.sort((x, y) => x.t - y.t);
  const seen = new Set();
  for (let i = 0; i < items.length; i++) {
    const a = items[i];
    for (let j = i + 1; j < items.length && items[j].t < a.b - 1; j++) {
      const b = items[j];
      const w = Math.min(a.r, b.r) - Math.max(a.l, b.l);
      const h = Math.min(a.b, b.b) - Math.max(a.t, b.t);
      if (w < 2 || h < 2) continue;
      const smaller = Math.min((a.r - a.l) * (a.b - a.t), (b.r - b.l) * (b.b - b.t));
      const ratio = (w * h) / smaller;
      const same = a.el === b.el;
      if (same && Math.abs(a.l - b.l) < 1 && Math.abs(a.t - b.t) < 1) continue;  // el mismo rectángulo informado dos veces
      if (ratio < (same ? 0.15 : 0.3)) continue;
      const kind = same ? 'lineas-pegadas' : 'texto-superpuesto';
      const key = kind + path(a.el) + '|' + path(b.el);
      if (seen.has(key)) continue;
      seen.add(key);
      issues.push({kind, where: path(a.el) + (same ? '' : '  ×  ' + path(b.el)), detail: '«' + a.text + '» y «' + b.text + '» (' + Math.round(ratio * 100) + ' %)'});
    }
  }

  for (const el of document.querySelectorAll('body *')) {
    const s = getComputedStyle(el);
    if (!(s.overflowX === 'hidden' || s.overflowX === 'clip') || el.closest('.sr-only')) continue;
    if (el.scrollWidth <= el.clientWidth + 1 || !el.textContent.trim()) continue;
    const kind = s.textOverflow === 'ellipsis' ? 'truncado' : 'texto-cortado';
    issues.push({kind, where: path(el), detail: '«' + el.textContent.trim().slice(0, 40) + '» (' + el.scrollWidth + ' px en ' + el.clientWidth + ' px)'});
  }
  return JSON.stringify(issues);
})()
"""


class Cdp:
    """Cliente mínimo del protocolo de depuración de Chromium sobre un websocket."""

    def __init__(self, url: str) -> None:
        self.ws = create_connection(url, timeout=90, suppress_origin=True)
        self.counter = 0

    def call(self, method: str, **params):
        self.counter += 1
        ident = self.counter
        self.ws.send(json.dumps({"id": ident, "method": method, "params": params}))
        while True:
            message = json.loads(self.ws.recv())
            if message.get("id") == ident:
                if "error" in message:
                    raise RuntimeError(f"{method}: {message['error']}")
                return message.get("result", {})

    def evaluate(self, expression: str, wait: bool = False):
        result = self.call("Runtime.evaluate", expression=expression, returnByValue=True, awaitPromise=wait)
        if "exceptionDetails" in result:
            raise RuntimeError(result["exceptionDetails"].get("text", "error de JavaScript"))
        return result["result"].get("value")


def launch_edge(profile: Path) -> subprocess.Popen:
    args = [EDGE, "--headless=new", f"--remote-debugging-port={PORT}", f"--user-data-dir={profile}", "--hide-scrollbars", "--disable-gpu", "--no-first-run", "--no-default-browser-check", "about:blank"]
    process = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    deadline = time.time() + 30
    while time.time() < deadline:
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json/version", timeout=2).read()
            return process
        except OSError:
            time.sleep(0.4)
    process.kill()
    raise RuntimeError("Edge no abrió el puerto de depuración")


def competition_routes(api: httpx.Client) -> list[tuple[str, str]]:
    """Páginas de Liga 2 y Liga 3 (nombres `competicion-*`); vacío si la API no tiene el bundle de competiciones."""
    index = api.get("/v1/competiciones")
    if index.status_code != 200:
        return []
    ligas = {item["liga"]: item["temporadas"] for item in index.json()["ligas"]}
    liga, season = "liga-2", ligas["liga-2"][0]["season"]
    view = api.get(f"/v1/competiciones/{liga}/{season}").json()
    club = next(g for phase in view["phases"] for g in phase["groups"] if g["kind"] == "tabla")["table"][0]["club"]["key"]
    played = api.get(f"/v1/competiciones/{liga}/{season}/partidos", params={"limit": 100}).json()["rows"]
    match = next(row for row in played if row["has_sheet"] and not row["walkover"])
    serie = next((phase["phase"] for phase in view["phases"] if any(g["kind"] == "serie" for g in phase["groups"])), None)
    pages = [
        ("competicion-temporada", f"/{liga}/{season}"),
        ("competicion-temporada-liga3", f"/liga-3/{ligas['liga-3'][0]['season']}"),
        ("competicion-partidos", f"/{liga}/{season}/partidos"),
        ("competicion-partidos-filtros", f"/{liga}/{season}/partidos?club={club}&desde=2026-03-01&hasta=2026-12-31"),
        ("competicion-partido", f"/{liga}/{season}/partidos/{match['slug']}"),
        ("competicion-club", f"/{liga}/{season}/clubes/{club}"),
        ("competicion-estado", "/estado"),
        ("competicion-no-encontrada", f"/{liga}/{season}/clubes/no-existe"),
    ]
    if serie:
        pages.insert(1, ("competicion-temporada-serie", f"/{liga}/{season}?fase={serie}"))
    return pages


def movement_routes(api: httpx.Client) -> list[tuple[str, str]]:
    """Páginas con movimientos de clubes reales (nombres `movimientos-*`): la temporada de Liga 1 con un club que salió a mitad de torneo, con su partido anulado y su ficha, y las de Liga 2 y 3 con retiros o expulsiones."""
    seasons = api.get("/v1/release").json()["seasons"]
    if api.get("/v1/movimientos", params={"liga": "liga-1", "season": seasons[0]}).status_code != 200:
        return []   # una API sin movimientos: no hay nada que auditar
    pages: list[tuple[str, str]] = []
    for season in seasons:
        left = api.get("/v1/movimientos", params={"liga": "liga-1", "season": season}).json()["groups"]["salieron_en_torneo"]
        if left and left[0]["partidos_afectados"] and left[0]["team_id"] is not None:
            match_id = left[0]["partidos_afectados"].split(";")[0].strip()
            pages += [("movimientos-liga", f"/liga/{season}/Clausura"), ("movimientos-partidos", f"/partidos?season={season}&equipo={left[0]['team_id']}"), ("movimientos-partido-anulado", f"/partidos/{match_id}"),
                      ("movimientos-equipo", f"/equipos/{left[0]['team_id']}-x?season={season}")]
            break
    index = api.get("/v1/competiciones")
    if index.status_code != 200:
        return pages
    for liga, season in (("liga-2", 2026), ("liga-3", 2026), ("liga-3", 2025)):
        left = api.get("/v1/movimientos", params={"liga": liga, "season": season}).json()["groups"]["salieron_en_torneo"]
        if not left:
            continue
        pages += [(f"movimientos-{liga}-{season}", f"/{liga}/{season}"), (f"movimientos-{liga}-{season}-partidos", f"/{liga}/{season}/partidos")]
        entry = left[0]
        if entry["club_key"]:
            pages.append((f"movimientos-{liga}-{season}-club", f"/{liga}/{season}/clubes/{entry['club_key']}"))
        slug = (entry["partidos_afectados"] or "").split(";")[0].strip()
        if slug:
            pages.append((f"movimientos-{liga}-{season}-partido", f"/{liga}/{season}/partidos/{slug}"))
    return pages


def routes() -> list[tuple[str, str]]:
    """Páginas representativas con ids reales de la API: (nombre corto, ruta)."""
    api = httpx.Client(base_url=API, timeout=30)
    seasons = api.get("/v1/release").json()["seasons"]
    season, other = seasons[0], seasons[1]  # ``other`` = una temporada anterior, para comparar un club consigo mismo
    standings = api.get(f"/v1/seasons/{season}/standings", params={"tournament": "Clausura"}).json()
    leader, second = standings["rows"][0], standings["rows"][1]
    strip = api.get(f"/v1/teams/{leader['team_id']}/seasons/{season}/matches").json()
    match = next(item for item in strip["tournaments"]["Clausura"] if item["result"])
    top = api.get(f"/v1/seasons/{season}/player-leaders", params={"limit": 3}).json()["categories"][0]["rows"]
    scorer, runner_up = top[0], top[1]
    keeper = api.get(f"/v1/seasons/{season}/players", params={"role": "G", "limit": 1}).json()["rows"][0]
    forwards = api.get(f"/v1/seasons/{season}/players", params={"role": "F", "limit": 3}).json()["rows"]
    ids = ",".join(str(player["player_id"]) for player in forwards)
    a, b = leader["team_id"], second["team_id"]
    longest = max(standings["rows"], key=lambda row: len(row.get("name") or ""))["team_id"]  # el nombre más largo: el peor caso de texto en los recuadros
    return [
        ("liga", f"/liga/{season}/Clausura"),
        ("liga-altura-totales", f"/liga/{season}/Clausura?cond=visita&altura=altura&valores=total"),
        ("liga-acumulada", f"/liga/{season}/Acumulada"),
        ("partidos", f"/partidos?season={season}"),
        ("partido", f"/partidos/{match['match_id']}"),
        ("equipo", f"/equipos/{a}-x?season={season}&torneo=Clausura"),
        ("jugadores", f"/jugadores?season={season}"),
        ("jugador", f"/jugadores/{scorer['player_id']}-x?season={season}"),
        ("arquero", f"/jugadores/{keeper['player_id']}-x?season={season}"),
        ("lista", f"/jugadores/lista?ids={scorer['player_id']},{runner_up['player_id']}&season={season}"),
        ("comparador-clubes", f"/comparador/clubes?season={season}&a={a}&b={b}"),
        ("comparador-clubes-contra", f"/comparador/clubes?season={season}&a={a}&b={b}&torneo=Clausura&cond=local&lado=contra"),
        ("comparador-clubes-mismo", f"/comparador/clubes?a={a}@{other}&b={a}@{season}"),
        ("comparador-clubes-mismo-largo", f"/comparador/clubes?a={longest}@{other}&b={longest}@{season}"),
        ("comparador-clubes-temporadas", f"/comparador/clubes?a={a}@{other}&b={b}@{season}&cond_a=local"),
        ("equipo-comparar", f"/equipos/{longest}-x?season={season}&objetivo={season}&referencia={other}&referencia={seasons[2]}"),
        ("equipo-anterior", f"/equipos/{a}-x?season={other}"),
        ("estadisticas", "/estadisticas"),
        ("estadisticas-delanteros", "/estadisticas?linea=delanteros"),
        ("estadisticas-medios", "/estadisticas?linea=medios"),
        ("estadisticas-trios", "/estadisticas?linea=trios"),
        ("estadisticas-min30", f"/estadisticas?linea=delanteros&season={seasons[0]}&min=30"),
        ("estadisticas-temporada", f"/estadisticas?linea=delanteros&season={seasons[3]}"),
        ("estadisticas-liga2", "/liga-2/2026/estadisticas"),
        ("estadisticas-liga3", "/liga-3/2026/estadisticas"),
        ("comparador-jugadores", f"/comparador/jugadores?season={season}&ids={ids}"),
        ("simulador", f"/simulador?season={season}"),
        ("simulador-llaves", "/simulador?season=2022&torneo=Llaves"),
        ("altura", f"/altura?season={season}"),
        ("estado", "/estado"),
        ("no-encontrada", "/equipos/abc"),
    ] + competition_routes(api) + movement_routes(api)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--only", default="", help="solo las rutas cuyo nombre contenga este texto")
    parser.add_argument("--widths", default="1440,1024,768,390")
    parser.add_argument("--themes", default="light,dark")
    parser.add_argument("--shots", default="", help="carpeta donde guardar una captura de cada página con errores")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    widths = [int(value) for value in args.widths.split(",") if value]
    themes = [value for value in args.themes.split(",") if value]
    pages = [(name, path) for name, path in routes() if args.only in name]
    shots = Path(args.shots) if args.shots else None
    if shots:
        shots.mkdir(parents=True, exist_ok=True)

    profile = Path(tempfile.mkdtemp(prefix="audit-edge-"))
    process = launch_edge(profile)
    found: dict[tuple[str, str, str], list[str]] = defaultdict(list)
    errors = 0
    try:
        target = next(item for item in json.loads(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json/list").read()) if item["type"] == "page")
        cdp = Cdp(target["webSocketDebuggerUrl"])
        cdp.call("Page.enable")
        for name, path in pages:
            for theme in themes:
                cdp.call("Emulation.setEmulatedMedia", features=[{"name": "prefers-color-scheme", "value": theme}])
                for width in widths:
                    cdp.call("Emulation.setDeviceMetricsOverride", width=width, height=900, deviceScaleFactor=1, mobile=False)
                    cdp.call("Page.navigate", url=WEB + path)
                    deadline = time.time() + 60
                    while time.time() < deadline and cdp.evaluate("document.readyState") != "complete":
                        time.sleep(0.2)
                    cdp.evaluate("document.fonts.ready.then(() => true)", wait=True)
                    time.sleep(0.5)  # hidratación
                    issues = json.loads(cdp.evaluate(DETECTOR))
                    bad = [item for item in issues if item["kind"] in ERRORS]
                    errors += len(bad)
                    label = f"{name:26} {width:>5} px {theme:5}"
                    print(f"{'FALLA' if bad else 'ok   '} {label} " + (f"{len(bad)} problema(s)" if bad else ("sin problemas" if not issues else f"{len(issues)} truncado(s)")))
                    for item in issues:
                        found[(item["kind"], item["where"], item["detail"])].append(f"{name}@{width}/{theme}")
                    if bad and shots:
                        data = cdp.call("Page.captureScreenshot", format="png", captureBeyondViewport=True)["data"]
                        (shots / f"{name}_{width}_{theme}.png").write_bytes(base64.b64decode(data))
    finally:
        process.kill()
        shutil.rmtree(profile, ignore_errors=True)

    print("\n=== Problemas (agrupados) ===")
    ordered = sorted(found.items(), key=lambda entry: (entry[0][0] not in ERRORS, entry[0][0], entry[0][1]))
    for (kind, where, detail), places in ordered:
        mark = "ERROR" if kind in ERRORS else "info "
        print(f"{mark} {kind:17} {where}\n      {detail}\n      en: {', '.join(places[:6])}{' …' if len(places) > 6 else ''}")
    print(f"\n{errors} problema(s) en total; {sum(1 for key in found if key[0] in ERRORS)} distinto(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
