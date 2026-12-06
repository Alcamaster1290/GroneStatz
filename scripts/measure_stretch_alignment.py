"""Mide en Edge que la banda de tramos comparta izquierda y ancho con la barra de minutos y con el área del impulso (a 4 anchos y 2 temas).

Requiere la API y la web en marcha y Edge instalado (como `audit_layout.py`, de donde reutiliza el cliente de depuración):
    py -3.11 scripts/measure_stretch_alignment.py [--match 16280839]
Termina con código 1 si alguna diferencia pasa de 1 px.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import audit_layout as audit  # noqa: E402

JS = r"""
(() => {
  const svg = document.querySelector('svg[role="img"][aria-label^="Impulso"]');
  const stints = Array.from(document.querySelectorAll('rect[fill="var(--line)"]')).filter((r) => r.closest('svg') && r.closest('svg').getAttribute('aria-hidden') === 'true');
  const bands = Array.from(document.querySelectorAll('div.relative.h-6[aria-hidden="true"]'));
  if (!svg) return JSON.stringify({error: 'sin gráfico de impulso'});
  const s = svg.getBoundingClientRect();
  const [, , vw] = svg.getAttribute('viewBox').split(' ').map(Number);
  const plot = {left: s.left + s.width * 30 / vw, width: s.width * 700 / vw};
  const rect = (el) => { const r = el.getBoundingClientRect(); return {left: r.left, width: r.width}; };
  return JSON.stringify({plot, stints: stints.slice(0, 2).map(rect), bands: bands.map(rect), docWidth: document.documentElement.scrollWidth, viewport: document.documentElement.clientWidth});
})()
"""


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--match", default="16280839")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    profile = Path(tempfile.mkdtemp(prefix="align-edge-"))
    process = audit.launch_edge(profile)
    worst, failures = 0.0, 0
    try:
        target = next(item for item in json.loads(urllib.request.urlopen(f"http://127.0.0.1:{audit.PORT}/json/list").read()) if item["type"] == "page")
        cdp = audit.Cdp(target["webSocketDebuggerUrl"])
        cdp.call("Page.enable")
        for theme in ("light", "dark"):
            cdp.call("Emulation.setEmulatedMedia", features=[{"name": "prefers-color-scheme", "value": theme}])
            for width in (1440, 1024, 768, 390):
                cdp.call("Emulation.setDeviceMetricsOverride", width=width, height=900, deviceScaleFactor=1, mobile=False)
                cdp.call("Page.navigate", url=f"{audit.WEB}/partidos/{args.match}")
                deadline = time.time() + 60
                while time.time() < deadline and cdp.evaluate("document.readyState") != "complete":
                    time.sleep(0.2)
                cdp.evaluate("document.fonts.ready.then(() => true)", wait=True)
                time.sleep(0.6)
                data = json.loads(cdp.evaluate(JS))
                if "error" in data:
                    print(f"FALLA {width:>5} px {theme:5} {data['error']}")
                    failures += 1
                    continue
                diffs = []
                for band in data["bands"]:
                    for ref in (data["plot"], *data["stints"]):
                        diffs += [abs(band["left"] - ref["left"]), abs(band["width"] - ref["width"])]
                biggest = max(diffs) if diffs else 999.0
                worst = max(worst, biggest)
                overflow = data["docWidth"] > data["viewport"] + 1
                bad = biggest > 1.0 or not data["bands"] or overflow
                failures += int(bad)
                print(f"{'FALLA' if bad else 'ok   '} {width:>5} px {theme:5} bandas={len(data['bands'])} mayor diferencia={biggest:.2f} px  desborde={'sí' if overflow else 'no'}  (banda {data['bands'][0]['left']:.1f}+{data['bands'][0]['width']:.1f}, impulso {data['plot']['left']:.1f}+{data['plot']['width']:.1f})" if data["bands"] else f"FALLA {width:>5} px {theme:5} sin bandas")
    finally:
        process.kill()
        shutil.rmtree(profile, ignore_errors=True)
    print(f"\nmayor diferencia de todas: {worst:.2f} px; {failures} caso(s) fuera de tolerancia")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
