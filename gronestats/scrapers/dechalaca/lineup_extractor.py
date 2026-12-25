from __future__ import annotations

from pathlib import Path

from playwright.sync_api import sync_playwright


def render_ficha(url: str, *, png_path: Path, html_path: Path, timeout_ms: int = 60000) -> tuple[Path, Path]:
    """Renderiza la ficha con Chromium: guarda screenshot full-page y el HTML renderizado.

    FALLBACK de Capa 2. La vía primaria es `ficha_sheet` (parsea el Google Sheet
    embebido). Esta función solo se usa cuando una ficha no expone su hoja publicada
    y hay que recurrir a la visión sobre el PNG.

    Nota: dechalaca nunca alcanza `networkidle` (iframe de radio + ads siguen
    disparando), por eso se espera a `domcontentloaded` y luego un margen fijo para
    que el iframe de la ficha termine de pintar antes del screenshot.
    """
    png_path.parent.mkdir(parents=True, exist_ok=True)
    html_path.parent.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as p:
        browser = p.chromium.launch()
        try:
            page = browser.new_page(viewport={"width": 1280, "height": 2200})
            page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
            page.wait_for_timeout(5000)  # margen para render tardío del iframe de la ficha
            page.screenshot(path=str(png_path), full_page=True)
            html_path.write_text(page.content(), encoding="utf-8")
        finally:
            browser.close()
    return png_path, html_path
