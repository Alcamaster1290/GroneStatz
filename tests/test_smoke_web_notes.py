"""El smoke de la web FALLA (no se omite) si el walkover con motivo o el partido con resultado oficial no están en la API; se prueba con una API simulada, sin servidores."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import Any

import pytest

SMOKE = Path(__file__).resolve().parents[1] / "scripts" / "smoke_web.py"
spec = importlib.util.spec_from_file_location("smoke_web_under_test", SMOKE)
smoke = importlib.util.module_from_spec(spec)
spec.loader.exec_module(smoke)    # type: ignore[union-attr]

NOTED_PATH = f"/v1/competiciones/liga-2/2026/partidos/{smoke.NOTED_WALKOVER}"
OVERRIDDEN_PATH = f"/v1/competiciones/liga-2/2026/partidos/{smoke.OVERRIDDEN_MATCH}"
OVERRIDE = {"field": {"home": 1, "away": 1}, "official": {"home": 0, "away": 3}}


class Response:
    def __init__(self, status: int, body: Any = None) -> None:
        self.status_code, self._body = status, body

    def json(self) -> Any:
        return self._body


class FakeApi:
    """Responde lo mínimo que pide `competition_checks`; `noted` es la respuesta del walkover con motivo y `overridden` la del partido con resultado oficial."""

    def __init__(self, noted: Response, index_status: int = 200, overridden: Response | None = None) -> None:
        self.noted, self.index_status = noted, index_status
        self.overridden = overridden if overridden is not None else Response(200, {"slug": smoke.OVERRIDDEN_MATCH, "result_override": OVERRIDE})

    def get(self, path: str, params: Any = None) -> Response:
        if path == "/v1/competiciones":
            return Response(self.index_status, {"draft": False, "ligas": [{"liga": "liga-2", "temporadas": [{"season": 2026}]}]})
        if path == NOTED_PATH:
            return self.noted
        if path == OVERRIDDEN_PATH:
            return self.overridden
        if path.endswith("/partidos"):
            return Response(200, {"rows": [{"has_sheet": True, "walkover": False, "slug": "un-partido"}]})
        if path.startswith("/v1/competiciones/liga-2/"):
            return Response(200, {"phases": [{"phase": "fase", "groups": [{"kind": "tabla", "table": [{"club": {"key": "club-a"}}]}]}]})
        raise AssertionError(path)


def _run(noted: Response, overridden: Response | None = None) -> tuple[list, list[str]]:
    checks, _, problems = smoke.competition_checks(FakeApi(noted, overridden=overridden))
    return checks, problems


NOTED_OK = Response(200, {"slug": smoke.NOTED_WALKOVER, "result_note": "FC San Marcos renunció al torneo. Fuente: x."})


def test_con_la_nota_en_la_api_se_comprueba_la_pagina_con_el_rotulo_motivo() -> None:
    checks, problems = _run(Response(200, {"slug": smoke.NOTED_WALKOVER, "result_note": "FC San Marcos renunció al torneo. Fuente: x."}))
    assert problems == []
    page = next(needles for path, needles in checks if path == f"/liga-2/2026/partidos/{smoke.NOTED_WALKOVER}")
    assert page == ["Motivo", "FC San Marcos renunció al torneo", "Fuente: "] and "Resultado de oficio" not in page


@pytest.mark.parametrize(
    ("noted", "needle"),
    [
        (Response(404, {"detail": "no hay"}), "devolvió 404"),                    # el slug cambió o el partido salió del release
        (Response(500, None), "devolvió 500"),
        (Response(200, {"slug": "x"}), "no trae result_note"),                    # la API corre con un código o release anteriores
        (Response(200, {"slug": "x", "result_note": None}), "result_note vacío"),  # el release no se reconstruyó con la fila del CSV
        (Response(200, {"slug": "x", "result_note": ""}), "result_note vacío"),
    ],
)
def test_si_la_api_no_trae_el_walkover_con_motivo_el_smoke_falla_con_un_mensaje_claro(noted: Response, needle: str) -> None:
    checks, problems = _run(noted)
    assert len(problems) == 1 and needle in problems[0] and smoke.NOTED_WALKOVER in problems[0]
    assert not any(path.endswith(smoke.NOTED_WALKOVER) for path, _ in checks)


def test_sin_competiciones_en_la_api_no_hay_nada_que_comprobar() -> None:
    assert smoke.competition_checks(FakeApi(Response(404), index_status=404)) == ([], (), [])


def test_con_el_resultado_oficial_en_la_api_se_comprueba_la_pagina_con_el_oficial_y_el_de_cancha_tachado() -> None:
    checks, problems = _run(NOTED_OK)
    assert problems == []
    page = next(needles for path, needles in checks if path == f"/liga-2/2026/partidos/{smoke.OVERRIDDEN_MATCH}")
    assert page == ["Resultado oficial", "0 – 3", "1 – 1", "en cancha, anulado", "Goles"]


@pytest.mark.parametrize(
    ("overridden", "needle"),
    [
        (Response(404, {"detail": "no hay"}), "devolvió 404"),                                                     # el slug cambió o el partido salió del release
        (Response(200, {"slug": "x"}), "no trae result_override"),                                                  # la API corre con un código o release anteriores (esquema < 1.5.0)
        (Response(200, {"slug": "x", "result_override": None}), "no trae result_override"),                         # el release no se reconstruyó con la fila del CSV
        (Response(200, {"slug": "x", "result_override": {"field": {"home": 1, "away": 1}, "official": {"home": 3, "away": 0}}}), "no trae result_override"),   # otro marcador oficial
    ],
)
def test_si_la_api_no_trae_el_resultado_oficial_el_smoke_falla_con_un_mensaje_claro(overridden: Response, needle: str) -> None:
    checks, problems = _run(NOTED_OK, overridden)
    assert len(problems) == 1 and needle in problems[0] and smoke.OVERRIDDEN_MATCH in problems[0]
    assert not any(path.endswith(smoke.OVERRIDDEN_MATCH) for path, _ in checks)
