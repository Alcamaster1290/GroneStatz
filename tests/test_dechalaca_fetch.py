from __future__ import annotations

from pathlib import Path

from gronestats.scrapers.dechalaca.fetch import fetch_html


class _ExplodingSession:
    """Falla si se usa la red: prueba que el cache evita el request."""

    def get(self, *args, **kwargs):  # noqa: ANN001, ANN002, ANN003
        raise AssertionError("no debe llamar a la red cuando hay cache")


class _FakeResponse:
    def __init__(self, text: str) -> None:
        self.text = text

    def raise_for_status(self) -> None:  # no-op: simula 200 OK
        return None


class _FakeSession:
    """Session mínima que devuelve contenido fijo y registra las llamadas."""

    def __init__(self, text: str) -> None:
        self._text = text
        self.calls: list[str] = []

    def get(self, url, headers=None, timeout=None):  # noqa: ANN001
        self.calls.append(url)
        return _FakeResponse(self._text)


def test_fetch_html_usa_cache_si_existe(tmp_path: Path) -> None:
    cache = tmp_path / "page.html"
    cache.write_text("<html>cacheado</html>", encoding="utf-8")

    result = fetch_html("https://example.com", cache, session=_ExplodingSession())

    assert result == "<html>cacheado</html>"


def test_fetch_html_descarga_y_cachea_en_cache_miss(tmp_path: Path, monkeypatch) -> None:
    # evita el delay real de cortesía durante el test
    monkeypatch.setattr(
        "gronestats.scrapers.dechalaca.fetch.time.sleep", lambda *_: None
    )
    cache = tmp_path / "sub" / "dir" / "page.html"  # el directorio padre NO existe aún
    session = _FakeSession("<html>descargado</html>")

    result = fetch_html("https://example.com", cache, session=session)

    assert result == "<html>descargado</html>"
    assert session.calls == ["https://example.com"]   # hubo request de red
    assert cache.exists()                              # creó el dir padre y escribió cache
    assert cache.read_text(encoding="utf-8") == "<html>descargado</html>"
