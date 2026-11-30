from __future__ import annotations

from pathlib import Path

import pytest

from gronestats.scrapers.dechalaca.fetch import Blocked, RobotsDisallowed, decode, fetch_html


class _ExplodingSession:
    """Falla si se usa la red: prueba que el cache evita el request."""

    def get(self, *args, **kwargs):  # noqa: ANN001, ANN002, ANN003
        raise AssertionError("no debe llamar a la red cuando hay cache")


class _FakeResponse:
    def __init__(self, content: bytes = b"", status: int = 200, encoding: str | None = None) -> None:
        self.content = content
        self.status_code = status
        self.encoding = encoding

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise RuntimeError(self.status_code)


class _FakeSession:
    """Session mínima que entrega las respuestas en orden y registra las llamadas."""

    def __init__(self, *responses: _FakeResponse) -> None:
        self._responses = list(responses)
        self.calls: list[str] = []

    def get(self, url, headers=None, timeout=None):  # noqa: ANN001
        self.calls.append(url)
        return self._responses.pop(0)


def _page(text: str) -> _FakeSession:
    return _FakeSession(_FakeResponse(text.encode("utf-8")))


def test_fetch_html_usa_cache_si_existe(tmp_path: Path) -> None:
    cache = tmp_path / "page.html"
    cache.write_text("<html>cacheado</html>", encoding="utf-8")

    result = fetch_html("https://example.com", cache, session=_ExplodingSession())

    assert result == "<html>cacheado</html>"


def test_fetch_html_descarga_y_cachea_en_cache_miss(tmp_path: Path, monkeypatch) -> None:
    # evita el delay real de cortesía durante el test
    monkeypatch.setattr("gronestats.scrapers.dechalaca.fetch.time.sleep", lambda *_: None)
    cache = tmp_path / "sub" / "dir" / "page.html"  # el directorio padre NO existe aún
    session = _page("<html>descargado</html>")

    result = fetch_html("https://example.com", cache, session=session)

    assert result == "<html>descargado</html>"
    assert session.calls == ["https://example.com"]   # hubo request de red
    assert cache.exists()                              # creó el dir padre y escribió cache
    assert cache.read_text(encoding="utf-8") == "<html>descargado</html>"


def test_decode_prefiere_utf8_y_cae_a_cp1252_sin_perder_tildes() -> None:
    assert decode("Yerón".encode("utf-8"), None) == "Yerón"
    assert decode("Yerón".encode("cp1252"), "utf-8") == "Yerón"
    assert decode("Yerón".encode("cp1252"), None) == "Yerón"


def test_reintenta_ante_429_y_5xx_con_esperas_crecientes(tmp_path: Path) -> None:
    waits: list[float] = []
    session = _FakeSession(_FakeResponse(status=429), _FakeResponse(status=503), _FakeResponse(b"ok"))

    html = fetch_html("https://x/y", tmp_path / "y.html", session=session, sleep=waits.append)

    assert html == "ok"
    assert len(session.calls) == 3
    assert waits[0] < waits[1]


def test_se_rinde_tras_los_intentos_maximos(tmp_path: Path) -> None:
    session = _FakeSession(*[_FakeResponse(status=503) for _ in range(4)])

    with pytest.raises(RuntimeError):
        fetch_html("https://x/y", tmp_path / "y.html", session=session, sleep=lambda s: None)

    assert len(session.calls) == 4
    assert not (tmp_path / "y.html").exists()


def test_403_detiene_el_lote_sin_insistir(tmp_path: Path) -> None:
    session = _FakeSession(_FakeResponse(status=403), _FakeResponse(b"no debe pedirse"))

    with pytest.raises(Blocked):
        fetch_html("https://x/y", tmp_path / "y.html", session=session, sleep=lambda s: None)

    assert len(session.calls) == 1


def test_robots_prohibido_no_hace_la_peticion(tmp_path: Path) -> None:
    class _Robots:
        def allowed(self, url: str) -> bool:
            return False

    session = _page("x")

    with pytest.raises(RobotsDisallowed):
        fetch_html("https://x/administrator/a", tmp_path / "a.html", session=session, robots=_Robots())

    assert session.calls == []
