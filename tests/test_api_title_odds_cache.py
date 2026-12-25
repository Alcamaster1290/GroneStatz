"""``title-odds`` de la API: lo caro (los partidos que le quedan a cada equipo en cada fecha) solo depende del release, así que se calcula una vez por release y temporada.

Sin esto, cada vez que alguien cambiaba de año o de torneo en la página de Liga 1 la API recalculaba ~2,3 s con los mismos datos. La memoria vive en el ``Release``: un ``reload`` abre
uno nuevo y empieza vacía, así que nunca se sirve algo de un release anterior.
"""

from __future__ import annotations

import threading
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from gronestats.analysis import scenario
from gronestats.api import queries
from gronestats.api.app import create_app
from gronestats.api.store import Store
from gronestats.web_bundle.build import build_web_bundle
from tests.fixtures.web_inputs import SEASONS, make_web_inputs


@pytest.fixture(scope="module")
def bundle(tmp_path_factory: pytest.TempPathFactory) -> Path:
    root = tmp_path_factory.mktemp("api_title_odds_cache")
    inputs = make_web_inputs(root / "inputs")
    out = root / "web"
    build_web_bundle(inputs.data_dir, inputs.analytics_dir, inputs.analytics_dir, out, seasons=SEASONS, images_dir=inputs.images_dir)
    return out


def _count_title_pending(monkeypatch: pytest.MonkeyPatch) -> list[int]:
    """Cuenta las veces que se calcula ``title_pending`` (por temporada); ``queries`` lo importa al llamarlo, así que basta cambiarlo en ``scenario``."""
    calls: list[int] = []
    real = scenario.title_pending
    monkeypatch.setattr(scenario, "title_pending", lambda frame, season: (calls.append(season), real(frame, season))[1])
    return calls


def test_title_pending_asks_each_cut_of_each_tournament_only_once(bundle: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    release = Store(bundle, None).release
    frame = queries._scenario_matches(release)
    asked: list[tuple[int, str, int]] = []
    real = scenario.pending_matches
    monkeypatch.setattr(scenario, "pending_matches", lambda matches, season, tour, cut: (asked.append((season, tour, cut)), real(matches, season, tour, cut))[1])

    scenario.title_pending(frame, 2026)

    assert asked and len(asked) == len(set(asked))  # la acumulada reutiliza los cortes del Apertura y del Clausura en vez de volver a calcularlos


def test_title_pending_gives_what_asking_every_point_directly_gives(bundle: Path) -> None:
    """La memoria de cortes no cambia el resultado: cada punto de cada pestaña es lo que da ``pending_matches`` pedido directo, sin memoria (así se calculaba antes)."""
    frame = queries._scenario_matches(Store(bundle, None).release)
    frame = frame if "kickoff" in frame.columns else scenario.kickoffs(frame)
    mine = frame[frame["season"] == 2026]
    progress = {tour: scenario._progress(mine[mine["tour"] == tour]) for tour in scenario.SHORT_TOURNAMENTS}

    result = scenario.title_pending(frame, 2026)

    for tour, (done, _, _) in progress.items():
        assert result[tour] == [scenario.pending_matches(frame, 2026, tour, cut) for cut in range(done + 1)]
    (done_a, last_a, _), (done_c, _, _) = progress["Apertura"], progress["Clausura"]
    expected = []
    for cut in range(scenario.accumulated_points(done_a, last_a, done_c) + 1):
        first, second = scenario.pending_matches(frame, 2026, "Apertura", min(cut, last_a)), scenario.pending_matches(frame, 2026, "Clausura", max(0, cut - last_a))
        expected.append({team: first.get(team, 0) + second.get(team, 0) for team in set(first) | set(second)})
    assert result["Acumulada"] == expected


def test_the_title_odds_of_a_season_are_computed_once_per_release(bundle: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    calls = _count_title_pending(monkeypatch)
    client = TestClient(create_app(bundle_dir=bundle, images_dir=tmp_path))

    first = client.get("/v1/seasons/2026/title-odds")
    again = client.get("/v1/seasons/2026/title-odds")
    other = client.get("/v1/seasons/2025/title-odds")

    assert first.status_code == again.status_code == other.status_code == 200
    assert first.json() == again.json()
    assert calls == [2026, 2025]  # una vez por temporada, no una por petición


def test_a_reload_starts_with_a_clean_memory(bundle: Path) -> None:
    store = Store(bundle, None)
    old = store.release
    assert old.memo("clave", lambda: "viejo") == "viejo"

    new = store.reload()

    assert new is not old and new.memo("clave", lambda: "nuevo") == "nuevo"
    assert old.memo("clave", lambda: "otro") == "viejo"  # lo ya calculado de un release no se mezcla con el siguiente


def test_memo_computes_once_even_when_requests_arrive_together(bundle: Path) -> None:
    release = Store(bundle, None).release
    builds: list[int] = []

    def slow() -> object:
        builds.append(1)
        time.sleep(0.05)
        return object()

    results: list[object] = []
    threads = [threading.Thread(target=lambda: results.append(release.memo("junto", slow))) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert len(builds) == 1 and len({id(item) for item in results}) == 1


def test_memo_keeps_nothing_when_the_calculation_fails(bundle: Path) -> None:
    release = Store(bundle, None).release

    def broken() -> int:
        raise RuntimeError("falló")

    with pytest.raises(RuntimeError):
        release.memo("falla", broken)

    assert release.memo("falla", lambda: 5) == 5  # el fallo no quedó guardado: el siguiente intento calcula de verdad


def test_the_warm_up_leaves_every_season_ready_before_the_first_visit(bundle: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    calls = _count_title_pending(monkeypatch)
    app = create_app(bundle_dir=bundle, images_dir=tmp_path, warm=True)
    assert app.state.warmup is not None
    app.state.warmup.join(timeout=120)
    ready = sorted(calls)

    TestClient(app).get("/v1/seasons/2026/title-odds")
    TestClient(app).get("/v1/seasons/2025/title-odds")

    assert ready == [2025, 2026] and sorted(calls) == ready  # la primera visita no calculó nada más


def test_the_app_does_not_warm_up_unless_asked(bundle: Path, tmp_path: Path) -> None:
    assert create_app(bundle_dir=bundle, images_dir=tmp_path).state.warmup is None  # las pruebas y los usos sueltos no lanzan hilos


def test_different_keys_compute_at_the_same_time_and_one_build_may_use_another_key(bundle: Path) -> None:
    release = Store(bundle, None).release
    started = {"a": threading.Event(), "b": threading.Event()}
    seen: dict[str, bool] = {}

    def build(me: str, other: str) -> str:
        started[me].set()
        seen[me] = started[other].wait(timeout=5)  # si los dos cálculos se turnan (un solo candado), el otro nunca arranca y esto da False
        return me

    threads = [threading.Thread(target=lambda: release.memo("a", lambda: build("a", "b"))), threading.Thread(target=lambda: release.memo("b", lambda: build("b", "a")))]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert seen == {"a": True, "b": True}
    assert release.memo("fuera", lambda: release.memo("dentro", lambda: 7) + 1) == 8  # un cálculo puede pedir otro valor memorizado sin bloquearse


def test_the_warm_up_goes_on_with_the_next_season_when_one_fails(bundle: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    done: list[int] = []
    real = queries.title_odds_series

    def flaky(release, season):
        if season == 2026:
            raise RuntimeError("falló esta temporada")
        done.append(season)
        return real(release, season)

    monkeypatch.setattr(queries, "title_odds_series", flaky)
    app = create_app(bundle_dir=bundle, images_dir=tmp_path, warm=True)
    app.state.warmup.join(timeout=120)

    assert done == [2025]  # 2026 falló y se registró; 2025 se calentó igual


def test_a_reload_warms_up_the_new_release(bundle: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    calls = _count_title_pending(monkeypatch)
    app = create_app(bundle_dir=bundle, images_dir=tmp_path, warm=True)
    app.state.warmup.join(timeout=120)
    first = app.state.warmup
    assert sorted(calls) == [2025, 2026]

    assert TestClient(app).post("/internal/reload").json()["reloaded"] is True
    assert app.state.warmup is not first
    app.state.warmup.join(timeout=120)

    assert sorted(calls) == [2025, 2025, 2026, 2026]  # el release nuevo empezó vacío y se volvió a calentar
