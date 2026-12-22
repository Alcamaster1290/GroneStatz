"""El ensamblador de la API para Vercel (``scripts/build_vercel_api.py``) sobre bundles de juguete: nada depende de los datos reales del repo.

Cubre el cierre de imports, el contenido mínimo de la salida (releases reales, sin enlaces, solo las imágenes citadas), la idempotencia, los errores claros y la
prueba de humo sobre la carpeta ensamblada (subproceso con ``cwd`` en ella y sin la raíz del repo en ``sys.path``).
"""

from __future__ import annotations

import ast
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pandas as pd
import pytest

from gronestats.web_bundle.build import build_web_bundle
from gronestats.web_bundle.competitions_schema import COLUMN_TYPES, COMPETITION_TABLES, OPTIONAL_COMPETITION_TABLES
from gronestats.web_bundle.schema import TABLES
from tests.fixtures.competitions_bundle import write_competitions_bundle
from tests.fixtures.web_inputs import PNG, SEASONS, make_web_inputs

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "scripts" / "build_vercel_api.py"
TEMPLATES = REPO / "deploy" / "vercel-api"


def _load_script():
    spec = importlib.util.spec_from_file_location("build_vercel_api", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module   # los dataclass con anotaciones en texto buscan su módulo aquí
    spec.loader.exec_module(module)
    return module


bva = _load_script()


# ---------------------------------------------------------------------------------------------------------------------------------------------
# Mundo de juguete: Liga 1 (2 temporadas), competiciones, imágenes (con señuelos que ningún release cita) y partidos programados
# ---------------------------------------------------------------------------------------------------------------------------------------------

FIXTURE_COLUMNS = ["liga", "season", "source_match_id", "kickoff_utc", "status", "home_id", "home_name", "away_id", "away_name", "round", "round_name", "tournament_name", "venue", "fetched_at"]


@pytest.fixture(scope="module")
def world(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    root = tmp_path_factory.mktemp("vercel_api_world")
    inputs = make_web_inputs(root / "inputs")
    liga1 = root / "web"
    build_web_bundle(inputs.data_dir, inputs.analytics_dir, inputs.analytics_dir, liga1, seasons=SEASONS, images_dir=inputs.images_dir)
    images = root / "images"
    for folder, names in (("players", ("11.png", "999.png")), ("teams", ("1.png", "77.png"))):   # 999 y 77: señuelos que ningún release cita
        (images / folder).mkdir(parents=True)
        for name in names:
            (images / folder / name).write_bytes(PNG)
    competitions = root / "competiciones"
    write_competitions_bundle(competitions)
    upcoming = root / "upcoming"
    upcoming.mkdir()
    row = {"liga": "liga-1", "season": 2026, "source_match_id": 1, "kickoff_utc": "2026-12-13T20:30:00+00:00", "status": "notstarted", "home_id": 1, "home_name": "Alfa", "away_id": 2,
           "away_name": "Beta", "round": None, "round_name": None, "tournament_name": "Liga 1", "venue": "Estadio", "fetched_at": "2026-12-04T12:00:00+00:00"}
    frame = pd.DataFrame([row], columns=FIXTURE_COLUMNS)
    frame["season"] = frame["season"].astype("Int64")
    frame.to_parquet(upcoming / "fixtures.parquet", index=False)
    (upcoming / "manual.csv").write_text("liga,season,tie,leg,kickoff,venue,fuente\n", encoding="utf-8")
    return {"root": root, "liga1": liga1, "competitions": competitions, "images": images, "fixtures": upcoming / "fixtures.parquet", "inputs_images": inputs.images_dir}


def _paths(world: dict[str, Path]) -> dict:
    return {"liga1_dir": world["liga1"], "competitions_dir": world["competitions"], "fixtures": world["fixtures"], "images_dir": world["images"]}


@pytest.fixture(scope="module")
def assembled(world: dict[str, Path], tmp_path_factory: pytest.TempPathFactory):
    out = tmp_path_factory.mktemp("vercel_api_out") / ".vercel-api"
    report = bva.build(out, **_paths(world))
    return out, report


def _tree(root: Path) -> dict[str, int]:
    return {path.relative_to(root).as_posix(): path.stat().st_size for path in sorted(root.rglob("*")) if path.is_file()}


# ---------------------------------------------------------------------------------------------------------------------------------------------
# Cierre de imports
# ---------------------------------------------------------------------------------------------------------------------------------------------


def test_closure_follows_nested_relative_and_submodule_imports(tmp_path: Path) -> None:
    project = tmp_path / "proj"
    files = {
        "pkg/__init__.py": "",
        "pkg/app.py": "import os\nimport numpy as np\nfrom pkg import util\nfrom .sub import thing\nfrom pkg.ns import mod\nfrom pkg.consts import NAME  # NAME es un atributo de pkg.consts, no un módulo\n",
        "pkg/util.py": "def go():\n    from pkg.lazy import deep   # import dentro de una función\n    return deep\n",
        "pkg/lazy.py": "import scipy\n",
        "pkg/sub/__init__.py": "",
        "pkg/sub/thing.py": "from ..helpers import h\n",
        "pkg/helpers.py": "",
        "pkg/ns/mod.py": "",   # paquete de espacio de nombres: sin __init__.py
        "pkg/unused.py": "import yaml\n",
        "pkg/consts.py": "NAME = 1\n",
    }
    for name, content in files.items():
        (project / name).parent.mkdir(parents=True, exist_ok=True)
        (project / name).write_text(content, encoding="utf-8")

    modules, third = bva.import_closure(project, "pkg.app")

    assert set(modules) == {"pkg", "pkg.app", "pkg.util", "pkg.lazy", "pkg.sub", "pkg.sub.thing", "pkg.helpers", "pkg.ns", "pkg.ns.mod", "pkg.consts"}
    assert "pkg.unused" not in modules
    assert set(third) == {"numpy", "scipy"}   # la librería estándar no cuenta y yaml solo lo importa un módulo que nadie usa


def test_real_closure_keeps_what_the_api_can_load_and_nothing_else() -> None:
    modules, third = bva.import_closure(REPO)

    assert {"gronestats.api.app", "gronestats.api.queries", "gronestats.web_bundle.validate", "gronestats.web_bundle.competitions_schema"} <= set(modules)
    assert "gronestats.analysis.season_compare" in modules   # solo se importa dentro de queries.team_compare_seasons
    assert "gronestats" in modules and "gronestats.analysis" in modules   # el paquete raíz y el espacio de nombres (analysis no tiene __init__.py)
    leaked = [name for name in modules if re.match(r"gronestats\.(data|processing|scrapers|dashboard|visualization|stats|utils|scripts)(\.|$)", name)]
    assert leaked == []
    assert set(third) == {"duckdb", "fastapi", "numpy", "pandas", "scipy"}   # sin pyarrow: la API lee esquemas y claves con DuckDB (web_bundle/parquet_io.py)
    assert "gronestats.web_bundle.parquet_io" in modules
    assert "gronestats.web_bundle.competitions_validate" not in modules   # lo único que aún importa pyarrow es el constructor de competiciones, que no se despliega


def test_dependency_check_reports_a_missing_package_and_accepts_the_template(tmp_path: Path) -> None:
    _, third = bva.import_closure(REPO)

    bva.check_dependencies(third, TEMPLATES / "requirements.txt")   # no lanza

    incomplete = tmp_path / "requirements.txt"
    incomplete.write_text("\n".join(line for line in (TEMPLATES / "requirements.txt").read_text(encoding="utf-8").splitlines() if not line.startswith("scipy")), encoding="utf-8")
    with pytest.raises(bva.BuildError, match="scipy"):
        bva.check_dependencies(third, incomplete)


# ---------------------------------------------------------------------------------------------------------------------------------------------
# Contenido de la salida
# ---------------------------------------------------------------------------------------------------------------------------------------------


def test_output_has_templates_real_releases_and_only_the_cited_images(assembled, world: dict[str, Path]) -> None:
    out, report = assembled
    liga1_id = json.loads((world["liga1"] / "current" / "manifest.json").read_text(encoding="utf-8"))["release_id"]
    comp_id = json.loads((world["competitions"] / "current" / "manifest.json").read_text(encoding="utf-8"))["release_id"]

    for name in bva.TEMPLATE_FILES:
        assert (out / name).is_file(), name
    assert report.liga1_release == liga1_id and report.competitions_release == comp_id

    for base, release_id, tables in (("data/liga1", liga1_id, TABLES), ("data/competiciones", comp_id, COMPETITION_TABLES)):
        folder = out / base
        assert [path.name for path in (folder / "releases").iterdir()] == [release_id]   # solo el release actual
        assert sorted(path.name for path in (folder / "current").iterdir()) == ["manifest.json"]   # el puntero es solo el manifest
        assert json.loads((folder / "current" / "manifest.json").read_text(encoding="utf-8"))["release_id"] == release_id
        assert {path.name for path in (folder / "releases" / release_id).iterdir()} == {f"{table}.parquet" for table in tables} | {"manifest.json"}

    assert sorted(path.name for path in (out / "data" / "upcoming").iterdir()) == ["fixtures.parquet", "manual.csv"]
    cited_photos = set(pd.read_parquet(world["liga1"] / "current" / "players.parquet", columns=["photo"])["photo"].dropna())
    assert cited_photos == {"11.png"}
    assert sorted(path.name for path in (out / "images" / "players").iterdir()) == ["11.png"]   # el señuelo 999.png se queda fuera
    assert sorted(path.name for path in (out / "images" / "teams").iterdir()) == ["1.png"]   # 77.png también (los escudos de los toys son 1..4 y solo existe el 1)
    assert (report.crests, report.photos) == (1, 1)


def test_the_optional_preseason_tables_travel_only_when_the_release_has_them(world: dict[str, Path], tmp_path: Path) -> None:
    from gronestats.web_bundle.schema import OPTIONAL_GROUPS
    from tests.test_preseason import _tables

    liga1 = tmp_path / "liga1"
    shutil.copytree(world["liga1"], liga1)
    release_id = json.loads((liga1 / "current" / "manifest.json").read_text(encoding="utf-8"))["release_id"]
    folder = liga1 / "releases" / release_id
    for name, frame in zip(OPTIONAL_GROUPS["preseason"], _tables()):
        frame.to_parquet(folder / f"{name}.parquet", index=False)
    out = tmp_path / ".vercel-api"
    bva.build(out, **{**_paths(world), "liga1_dir": liga1})
    copied = {path.name for path in (out / "data" / "liga1" / "releases" / release_id).iterdir()}
    assert copied == {f"{table}.parquet" for table in (*TABLES, *OPTIONAL_GROUPS["preseason"])} | {"manifest.json"}


def test_the_player_nationality_table_travels_when_the_release_has_it(world: dict[str, Path], tmp_path: Path) -> None:
    from tests.test_nationality import _valid

    liga1 = tmp_path / "liga1"
    shutil.copytree(world["liga1"], liga1)
    release_id = json.loads((liga1 / "current" / "manifest.json").read_text(encoding="utf-8"))["release_id"]
    _valid().to_parquet(liga1 / "releases" / release_id / "player_nationality.parquet", index=False)
    out = tmp_path / ".vercel-api"
    bva.build(out, **{**_paths(world), "liga1_dir": liga1})
    copied = {path.name for path in (out / "data" / "liga1" / "releases" / release_id).iterdir()}
    assert copied == {f"{table}.parquet" for table in (*TABLES, "player_nationality")} | {"manifest.json"}   # sin las de pretemporada: cada grupo va o no por su cuenta


def _photo_world(world: dict[str, Path], tmp_path: Path, rows: list[tuple] | None, files: tuple[str, ...]) -> tuple[dict, Path]:
    """Copia de las competiciones del mundo de juguete con la tabla `player_ids` dada (`None`: sin el archivo, como un release 1.6.0) y de las imágenes con esas fotos de jugador de más."""
    competitions = tmp_path / "competiciones"
    shutil.copytree(world["competitions"], competitions)
    release_id = json.loads((competitions / "current" / "manifest.json").read_text(encoding="utf-8"))["release_id"]
    folder = competitions / "releases" / release_id
    if rows is None:
        (folder / "player_ids.parquet").unlink()
    else:
        pd.DataFrame(rows, columns=list(COLUMN_TYPES["player_ids"])).astype(COLUMN_TYPES["player_ids"]).to_parquet(folder / "player_ids.parquet", index=False)
    images = tmp_path / "images"
    shutil.copytree(world["images"], images)
    for name in files:
        (images / "players" / name).write_bytes(PNG)
    return {**_paths(world), "competitions_dir": competitions, "images_dir": images}, folder


PHOTO_ROWS = [
    ("liga-2", 2025, "alfa-fc", "alfa1 jugador", 501, "alta"),      # alta y con archivo: viaja
    ("liga-2", 2025, "beta-fc", "beta1 jugador", 502, "media"),     # media: la API no la muestra, no hay por qué llevarla
    ("liga-2", 2025, "gamma-fc", "gamma1 jugador", 503, "alta"),    # alta pero sin archivo: nada que copiar
    ("liga-2", 2025, "alfa-fc", "alfa2 jugador", 504, "alta"),      # alta con dos archivos: viaja el que elige la API (el último por nombre)
]
PHOTO_FILES = ("501.jpg", "502.png", "504.png", "504.webp")


def test_the_competition_photos_with_high_confidence_travel_with_their_file_and_the_decoys_stay_out(world: dict[str, Path], tmp_path: Path) -> None:
    paths, _ = _photo_world(world, tmp_path, PHOTO_ROWS, PHOTO_FILES)
    out = tmp_path / ".vercel-api"

    report = bva.build(out, **paths)

    assert sorted(path.name for path in (out / "images" / "players").iterdir()) == ["11.png", "501.jpg", "504.webp"]   # 11 de Liga 1; 502 es media, 503 no tiene archivo, 504.png pierde ante 504.webp, 999 es señuelo
    assert report.photos == 3


def test_the_photos_that_travel_are_the_ones_the_deployed_api_gives(world: dict[str, Path], tmp_path: Path) -> None:
    """Con solo esas fotos en `images/players`, la API sirve la misma que sirve con la carpeta entera: la regla de desempate es una sola."""
    from gronestats.api.competitions_store import CompetitionRelease

    paths, folder = _photo_world(world, tmp_path, PHOTO_ROWS, PHOTO_FILES)
    out = tmp_path / ".vercel-api"
    bva.build(out, **paths)
    full = CompetitionRelease(folder, images_dir=paths["images_dir"])
    deployed = CompetitionRelease(next((out / "data" / "competiciones" / "releases").iterdir()), images_dir=out / "images")
    for club, key in (("alfa-fc", "alfa1 jugador"), ("beta-fc", "beta1 jugador"), ("gamma-fc", "gamma1 jugador"), ("alfa-fc", "alfa2 jugador")):
        assert deployed.photo_of("liga-2", 2025, club, key) == full.photo_of("liga-2", 2025, club, key), key
    assert deployed.photo_of("liga-2", 2025, "alfa-fc", "alfa2 jugador") == "/assets/players/504.webp" and deployed.photo_of("liga-2", 2025, "beta-fc", "beta1 jugador") is None


def test_all_images_also_carries_the_competition_photos(world: dict[str, Path], tmp_path: Path) -> None:
    paths, _ = _photo_world(world, tmp_path, PHOTO_ROWS, PHOTO_FILES)
    out = tmp_path / ".vercel-api"

    bva.build(out, **paths, all_images=True)

    assert sorted(path.name for path in (out / "images" / "players").iterdir()) == ["11.png", "501.jpg", "502.png", "504.png", "504.webp", "999.png"]   # la carpeta entera: nada se pierde


def test_a_release_without_the_player_ids_table_still_packs_and_carries_only_the_liga_1_photos(world: dict[str, Path], tmp_path: Path) -> None:
    paths, folder = _photo_world(world, tmp_path, None, PHOTO_FILES)
    assert not (folder / "player_ids.parquet").exists()
    out = tmp_path / ".vercel-api"

    report = bva.build(out, **paths)

    copied = {path.name for path in next((out / "data" / "competiciones" / "releases").iterdir()).iterdir()}
    assert copied == {f"{table}.parquet" for table in COMPETITION_TABLES if table not in OPTIONAL_COMPETITION_TABLES} | {"manifest.json"}   # no se inventa el archivo que el release no trae
    assert sorted(path.name for path in (out / "images" / "players").iterdir()) == ["11.png"] and report.photos == 1


def test_the_player_ids_table_travels_with_the_release_that_has_it(world: dict[str, Path], tmp_path: Path) -> None:
    paths, _ = _photo_world(world, tmp_path, PHOTO_ROWS, PHOTO_FILES)
    out = tmp_path / ".vercel-api"
    bva.build(out, **paths)
    copied = next((out / "data" / "competiciones" / "releases").iterdir()) / "player_ids.parquet"
    assert copied.is_file() and len(pd.read_parquet(copied)) == len(PHOTO_ROWS)


def test_plan_images_takes_only_high_confidence_rows_and_survives_a_folder_without_players(world: dict[str, Path], tmp_path: Path) -> None:
    """Una fila sin confianza `alta` no arrastra su archivo; una carpeta de imágenes sin `players/` tampoco rompe nada."""
    rows = [("liga-2", 2025, "alfa-fc", "alfa1 jugador", 501, "alta"), ("liga-2", 2025, "beta-fc", "beta1 jugador", 502, "baja")]
    paths, folder = _photo_world(world, tmp_path, rows, ("501.jpg", "502.png"))
    liga1 = bva.resolve_release(world["liga1"], None, "Liga 1")[1]

    plan = bva.plan_images(paths["images_dir"], liga1, folder, all_images=False)

    assert [path.name for path in plan["players"]] == ["11.png", "501.jpg"]
    shutil.rmtree(paths["images_dir"] / "players")
    assert bva.plan_images(paths["images_dir"], liga1, folder, all_images=False)["players"] == []


def test_all_images_copies_the_served_folders_whole(world: dict[str, Path], tmp_path: Path) -> None:
    out = tmp_path / "salida"

    bva.build(out, **_paths(world), all_images=True)

    assert sorted(path.name for path in (out / "images" / "players").iterdir()) == ["11.png", "999.png"]
    assert sorted(path.name for path in (out / "images" / "teams").iterdir()) == ["1.png", "77.png"]


def test_output_is_self_contained_and_has_no_repo_data_or_links(assembled) -> None:
    out, _ = assembled
    top = {path.name for path in out.iterdir()}

    assert top == {*bva.TEMPLATE_FILES, bva.MARKER, "gronestats", "data", "images"}
    assert not (out / "gronestats" / "data").exists()
    for forbidden in ("processing", "scrapers", "dashboard", "visualization", "scripts", "utils", "stats"):
        assert not (out / "gronestats" / forbidden).exists(), forbidden
    assert bva.find_links(out) == []   # ni symlinks ni junctions
    assert not list(out.rglob("__pycache__"))
    assert not [path for path in out.rglob("*") if path.is_dir() and path.name.lower() == "tests"]   # por eso un excludeFiles de carpetas tests/ no habría quitado nada
    assert sum(1 for _ in (out / "gronestats").rglob("*.py")) == assembled[1].modules


# ---------------------------------------------------------------------------------------------------------------------------------------------
# Presupuesto de tamaño
# ---------------------------------------------------------------------------------------------------------------------------------------------

# Tamaños descomprimidos de las ruedas Linux que midió por su cuenta el revisor (directorio central del zip, mismas ruedas manylinux cp312 x86_64), en MB.
REVIEWER_MB = {"scipy": 115.7, "pyarrow": 141.5, "numpy": 57.9, "pandas": 42.5, "duckdb": 57.4}
REVIEWER_TOTAL_MB = 426.9


def _report(output_mb: float, dependencies_mb: float | None) -> "bva.BuildReport":
    linux = None if dependencies_mb is None else bva.LinuxEstimate(rows=[("scipy", "1.16.1", int(dependencies_mb * 1e6))], total=int(dependencies_mb * 1e6))
    return bva.BuildReport(out=Path("salida"), liga1_release="a", competitions_release="b", modules=1, crests=0, photos=0, parts={}, total=int(output_mb * 1e6), linux=linux)


def test_part_sizes_add_up_to_the_total_and_the_budget_table_is_rendered(assembled) -> None:
    _, report = assembled

    assert abs(report.total - sum(report.parts.values())) < 2000   # lo que sobra es el archivo marcador
    linux = report.linux
    assert linux is not None and linux.stale == [] and linux.fallback == []   # la tabla cubre todo el cierre de requirements.txt, con las versiones fijadas
    text = bva.render_budget(report)
    for needle in ("Presupuesto de tamaño", "Dependencias instaladas en Linux", bva.LINUX_WHEEL_SOURCE, "scipy 1.16.1", "numpy 2.3.2", "Total estimado", "2026-12-15"):
        assert needle in text, needle
    assert "pyarrow" not in text and "tests/" not in text   # ni pyarrow (ya no se despliega) ni carpetas tests/ (ya no se habla de excluirlas)
    assert linux.total == sum(size for name, (_, size, _) in bva.LINUX_WHEEL_SIZES.items() if name != "pyarrow")   # lo que suma el ensamblador es el cierre de requirements.txt, sin pyarrow
    assert 285e6 < linux.total < 286e6


def test_linux_size_table_matches_the_pins_and_the_independent_measurement() -> None:
    pins = bva.requirement_pins(TEMPLATES / "requirements.txt")
    assert pins and all(bva.LINUX_WHEEL_SIZES[name][0] == version for name, version in pins.items())   # cada pin tiene su fila, de esa misma versión
    for name, expected_mb in REVIEWER_MB.items():
        assert abs(bva.LINUX_WHEEL_SIZES[name][1] / 1e6 - expected_mb) / expected_mb < 0.02, name   # dentro del 2 % de lo medido por el revisor
    total_mb = sum(size for _, size, _ in bva.LINUX_WHEEL_SIZES.values()) / 1e6
    assert abs(total_mb - REVIEWER_TOTAL_MB) / REVIEWER_TOTAL_MB < 0.02
    assert sum(bva.LINUX_WHEEL_SIZES[name][2] for name in ("scipy", "pyarrow", "numpy", "pandas")) / 1e6 == pytest.approx(51.2, abs=0.2)   # los .py que Vercel compila a .pyc


def test_a_stale_table_row_is_reported(tmp_path: Path) -> None:
    requirements = tmp_path / "requirements.txt"
    requirements.write_text((TEMPLATES / "requirements.txt").read_text(encoding="utf-8").replace("duckdb==0.10.2", "duckdb==0.10.3"), encoding="utf-8")

    estimate = bva.linux_estimate(requirements)

    assert estimate.stale == ["duckdb: la tabla es de la versión 0.10.2 y se pide 0.10.3"]


def test_budget_status_has_three_levels_and_uses_only_the_output_when_dependencies_are_unknown() -> None:
    report = _report(42.4, 426.8)   # 469.2 MB: lo que da el despliegue real

    assert bva.budget_status(report) == "warning"
    assert bva.budget_status(report, 450) == "over"
    assert bva.budget_status(report, 600) == "ok"   # el 80 % de 600 es 480
    assert bva.budget_status(_report(10, 380)) == "ok"   # 390 MB, por debajo de 400
    assert bva.budget_status(_report(10, 391)) == "warning"   # 401 MB
    assert bva.budget_status(_report(10, None)) == "ok" and bva.budget_status(_report(600, None)) == "over"


def test_render_budget_warns_above_400_mb_and_errors_above_the_limit() -> None:
    warning = bva.render_budget(_report(42.4, 426.8))
    over = bva.render_budget(_report(42.4, 426.8), 450)
    quiet = bva.render_budget(_report(10, 300))

    assert "ADVERTENCIA" in warning and "400 MB" in warning and "ERROR" not in warning
    assert "ERROR" in over and "450 MB" in over and "ADVERTENCIA" not in over
    assert "ADVERTENCIA" not in quiet and "ERROR" not in quiet
    assert "225 MiB" in warning and "225 MiB" in quiet   # 310 MB también pasa de 225 MiB (236 MB)
    assert "225 MiB" not in bva.render_budget(_report(10, 100))


@pytest.mark.skipif(sys.platform != "win32", reason="las junctions son de Windows")
def test_a_junction_is_detected_as_a_link(tmp_path: Path) -> None:
    target = tmp_path / "destino"
    target.mkdir()
    link = tmp_path / "enlace"
    created = subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)], capture_output=True, text=True)
    if created.returncode != 0:
        pytest.skip(f"no se pudo crear la junction: {created.stderr or created.stdout}")

    assert bva.is_link_like(link) and not bva.is_link_like(target)
    assert bva.find_links(tmp_path) == [link]
    bva._remove(link)
    assert not link.exists() and target.exists()   # se quita el enlace, no su destino


# ---------------------------------------------------------------------------------------------------------------------------------------------
# Elección de release, idempotencia y errores
# ---------------------------------------------------------------------------------------------------------------------------------------------


def _clone_bundle(source: Path, target: Path) -> Path:
    shutil.copytree(source, target)
    return target


def test_only_the_chosen_release_is_copied(world: dict[str, Path], tmp_path: Path) -> None:
    liga1 = _clone_bundle(world["liga1"], tmp_path / "web")
    current_id = json.loads((liga1 / "current" / "manifest.json").read_text(encoding="utf-8"))["release_id"]
    older_id = "20250101_000000"
    shutil.copytree(liga1 / "releases" / current_id, liga1 / "releases" / older_id)
    manifest = json.loads((liga1 / "releases" / older_id / "manifest.json").read_text(encoding="utf-8"))
    manifest["release_id"] = older_id
    (liga1 / "releases" / older_id / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    paths = {**_paths(world), "liga1_dir": liga1}

    default_out, chosen_out = tmp_path / "por-defecto", tmp_path / "elegido"
    bva.build(default_out, **paths)
    bva.build(chosen_out, **paths, liga1_release=older_id)

    assert [p.name for p in (default_out / "data" / "liga1" / "releases").iterdir()] == [current_id]
    assert [p.name for p in (chosen_out / "data" / "liga1" / "releases").iterdir()] == [older_id]
    assert json.loads((chosen_out / "data" / "liga1" / "current" / "manifest.json").read_text(encoding="utf-8"))["release_id"] == older_id


def test_rebuilding_is_idempotent_removes_leftovers_and_keeps_the_vercel_link(world: dict[str, Path], tmp_path: Path) -> None:
    out = tmp_path / ".vercel-api"
    (out / ".vercel").mkdir(parents=True)
    (out / ".vercel" / "project.json").write_text('{"projectId": "prj_x"}', encoding="utf-8")
    bva.build(out, **_paths(world))
    first = _tree(out)
    (out / "sobra.txt").write_text("de una ejecución anterior", encoding="utf-8")
    (out / "data" / "liga1" / "releases" / "viejo").mkdir()
    (out / "data" / "liga1" / "releases" / "viejo" / "x.parquet").write_bytes(b"x")

    bva.build(out, **_paths(world))

    assert _tree(out) == first   # mismos archivos y tamaños que la primera vez, con el enlace incluido
    assert (out / ".vercel" / "project.json").read_text(encoding="utf-8") == '{"projectId": "prj_x"}'   # el enlace con el proyecto de Vercel sobrevive
    assert not (out / "sobra.txt").exists() and not (out / "data" / "liga1" / "releases" / "viejo").exists()


def test_a_failed_validation_leaves_the_previous_output_untouched(assembled, world: dict[str, Path], tmp_path: Path) -> None:
    out = tmp_path / "salida"
    shutil.copytree(assembled[0], out)
    before = _tree(out)

    with pytest.raises(bva.BuildError, match="nope"):
        bva.build(out, **_paths(world), liga1_release="nope")

    assert _tree(out) == before


def test_errors_say_what_is_missing(world: dict[str, Path], tmp_path: Path) -> None:
    out = tmp_path / "salida"
    paths = _paths(world)

    with pytest.raises(bva.BuildError, match="Liga 1.*no existe la carpeta"):
        bva.build(out, **{**paths, "liga1_dir": tmp_path / "no-hay"})
    empty = tmp_path / "vacio"
    empty.mkdir()
    with pytest.raises(bva.BuildError, match=r"current[/\\]manifest\.json"):
        bva.build(out, **{**paths, "competitions_dir": empty})
    with pytest.raises(bva.BuildError, match="Partidos programados"):
        bva.build(out, **{**paths, "fixtures": tmp_path / "no-hay.parquet"})
    with pytest.raises(bva.BuildError, match="Imágenes"):
        bva.build(out, **{**paths, "images_dir": tmp_path / "sin-imagenes"})
    assert not out.exists()   # ninguno de los errores dejó una salida a medias


def test_a_release_that_breaks_the_schema_is_rejected_with_the_table_name(world: dict[str, Path], tmp_path: Path) -> None:
    liga1 = _clone_bundle(world["liga1"], tmp_path / "web")
    current_id = json.loads((liga1 / "current" / "manifest.json").read_text(encoding="utf-8"))["release_id"]
    (liga1 / "releases" / current_id / "matches.parquet").unlink()

    with pytest.raises(bva.BuildError, match="matches: falta la tabla"):
        bva.build(tmp_path / "salida", **{**_paths(world), "liga1_dir": liga1})


def test_a_draft_competitions_release_is_rejected(world: dict[str, Path], tmp_path: Path) -> None:
    competitions = _clone_bundle(world["competitions"], tmp_path / "competiciones")
    for manifest_path in competitions.rglob("manifest.json"):
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["draft"] = True
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

    with pytest.raises(bva.BuildError, match="borrador"):
        bva.build(tmp_path / "salida", **{**_paths(world), "competitions_dir": competitions})


def test_it_refuses_to_wipe_a_folder_that_is_not_its_own_output(world: dict[str, Path], tmp_path: Path) -> None:
    foreign = tmp_path / "ajena"
    foreign.mkdir()
    (foreign / "mis-apuntes.txt").write_text("importante", encoding="utf-8")

    with pytest.raises(bva.BuildError, match="no es una salida de este script"):
        bva.build(foreign, **_paths(world))
    with pytest.raises(bva.BuildError, match="contiene al repo"):
        bva.build(REPO, **_paths(world))
    with pytest.raises(bva.BuildError, match="dentro de una carpeta del proyecto"):
        bva.build(REPO / "gronestats" / "salida-de-prueba", **_paths(world))
    assert (foreign / "mis-apuntes.txt").read_text(encoding="utf-8") == "importante"
    assert not (REPO / "gronestats" / "salida-de-prueba").exists()


# ---------------------------------------------------------------------------------------------------------------------------------------------
# Plantillas
# ---------------------------------------------------------------------------------------------------------------------------------------------


def test_app_template_sets_the_four_variables_relative_to_file_and_exposes_app() -> None:
    tree = ast.parse((TEMPLATES / "app.py").read_text(encoding="utf-8"))
    set_names = [
        node.value.args[0].value
        for node in ast.walk(tree)
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call) and ast.unparse(node.value.func) == "os.environ.setdefault"
    ]
    assert set_names == list(bva.ENV_VARS)
    top_level_assignments = {target.id: ast.unparse(node.value) for node in tree.body if isinstance(node, ast.Assign) for target in node.targets if isinstance(target, ast.Name)}
    assert top_level_assignments["app"] == "create_app()"   # ``app`` de nivel superior, lo que busca Vercel
    assert top_level_assignments["ROOT"] == "Path(__file__).resolve().parent"   # las rutas salen de este archivo, no del cwd ni de variables del panel
    calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call) and ast.unparse(node.func) == "os.environ.setdefault"]
    assert len(calls) == 4 and all("ROOT" in ast.unparse(call.args[1]) for call in calls)
    removes_reload = [node for node in tree.body if isinstance(node, ast.Assign) and ast.unparse(node.targets[0]) == "app.router.routes[:]" and "/internal/reload" in ast.unparse(node.value)]
    assert len(removes_reload) == 1 and tree.body.index(removes_reload[0]) > tree.body.index(next(node for node in tree.body if isinstance(node, ast.Assign) and ast.unparse(node.targets[0]) == "app"))


def test_vercel_json_sets_a_duration_and_does_not_override_the_api_cache_headers() -> None:
    config = json.loads((TEMPLATES / "vercel.json").read_text(encoding="utf-8"))

    function = config["functions"]["app.py"]
    assert 10 <= function["maxDuration"] <= 300
    assert "excludeFiles" not in function   # no filtra las dependencias (solo el glob del proyecto) y la salida no tiene carpetas tests/
    assert set(function) == {"maxDuration"}
    assert "headers" not in config   # el ETag y el Cache-Control los pone la API; vercel.json no los pisa


def test_python_version_and_pins_are_coherent_with_ci_and_with_the_wheels_checked_on_pypi() -> None:
    assert (TEMPLATES / ".python-version").read_text(encoding="utf-8").strip() == "3.12"   # duckdb 0.10.2 no tiene rueda cp313; Vercel no ofrece 3.11
    pins = dict(re.findall(r"^([A-Za-z0-9_.\-]+)==([^\s#]+)", (TEMPLATES / "requirements.txt").read_text(encoding="utf-8"), flags=re.M))
    ci = dict(re.findall(r"^([A-Za-z0-9_.\-]+)==([^\s#]+)", (REPO / "requirements-ci.txt").read_text(encoding="utf-8"), flags=re.M))
    shared = {name: (pins[name], ci[name]) for name in pins if name in ci}

    assert {"duckdb", "pandas", "numpy", "scipy", "fastapi"} <= set(shared)
    assert "pyarrow" not in pins and "pyarrow" not in bva.requirement_names(TEMPLATES / "requirements.txt")   # la API ya no lo necesita (quitado el 2026-12-15)
    assert all(deploy == tested for deploy, tested in shared.values()), shared   # lo desplegado es lo que prueba la CI


# ---------------------------------------------------------------------------------------------------------------------------------------------
# Prueba de humo sobre la salida ensamblada
# ---------------------------------------------------------------------------------------------------------------------------------------------


def test_smoke_passes_on_the_assembled_directory(assembled) -> None:
    out, _ = assembled

    result = bva.smoke(out)

    assert result.ok, result.render()
    names = [item["name"] for item in result.checks]
    assert any("status" in name for name in names) and any("tabla de liga" in name for name in names) and any("detalle de un partido" in name for name in names)
    assert any("imagen" in name for name in names) and any("competiciones" in name for name in names) and sum("304" in name for name in names) == 2
    assert any("movimientos de clubes" in name for name in names)   # club_movements.py y las tablas club_seasons / club_movements viajan en el despliegue
    reload_check = next(item for item in result.checks if "internal/reload" in item["name"])
    assert reload_check["ok"] and reload_check["detail"] in ("POST /internal/reload -> 404", "POST /internal/reload -> 405")
    blocked_check = next(item for item in result.checks if "bloqueados" in item["name"])
    assert blocked_check["ok"] and "pyarrow" in blocked_check["name"]   # pyarrow bloqueado en el subproceso y nunca cargado
    assert result.modules >= 20   # los módulos de gronestats cargados al arrancar (el primer check comprueba que todos salen de la salida)
    assert not list(out.rglob("__pycache__"))   # la prueba no ensucia lo que se sube


def test_the_reload_route_exists_in_the_api_but_not_in_the_deployed_app(assembled, tmp_path: Path) -> None:
    from gronestats.api.app import create_app

    paths = {getattr(route, "path", None) for route in create_app(bundle_dir=assembled[0] / "data" / "liga1", images_dir=assembled[0] / "images", competitions_dir=assembled[0] / "data" / "competiciones").routes}
    assert "/internal/reload" in paths   # la ruta es de la API: lo que la quita es app.py, sin tocar gronestats/api/app.py

    broken = tmp_path / "con-recarga"
    shutil.copytree(assembled[0], broken)
    template = (broken / "app.py").read_text(encoding="utf-8")
    kept = [line for line in template.splitlines() if not line.startswith("app.router.routes[:]")]
    assert len(kept) == len(template.splitlines()) - 1
    (broken / "app.py").write_text("\n".join(kept) + "\n", encoding="utf-8")

    result = bva.smoke(broken)   # sin la línea, TestClient (que llega como «testclient», una IP local para la API) recargaría el release: 200 o 409

    assert not result.ok
    assert [item["name"] for item in result.checks if not item["ok"]] == ["POST /internal/reload no existe (404/405)"]


def test_smoke_fails_when_the_closure_missed_a_module_loaded_at_startup(assembled, tmp_path: Path) -> None:
    broken = tmp_path / "rota"
    shutil.copytree(assembled[0], broken)
    (broken / "gronestats" / "analysis" / "team_tables.py").unlink()   # app.py lo importa al arrancar

    result = bva.smoke(broken)

    assert not result.ok
    assert result.error and "team_tables" in result.error


def test_smoke_fails_when_a_module_imported_inside_a_function_is_missing(assembled, tmp_path: Path) -> None:
    broken = tmp_path / "rota"
    shutil.copytree(assembled[0], broken)
    (broken / "gronestats" / "analysis" / "season_compare.py").unlink()   # solo lo importa queries.team_compare_seasons al atender la petición

    result = bva.smoke(broken)

    assert not result.ok
    failed = [item for item in result.checks if not item["ok"]]
    assert [item["name"] for item in failed] == ["import dentro de funcion (compare-seasons)"] and "season_compare" in failed[0]["detail"]


def test_smoke_blocks_pyarrow_at_startup(assembled, tmp_path: Path) -> None:
    broken = tmp_path / "con-pyarrow"
    shutil.copytree(assembled[0], broken)
    with (broken / "gronestats" / "api" / "store.py").open("ab") as handle:   # un módulo que se carga al arrancar
        handle.write(b"\nimport pyarrow.parquet as pq\n")

    result = bva.smoke(broken)

    assert not result.ok
    assert result.error and "pyarrow" in result.error and "bloqueado" in result.error   # falla en el import de la aplicación, con el motivo


def test_smoke_blocks_pyarrow_when_it_is_imported_later(assembled, tmp_path: Path) -> None:
    broken = tmp_path / "con-pyarrow-perezoso"
    shutil.copytree(assembled[0], broken)
    with (broken / "gronestats" / "analysis" / "season_compare.py").open("ab") as handle:   # solo se carga al atender compare-seasons
        handle.write(b"\nimport pyarrow\n")

    result = bva.smoke(broken)

    assert not result.ok
    failed = [item for item in result.checks if not item["ok"]]
    assert [item["name"] for item in failed] == ["import dentro de funcion (compare-seasons)"] and "pyarrow" in failed[0]["detail"]


def test_smoke_does_not_fall_back_to_the_repo_through_pythonpath(assembled, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    broken = tmp_path / "rota"
    shutil.copytree(assembled[0], broken)
    (broken / "gronestats" / "analysis" / "team_tables.py").unlink()
    monkeypatch.setenv("PYTHONPATH", str(REPO))   # si se colara, el módulo faltante se encontraría en el repo y la prueba daría OK

    result = bva.smoke(broken)

    assert not result.ok and result.error and "team_tables" in result.error
    assert str(REPO) not in result.sys_path


def test_smoke_needs_an_assembled_output(tmp_path: Path) -> None:
    with pytest.raises(bva.BuildError, match="app.py"):
        bva.smoke(tmp_path)


# ---------------------------------------------------------------------------------------------------------------------------------------------
# Línea de comandos
# ---------------------------------------------------------------------------------------------------------------------------------------------


def test_cli_builds_and_reports_the_budget(world: dict[str, Path], tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code = bva.main([
        "--out", str(tmp_path / "salida"), "--liga1-dir", str(world["liga1"]), "--competitions-dir", str(world["competitions"]), "--fixtures", str(world["fixtures"]), "--images-dir", str(world["images"]),
    ])

    captured = capsys.readouterr()
    assert code == 0   # sin pyarrow las dependencias de Linux suman ≈285 MB: con la salida de juguete, ≈286 MB, por debajo del 80 % de 500
    assert "Listo:" in captured.out and "Presupuesto de tamaño" in captured.out and "Total estimado" in captured.out and "Dependencias instaladas en Linux" in captured.out
    assert "ADVERTENCIA" not in captured.out and "ERROR" not in captured.out + captured.err


def test_cli_warns_between_80_percent_and_the_limit_and_exits_with_3_above_it(world: dict[str, Path], tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    common = ["--liga1-dir", str(world["liga1"]), "--competitions-dir", str(world["competitions"]), "--fixtures", str(world["fixtures"]), "--images-dir", str(world["images"])]

    over = bva.main(["--out", str(tmp_path / "estrecho"), *common, "--budget-mb", "100"])   # ≈286 MB > 100 MB
    captured = capsys.readouterr()
    assert over == 3 and "supera" in captured.err and "ERROR" in captured.out
    assert (tmp_path / "estrecho" / "app.py").is_file()   # la salida se arma igual; solo cambia el código de salida

    warned = bva.main(["--out", str(tmp_path / "justo"), *common, "--budget-mb", "340"])   # el 80 % de 340 son 272 MB < ≈286 MB ≤ 340 MB
    captured = capsys.readouterr()
    assert warned == 0 and "ADVERTENCIA" in captured.out and "272 MB" in captured.out and "ERROR" not in captured.out + captured.err

    wide = bva.main(["--out", str(tmp_path / "ancho"), *common, "--budget-mb", "1000"])
    captured = capsys.readouterr()
    assert wide == 0 and "ADVERTENCIA" not in captured.out and "ERROR" not in captured.out + captured.err


def test_smoke_only_exits_with_2_when_the_assembled_output_is_broken(assembled, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    out = tmp_path / "rota"
    shutil.copytree(assembled[0], out)
    (out / "gronestats" / "analysis" / "team_tables.py").unlink()

    assert bva.main(["--out", str(out), "--smoke-only"]) == 2
    assert "falló" in capsys.readouterr().err


def test_cli_returns_1_with_a_clear_message_when_the_release_does_not_exist(world: dict[str, Path], tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code = bva.main([
        "--out", str(tmp_path / "salida"), "--liga1-dir", str(world["liga1"]), "--competitions-dir", str(world["competitions"]), "--fixtures", str(world["fixtures"]), "--images-dir", str(world["images"]),
        "--competitions-release", "19990101_000000",
    ])

    assert code == 1
    assert "19990101_000000" in capsys.readouterr().err
    assert not (tmp_path / "salida").exists()


def test_the_script_runs_from_the_command_line_with_help() -> None:
    process = subprocess.run([sys.executable, str(SCRIPT), "--help"], capture_output=True, text=True, encoding="utf-8", cwd=REPO, env={k: v for k, v in os.environ.items() if k != "PYTHONPATH"})

    assert process.returncode == 0, process.stderr[-400:]
    text = " ".join(process.stdout.split())   # argparse parte las líneas largas
    assert "--smoke" in text and "--liga1-release" in text and "--budget-mb" in text and "80 % del límite" in text
