"""Arma el directorio de despliegue de la API de GroneStats para Vercel (``.vercel-api/``) y lo prueba.

Un comando, desde la raíz del repo:

    py -3.11 scripts/build_vercel_api.py --out .vercel-api --smoke

Qué deja en la salida (autocontenida: nada se lee fuera de ella):

    app.py, vercel.json, requirements.txt, .python-version, .vercelignore   plantillas de ``deploy/vercel-api/``
    gronestats/                  solo los módulos que importa ``gronestats.api.app`` (cierre de imports calculado leyendo el código, incluidos los imports dentro de funciones)
    data/liga1/                  ``current/manifest.json`` + ``releases/<id>/`` (solo el release elegido; carpetas reales, sin enlaces)
    data/competiciones/          lo mismo para Liga 2 y Liga 3
    data/upcoming/               fixtures.parquet (+ fixtures_espn.parquet y manual.csv si existen)
    images/players, images/teams solo las fotos y los escudos que citan los releases elegidos (``--all-images`` copia las carpetas enteras); de competiciones, las fotos de ``player_ids`` con confianza ``alta``

Es idempotente: borra y recrea la salida, salvo ``.vercel/`` (el enlace del proyecto de Vercel, para no volver a enlazar cada jornada). Valida antes de borrar:
si el release no existe o no cumple el esquema, la salida anterior queda intacta.

Con ``--smoke`` (o ``--smoke-only`` sobre una salida ya armada) importa ``app`` en un subproceso con ``cwd`` en la salida y sin la raíz del repo en ``sys.path``
y recorre la API con TestClient: si el cierre de imports omitió un módulo, falla. En ese subproceso ``pyarrow`` está bloqueado (``SMOKE_BLOCKED``): el despliegue no lo
instala, así que un ``import pyarrow`` que se cuele en el cierre también falla.

Tamaño: imprime el de la salida más el de las dependencias en Linux (tabla ``LINUX_WHEEL_SIZES``, leída de PyPI). Avisa al pasar del 80 % del límite (``--budget-mb``,
500 por omisión).

Códigos de salida: 0 bien; 1 falta algo o no cumple el esquema; 2 la prueba de humo falló; 3 el tamaño estimado pasa del límite.
"""

from __future__ import annotations

import argparse
import ast
import json
import os
import re
import shutil
import stat
import subprocess
import sys
from dataclasses import dataclass, field
from importlib import metadata
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:   # el script vive en scripts/: el paquete gronestats está un nivel arriba
    sys.path.insert(0, str(REPO))

TEMPLATE_DIR = REPO / "deploy" / "vercel-api"
TEMPLATE_FILES = ("app.py", "vercel.json", "requirements.txt", ".python-version", ".vercelignore")
ENTRY_MODULE = "gronestats.api.app"
MARKER = ".gronestats-vercel-api"
KEEP = (".vercel",)   # lo que crea ``vercel link`` dentro de la salida: sobrevive a cada reconstrucción
LIMIT_MB = 500   # límite de Vercel para una función Python, descomprimido (documentación de Vercel); --budget-mb lo cambia
WARN_FRACTION = 0.8   # la advertencia salta al 80 % del límite (400 MB con 500)
LARGE_FUNCTIONS_MIB = 225   # por encima, según el revisor que leyó el código del builder, el despliegue pasa a «funciones grandes» (beta); no verificado, ver docs §5
EXIT_BUILD_ERROR, EXIT_SMOKE_FAILED, EXIT_OVER_BUDGET = 1, 2, 3
DEFAULT_LIGA1 = REPO / "gronestats" / "data" / "Liga 1 Peru" / "web"
DEFAULT_COMPETITIONS = REPO / "gronestats" / "data" / "competiciones" / "web"
DEFAULT_FIXTURES = REPO / "gronestats" / "data" / "upcoming" / "fixtures.parquet"
DEFAULT_IMAGES = REPO / "gronestats" / "images"
SERVED_IMAGE_FOLDERS = ("players", "teams")   # lo único que monta la API en /assets
ENV_VARS = ("GRONESTATS_WEB_BUNDLE", "GRONESTATS_COMPETITIONS_BUNDLE", "GRONESTATS_UPCOMING_FIXTURES", "GRONESTATS_IMAGES_DIR")
SMOKE_BLOCKED = ("pyarrow",)   # lo que el despliegue no instala: la prueba de humo lo bloquea para que una dependencia que se cuele falle aquí y no en Vercel

# Tamaño INSTALADO en Linux de las dependencias que pide deploy/vercel-api/requirements.txt: la suma de los tamaños descomprimidos de los archivos de cada rueda
# (manylinux cp312 x86_64, o py3-none-any si es de Python puro), leída del directorio central del zip. Fuente: PyPI, metadatos y directorio central de cada rueda; leído el
# 2026-12-15. Formato: nombre -> (versión, bytes descomprimidos, bytes de archivos .py). Al cambiar un pin hay que releer esa fila (un test avisa si no coinciden).
LINUX_WHEEL_SOURCE = "PyPI, ruedas manylinux cp312 x86_64 (o py3-none-any), suma de tamaños descomprimidos del directorio central del zip; leído el 2026-12-15"
LINUX_WHEEL_SIZES: dict[str, tuple[str, int, int]] = {
    "scipy": ("1.16.1", 115727478, 19903567),
    "pyarrow": ("21.0.0", 141484039, 2550735),   # ya no se despliega (la API lee los parquet con DuckDB); la fila queda para contrastar con el revisor y por si vuelve
    "numpy": ("2.3.2", 57907757, 8242713),
    "pandas": ("2.3.1", 42463221, 20502076),
    "duckdb": ("0.10.2", 57377598, 237465),
    "pydantic-core": ("2.50.5", 5403863, 181751),
    "pydantic": ("2.14.4", 1990898, 1836273),
    "fastapi": ("0.165.0", 944707, 878393),
    "starlette": ("1.10.0", 275681, 264127),
    "anyio": ("4.3.0", 327997, 318696),
    "pytz": ("2024.1", 1002279, 69917),
    "python-dateutil": ("2.8.2", 458995, 271330),
    "tzdata": ("2024.1", 578886, 252),
    "idna": ("3.4", 282669, 270310),
    "opentelemetry-api": ("1.45.2", 196771, 179069),
    "typing-extensions": ("4.16.0", 182767, 165012),
    "typing-inspection": ("0.4.5", 55266, 41116),
    "six": ("1.16.0", 37959, 34549),
    "annotated-types": ("0.8.0", 36347, 19583),
    "sniffio": ("1.3.0", 22661, 5352),
    "annotated-doc": ("0.0.7", 9448, 1127),
}


class BuildError(RuntimeError):
    """Algo falta o no cumple el contrato: el mensaje dice qué y qué hacer."""


# ----------------------------------------------------------------------------------------------------------------------------------------------
# Enlaces (symlinks y junctions): Vercel no los garantiza, así que la salida no puede tener ninguno
# ----------------------------------------------------------------------------------------------------------------------------------------------


def is_link_like(path: Path) -> bool:
    """Enlace simbólico o junction (en Windows aparece como punto de reanálisis)."""
    if path.is_symlink():
        return True
    return bool(getattr(os.lstat(path), "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400))


def find_links(root: Path) -> list[Path]:
    found: list[Path] = []
    for folder, directories, files in os.walk(root):
        for name in [*directories, *files]:
            path = Path(folder) / name
            if is_link_like(path):
                found.append(path)
    return found


def _remove(path: Path) -> None:
    """Borra un archivo, enlace o carpeta; un enlace se quita sin entrar en su destino."""
    if is_link_like(path):
        try:
            path.unlink()
        except (PermissionError, IsADirectoryError, OSError):
            os.rmdir(path)
        return
    if path.is_dir():
        def _writable(function, target, _exc):   # un archivo de solo lectura (Windows) se vuelve escribible y se reintenta
            os.chmod(target, stat.S_IWRITE)
            function(target)

        shutil.rmtree(path, onerror=_writable)
    else:
        os.chmod(path, stat.S_IWRITE)
        path.unlink()


# ----------------------------------------------------------------------------------------------------------------------------------------------
# Cierre de imports
# ----------------------------------------------------------------------------------------------------------------------------------------------


def module_path(repo: Path, name: str) -> Path | None:
    """El archivo de un módulo del proyecto (``a/b.py`` o ``a/b/__init__.py``); la carpeta si es un paquete sin ``__init__.py``; ``None`` si no existe."""
    base = repo.joinpath(*name.split("."))
    if base.with_suffix(".py").is_file():
        return base.with_suffix(".py")
    if (base / "__init__.py").is_file():
        return base / "__init__.py"
    if base.is_dir():
        return base
    return None


def _imports(path: Path, module: str, root_package: str) -> tuple[set[str], set[str]]:
    """(módulos del proyecto, paquetes de terceros) que nombra el archivo, en cualquier parte: dentro de funciones, de ``try`` o de ``if TYPE_CHECKING`` también."""
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    package = module if path.name == "__init__.py" else module.rpartition(".")[0]
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                parts = package.split(".") if package else []
                base = ".".join(parts[: max(len(parts) - (node.level - 1), 0)])
                target = ".".join(part for part in (base, node.module) if part)
            else:
                target = node.module or ""
            if target:
                names.add(target)
                names.update(f"{target}.{alias.name}" for alias in node.names)   # ``from paquete import submódulo`` importa el submódulo
    project = {name for name in names if name == root_package or name.startswith(root_package + ".")}
    outside = {name.split(".")[0] for name in names - project if name}
    return project, {name for name in outside if name not in sys.stdlib_module_names}


def import_closure(repo: Path = REPO, entry: str = ENTRY_MODULE) -> tuple[dict[str, Path], dict[str, set[str]]]:
    """Todos los módulos del proyecto que puede cargar ``entry`` y los paquetes de terceros que nombran.

    Se lee el código (AST) en vez de importar y mirar ``sys.modules``: así entran también los imports que solo se ejecutan dentro de una función
    (por ejemplo ``queries.team_compare_seasons`` importa ``season_compare`` al atender la petición, no al arrancar). Es un conjunto de más, nunca de menos."""
    root_package = entry.split(".")[0]
    if module_path(repo, entry) is None:
        raise BuildError(f"no encuentro el módulo de entrada {entry} en {repo}")
    modules: dict[str, Path] = {}
    third: dict[str, set[str]] = {}
    pending = [entry]
    while pending:
        name = pending.pop()
        if name in modules:
            continue
        path = module_path(repo, name)
        if path is None:   # un atributo (``from pkg.mod import NOMBRE``), no un módulo
            continue
        modules[name] = path
        parts = name.split(".")
        pending.extend(".".join(parts[:i]) for i in range(1, len(parts)))   # importar a.b.c carga antes a y a.b
        if path.is_dir():
            continue
        project, outside = _imports(path, name, root_package)
        pending.extend(project)
        for package in outside:
            third.setdefault(package, set()).add(name)
    return modules, third


# ----------------------------------------------------------------------------------------------------------------------------------------------
# Dependencias: cobertura de requirements.txt y tamaño instalado
# ----------------------------------------------------------------------------------------------------------------------------------------------


def _norm(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def requirement_names(path: Path) -> list[str]:
    names = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].strip()
        match = re.match(r"[A-Za-z0-9][A-Za-z0-9_.\-]*", line)
        if match:
            names.append(_norm(match.group(0)))
    return names


def _requires(dist: metadata.Distribution) -> list[str]:
    """Dependencias directas que se instalan por defecto (sin extras; con el marcador de entorno evaluado si ``packaging`` está)."""
    try:
        from packaging.requirements import InvalidRequirement, Requirement
    except ImportError:   # sin packaging: se descartan solo los extras
        Requirement = InvalidRequirement = None  # type: ignore[assignment,misc]
    names = []
    for text in dist.requires or []:
        if Requirement is None:
            if "extra ==" not in text:
                names.append(_norm(re.match(r"[A-Za-z0-9][A-Za-z0-9_.\-]*", text).group(0)))   # type: ignore[union-attr]
            continue
        try:
            requirement = Requirement(text)
        except InvalidRequirement:   # metadatos antiguos mal formados: se ignora esa linea
            continue
        if requirement.marker is None or requirement.marker.evaluate({"extra": ""}):
            names.append(_norm(requirement.name))
    return names


def dependency_closure(names: list[str]) -> tuple[dict[str, metadata.Distribution], list[str]]:
    """Las distribuciones instaladas aquí que cubren ``names`` y sus dependencias; y las que no están instaladas."""
    found: dict[str, metadata.Distribution] = {}
    missing: list[str] = []
    pending = list(names)
    while pending:
        name = _norm(pending.pop())
        if name in found or name in missing:
            continue
        try:
            dist = metadata.distribution(name)
        except metadata.PackageNotFoundError:
            missing.append(name)
            continue
        found[name] = dist
        pending.extend(_requires(dist))
    return found, missing


def check_dependencies(third_party: dict[str, set[str]], requirements: Path) -> None:
    """Falla si el código importa un paquete de terceros que ``requirements.txt`` (con sus dependencias) no trae: en Vercel sería un ImportError al arrancar."""
    covered, _ = dependency_closure(requirement_names(requirements))
    owners = metadata.packages_distributions()
    problems = []
    for package, modules in sorted(third_party.items()):
        providers = {_norm(name) for name in owners.get(package, [])}
        if providers & set(covered):
            continue
        who = ", ".join(sorted(modules)[:3])
        problems.append(f"'{package}' (lo importan {who}) no lo trae {requirements.name}" + ("" if providers else " y no está instalado aquí"))
    if problems:
        raise BuildError("faltan dependencias en el requirements.txt de despliegue: " + "; ".join(problems))


@dataclass
class LinuxEstimate:
    """Tamaño de las dependencias en Linux según ``LINUX_WHEEL_SIZES``. ``fallback`` son paquetes que la tabla no trae: de esos solo se conoce lo instalado en este PC (Windows)."""

    rows: list[tuple[str, str, int]] = field(default_factory=list)   # (nombre, versión de la tabla, bytes), de mayor a menor
    total: int = 0
    py_bytes: int = 0   # bytes de archivos .py de esas filas: Vercel los compila a .pyc y los incluye si caben (documentación)
    stale: list[str] = field(default_factory=list)   # filas cuya versión no es la que pide requirements.txt (o la instalada, si no está fijada)
    fallback: list[str] = field(default_factory=list)
    fallback_bytes: int = 0


def requirement_pins(path: Path) -> dict[str, str]:
    """``nombre -> versión`` de las líneas ``nombre==versión`` de un requirements.txt."""
    pins = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        match = re.match(r"\s*([A-Za-z0-9][A-Za-z0-9_.\-]*)\s*==\s*([^\s#;]+)", line)
        if match:
            pins[_norm(match.group(1))] = match.group(2)
    return pins


def _installed_bytes(dist: metadata.Distribution) -> int:
    total = 0
    for file in dist.files or []:
        path = Path(dist.locate_file(file))
        if path.suffix != ".pyc" and "__pycache__" not in path.parts and path.is_file():
            total += path.stat().st_size
    return total


def linux_estimate(requirements: Path) -> LinuxEstimate:
    """Suma, para el cierre de ``requirements.txt``, los tamaños de ``LINUX_WHEEL_SIZES`` (la fuente y la fecha están en ``LINUX_WHEEL_SOURCE``).

    El cierre sale de los metadatos instalados aquí; lo que la tabla no trae se mide en este PC y se marca en ``fallback``."""
    found, missing = dependency_closure(requirement_names(requirements))
    pins = requirement_pins(requirements)
    result = LinuxEstimate(fallback=list(missing))
    for name, dist in found.items():
        entry = LINUX_WHEEL_SIZES.get(name)
        if entry is None:
            size = _installed_bytes(dist)
            result.fallback.append(name)
            result.fallback_bytes += size
            result.total += size
            continue
        version, size, py_bytes = entry
        wanted = pins.get(name, dist.version)   # lo no fijado se instalará en su última versión: aquí solo se conoce la instalada
        if version != wanted:
            result.stale.append(f"{name}: la tabla es de la versión {version} y se pide {wanted}")
        result.rows.append((name, version, size))
        result.total += size
        result.py_bytes += py_bytes
    result.rows.sort(key=lambda row: -row[2])
    return result


def estimated_total(report: "BuildReport") -> int | None:
    """Salida + dependencias en Linux, en bytes; ``None`` si no se pudieron estimar las dependencias."""
    return None if report.linux is None else report.total + report.linux.total


# ----------------------------------------------------------------------------------------------------------------------------------------------
# Releases
# ----------------------------------------------------------------------------------------------------------------------------------------------


def resolve_release(bundle_dir: Path, release_id: str | None, what: str) -> tuple[str, Path]:
    """(id, carpeta) del release a publicar: el pedido, o el que apunta ``current/manifest.json``. Como la API, acepta también la carpeta de un release suelto."""
    bundle_dir = Path(bundle_dir)
    if not bundle_dir.is_dir():
        raise BuildError(f"{what}: no existe la carpeta {bundle_dir}")
    if (bundle_dir / "manifest.json").exists():   # se pasó la carpeta de un release
        manifest_id = str(json.loads((bundle_dir / "manifest.json").read_text(encoding="utf-8")).get("release_id") or "")
        if release_id not in (None, manifest_id):
            raise BuildError(f"{what}: {bundle_dir} es el release {manifest_id}, no {release_id}")
        return manifest_id, bundle_dir
    pointer = bundle_dir / "current" / "manifest.json"
    pointed = None
    if pointer.exists():
        pointed = str(json.loads(pointer.read_text(encoding="utf-8")).get("release_id") or "") or None
    if release_id is None:
        if pointed is None:
            raise BuildError(f"{what}: falta {pointer} (o no trae release_id); construye el bundle antes o pasa el release con --*-release")
        release_id = pointed
    folder = bundle_dir / "releases" / release_id
    if folder.is_dir():
        return release_id, folder
    if pointed == release_id:   # el release solo vive en current/ (la API también lo admite)
        return release_id, bundle_dir / "current"
    available = sorted(path.name for path in (bundle_dir / "releases").glob("*") if path.is_dir()) if (bundle_dir / "releases").is_dir() else []
    raise BuildError(f"{what}: el release {release_id} no existe en {bundle_dir / 'releases'} (hay {len(available)}; el más reciente: {available[-1] if available else 'ninguno'})")


def validate_liga1(release_id: str, folder: Path) -> None:
    from gronestats.web_bundle.validate import validate_bundle

    errors = validate_bundle(folder)
    if errors:
        raise BuildError(f"Liga 1, release {release_id}: no cumple el esquema ({len(errors)} errores): " + "; ".join(errors[:6]) + ("; ..." if len(errors) > 6 else ""))
    manifest_id = str(json.loads((folder / "manifest.json").read_text(encoding="utf-8")).get("release_id"))
    if manifest_id != release_id:
        raise BuildError(f"Liga 1: la carpeta del release {release_id} dice en su manifest.json que es {manifest_id}")


def validate_competitions(release_id: str, folder: Path) -> None:
    from gronestats.api.competitions_store import check_release

    errors = check_release(folder)
    if errors:
        raise BuildError(f"Competiciones, release {release_id}: no cumple el esquema ({len(errors)} errores): " + "; ".join(errors[:6]) + ("; ..." if len(errors) > 6 else ""))
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    if str(manifest.get("release_id")) != release_id:
        raise BuildError(f"Competiciones: la carpeta del release {release_id} dice en su manifest.json que es {manifest.get('release_id')}")
    if manifest.get("draft"):
        raise BuildError(f"Competiciones, release {release_id}: es un borrador (draft) y la API no lo serviría; elige un release publicado con --competitions-release")


def validate_fixtures(path: Path) -> None:
    from gronestats.api.upcoming import Upcoming

    if not path.is_file():
        raise BuildError(f"Partidos programados: no existe {path} (se baja con gronestats.scrapers.sofascore_upcoming); sin él, las llaves no muestran fecha")
    upcoming = Upcoming(path)
    if upcoming.error:
        raise BuildError(f"Partidos programados: {upcoming.error}")


# ----------------------------------------------------------------------------------------------------------------------------------------------
# Imágenes
# ----------------------------------------------------------------------------------------------------------------------------------------------


def competition_photo_names(images_dir: Path, competitions_folder: Path) -> set[str]:
    """Nombres de las fotos de jugador que la API de competiciones va a servir con este release: las de ``player_ids`` con confianza ``alta`` cuyo archivo existe en ``images_dir/players``.

    Con varios archivos para un id lleva el que elige la API (``player_photo_files``: el último por nombre), no todos. Un release sin ``player_ids.parquet`` (1.6.0) no cita ninguna."""
    import pandas as pd

    from gronestats.api.competitions_store import player_photo_files

    table = Path(competitions_folder) / "player_ids.parquet"
    if not table.is_file():
        return set()
    ids = pd.read_parquet(table, columns=["player_id", "confidence"])
    cited = {int(value) for value in ids.loc[ids["confidence"] == "alta", "player_id"].dropna()}
    files = player_photo_files(images_dir)
    return {files[player_id] for player_id in cited if player_id in files}


def plan_images(images_dir: Path, liga1_folder: Path, competitions_folder: Path, *, all_images: bool) -> dict[str, list[Path]]:
    """Archivos de ``images_dir/players`` y ``images_dir/teams`` que hay que llevar. Por omisión, solo los que citan los releases elegidos:
    la foto que dice ``players.photo`` de Liga 1, la de cada id con confianza ``alta`` de ``player_ids`` de competiciones (``competition_photo_names``) y los escudos ``<id>.<ext>`` de los equipos
    (y de su ``crest_id``) de Liga 1 y de competiciones. Con ``all_images`` van las carpetas enteras, fotos de competiciones incluidas."""
    import pandas as pd

    images_dir = Path(images_dir)
    if not images_dir.is_dir():
        raise BuildError(f"Imágenes: no existe la carpeta {images_dir} (escudos y fotos que sirve la API en /assets)")
    plan: dict[str, list[Path]] = {}
    wanted_photos: set[str] | None = None
    wanted_crests: set[int] | None = None
    if not all_images:
        wanted_photos = {str(value) for value in pd.read_parquet(liga1_folder / "players.parquet", columns=["photo"])["photo"].dropna()}
        wanted_photos |= competition_photo_names(images_dir, competitions_folder)
        wanted_crests = {int(value) for value in pd.read_parquet(liga1_folder / "teams.parquet", columns=["team_id"])["team_id"].dropna()}
        teams = pd.read_parquet(competitions_folder / "teams.parquet", columns=["team_id", "crest_id"])   # el escudo de una filial es el de su club principal (crest_id)
        for column in ("team_id", "crest_id"):
            wanted_crests |= {int(value) for value in teams[column].dropna()}
    for folder in SERVED_IMAGE_FOLDERS:
        source = images_dir / folder
        files = sorted(path for path in source.iterdir() if path.is_file()) if source.is_dir() else []
        if wanted_photos is not None and folder == "players":
            files = [path for path in files if path.name in wanted_photos]
        if wanted_crests is not None and folder == "teams":
            files = [path for path in files if path.stem.isdigit() and int(path.stem) in wanted_crests]
        plan[folder] = files
    return plan


# ----------------------------------------------------------------------------------------------------------------------------------------------
# Armado
# ----------------------------------------------------------------------------------------------------------------------------------------------


def _check_output_dir(out: Path, repo: Path) -> None:
    out = out.resolve()
    if out == repo or out in repo.parents:
        raise BuildError(f"la salida {out} es el repo o contiene al repo: elige otra carpeta (por omisión .vercel-api)")
    if repo in out.parents and out.relative_to(repo).parts[0] in {"gronestats", "web", "tests", "scripts", "docs", "deploy", ".git"}:
        raise BuildError(f"la salida {out} está dentro de una carpeta del proyecto: elige otra (por omisión .vercel-api)")
    if out.exists():
        if not out.is_dir():
            raise BuildError(f"la salida {out} existe y no es una carpeta")
        extra = [entry.name for entry in out.iterdir() if entry.name not in KEEP]
        if extra and not (out / MARKER).exists():
            raise BuildError(f"{out} no es una salida de este script (falta {MARKER}) y no está vacía: no la borro; elige otra carpeta o vacíala a mano")


def _copy(source: Path, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)   # copy2 sigue un enlace de origen: en la salida queda el archivo real


def dir_size(path: Path) -> int:
    return sum(file.stat().st_size for file in path.rglob("*") if file.is_file()) if path.is_dir() else (path.stat().st_size if path.exists() else 0)


@dataclass
class BuildReport:
    out: Path
    liga1_release: str
    competitions_release: str
    modules: int
    crests: int
    photos: int
    parts: dict[str, int]
    total: int
    linux: LinuxEstimate | None = None
    notes: list[str] = field(default_factory=list)


def build(
    out: Path,
    *,
    liga1_dir: Path = DEFAULT_LIGA1,
    competitions_dir: Path = DEFAULT_COMPETITIONS,
    fixtures: Path = DEFAULT_FIXTURES,
    images_dir: Path = DEFAULT_IMAGES,
    liga1_release: str | None = None,
    competitions_release: str | None = None,
    all_images: bool = False,
    template_dir: Path = TEMPLATE_DIR,
    repo: Path = REPO,
) -> BuildReport:
    from gronestats.web_bundle.competitions_schema import COMPETITION_TABLES, OPTIONAL_COMPETITION_TABLES
    from gronestats.web_bundle.schema import OPTIONAL_TABLES, TABLES

    out = Path(out).resolve()
    _check_output_dir(out, repo)
    missing = [name for name in TEMPLATE_FILES if not (template_dir / name).is_file()]
    if missing:
        raise BuildError(f"faltan plantillas en {template_dir}: {', '.join(missing)}")

    # 1) todo se comprueba antes de borrar nada: un error deja la salida anterior como estaba
    liga1_id, liga1_folder = resolve_release(liga1_dir, liga1_release, "Liga 1")
    validate_liga1(liga1_id, liga1_folder)
    comp_id, comp_folder = resolve_release(competitions_dir, competitions_release, "Competiciones")
    validate_competitions(comp_id, comp_folder)
    validate_fixtures(Path(fixtures))
    modules, third_party = import_closure(repo)
    check_dependencies(third_party, template_dir / "requirements.txt")
    images = plan_images(Path(images_dir), liga1_folder, comp_folder, all_images=all_images)

    # 2) se borra y se recrea
    out.mkdir(parents=True, exist_ok=True)
    for entry in list(out.iterdir()):
        if entry.name not in KEEP:
            _remove(entry)
    (out / MARKER).write_text("Salida de scripts/build_vercel_api.py: se borra y se recrea en cada ejecución (salvo .vercel/). No se edita a mano.\n", encoding="utf-8")
    for name in TEMPLATE_FILES:
        _copy(template_dir / name, out / name)
    for name, path in modules.items():
        if path.is_file():
            _copy(path, out / path.relative_to(repo))
    for folder, tables, base, release_id in ((liga1_folder, TABLES, "data/liga1", liga1_id), (comp_folder, COMPETITION_TABLES, "data/competiciones", comp_id)):
        for table in tables:   # solo las tablas del esquema: la API no lee nada más del release (por ejemplo stints_pendientes.csv se queda fuera)
            if table in OPTIONAL_COMPETITION_TABLES and not (folder / f"{table}.parquet").is_file():   # un release 1.6.0 no trae player_ids: se empaqueta sin ella y la API da las fotos en null
                continue
            _copy(folder / f"{table}.parquet", out / base / "releases" / release_id / f"{table}.parquet")
        _copy(folder / "manifest.json", out / base / "releases" / release_id / "manifest.json")
        _copy(folder / "manifest.json", out / base / "current" / "manifest.json")   # el puntero: la API lee de aquí el id y abre releases/<id>
    for table in OPTIONAL_TABLES:   # las opcionales de Liga 1 (la simulación de pretemporada, la nacionalidad) van solo si el release las trae: ya se validaron por grupos
        if (liga1_folder / f"{table}.parquet").is_file():
            _copy(liga1_folder / f"{table}.parquet", out / "data/liga1" / "releases" / liga1_id / f"{table}.parquet")
    _copy(Path(fixtures), out / "data" / "upcoming" / "fixtures.parquet")
    for extra in ("fixtures_espn.parquet", "manual.csv"):   # Upcoming los busca junto a fixtures.parquet
        if (Path(fixtures).parent / extra).is_file():
            _copy(Path(fixtures).parent / extra, out / "data" / "upcoming" / extra)
    for folder, files in images.items():
        (out / "images" / folder).mkdir(parents=True, exist_ok=True)   # la API monta /assets/<carpeta> solo si existe
        for path in files:
            _copy(path, out / "images" / folder / path.name)

    # 3) lo que se entrega no tiene enlaces
    links = find_links(out)
    if links:
        raise BuildError("la salida tiene enlaces (symlinks/junctions), que Vercel no garantiza: " + ", ".join(str(link.relative_to(out)) for link in links[:5]))

    templates = sum((out / name).stat().st_size for name in TEMPLATE_FILES)
    parts = {
        "código (gronestats/)": dir_size(out / "gronestats"),
        f"Liga 1 (release {liga1_id})": dir_size(out / "data" / "liga1"),
        f"competiciones (release {comp_id})": dir_size(out / "data" / "competiciones"),
        "partidos programados": dir_size(out / "data" / "upcoming"),
        "imágenes": dir_size(out / "images"),
        "plantillas": templates,
    }
    report = BuildReport(
        out=out, liga1_release=liga1_id, competitions_release=comp_id, modules=sum(1 for path in modules.values() if path.is_file()),
        crests=len(images["teams"]), photos=len(images["players"]), parts=parts, total=dir_size(out),
    )
    try:
        report.linux = linux_estimate(out / "requirements.txt")
    except Exception as exc:   # noqa: BLE001  (la estimación no tumba el armado: sin ella solo se compara la salida)
        report.notes.append(f"no pude estimar las dependencias: {exc}")
    return report


# ----------------------------------------------------------------------------------------------------------------------------------------------
# Presupuesto
# ----------------------------------------------------------------------------------------------------------------------------------------------


def mb(size: float) -> str:
    return f"{size / 1e6:,.1f} MB"


def budget_status(report: BuildReport, limit_mb: float = LIMIT_MB) -> str:
    """``"over"`` si el total estimado pasa del límite, ``"warning"`` si pasa del 80 % del límite, ``"ok"`` si no. Sin estimación de dependencias solo cuenta la salida."""
    total = estimated_total(report)
    size = report.total if total is None else total
    if size > limit_mb * 1e6:
        return "over"
    if total is not None and size > limit_mb * WARN_FRACTION * 1e6:
        return "warning"
    return "ok"


def render_budget(report: BuildReport, limit_mb: float = LIMIT_MB) -> str:
    lines = [f"Presupuesto de tamaño (límite de Vercel para una función Python: {limit_mb:g} MB descomprimido; MB = 10^6 bytes)", f"  Salida {report.out}: {mb(report.total)}"]
    lines += [f"    {name:<44s}{mb(size):>12s}" for name, size in report.parts.items()]
    lines.append(f"    ({report.modules} módulos de código, {report.crests} escudos, {report.photos} fotos)")
    linux = report.linux
    if linux is None:
        lines += [f"  Dependencias: sin estimar. {note}" for note in report.notes]
    else:
        lines.append(f"  Dependencias instaladas en Linux (fuente: {LINUX_WHEEL_SOURCE}):")
        big = [row for row in linux.rows if row[2] >= 1e6]
        small = [row for row in linux.rows if row[2] < 1e6]
        lines += [f"    {f'{name} {version}':<28s}{mb(size):>12s}" for name, version, size in big]
        if small:
            lines.append(f"    {f'{len(small)} paquetes pequeños':<28s}{mb(sum(row[2] for row in small)):>12s}")
        lines.append(f"    {'total dependencias':<28s}{mb(linux.total):>12s}   (de ellas, archivos .py: {mb(linux.py_bytes)}; Vercel compila .pyc y los incluye si caben: ese tamaño no está medido)")
        lines += [f"  AVISO: tabla de tamaños desactualizada, {item}: vuelve a leerla (LINUX_WHEEL_SIZES)" for item in linux.stale]
        if linux.fallback:
            lines.append(f"  AVISO: sin tamaño Linux en la tabla para {', '.join(linux.fallback)}; se sumó lo instalado en este PC ({mb(linux.fallback_bytes)}), que es de Windows")
    total = estimated_total(report)
    if total is not None:
        lines.append(f"  Total estimado (salida + dependencias): {mb(total)} de {limit_mb:g} MB; margen {mb(limit_mb * 1e6 - total)}")
        if total > LARGE_FUNCTIONS_MIB * 1024 * 1024:
            lines.append(f"  Pasa de {LARGE_FUNCTIONS_MIB} MiB ({LARGE_FUNCTIONS_MIB * 1024 * 1024 / 1e6:.0f} MB): según el revisor que leyó el código del builder, Vercel pasa entonces al modo de funciones grandes (beta); no lo verifiqué. Ver docs/recursos-dashboard/despliegue-vercel.md, §5.")
    status = budget_status(report, limit_mb)
    if status == "over":
        lines.append(f"  ERROR: el total estimado supera el límite de {limit_mb:g} MB; Vercel rechazaría el despliegue. Recortes: docs/recursos-dashboard/despliegue-vercel.md, §5.")
    elif status == "warning":
        lines.append(f"  ADVERTENCIA: el total estimado pasa de {limit_mb * WARN_FRACTION:g} MB (el {WARN_FRACTION:.0%} del límite de {limit_mb:g} MB). El error de la estimación no está medido: mira el tamaño real en el primer despliegue (docs §5).")
    return "\n".join(lines)


# ----------------------------------------------------------------------------------------------------------------------------------------------
# Prueba de humo: la API ensamblada, en un subproceso que no ve el repo
# ----------------------------------------------------------------------------------------------------------------------------------------------

_SMOKE_CHILD = r'''
import importlib.util, json, os, sys, time, traceback
from pathlib import Path

out = Path(os.getcwd()).resolve()
forbidden = [Path(p).resolve() for p in json.loads(sys.argv[1])]
result = {"ok": False, "checks": [], "timing": {}, "error": None, "modules": 0, "outside": [], "sys_path": []}


def _same(entry, target):
    try:
        return Path(entry or ".").resolve() == target
    except OSError:
        return False


# sin la carpeta de trabajo ni la raiz del repo en sys.path, y sin instalaciones editables: app.py tiene que arreglarselas con lo que hay en la salida
sys.path[:] = [p for p in sys.path if not any(_same(p, target) for target in [out, *forbidden])]
sys.meta_path[:] = [f for f in sys.meta_path if "editable" not in (type(f).__module__ + "." + type(f).__name__).lower()]
result["sys_path"] = list(sys.path)

# lo que el despliegue no instala (pyarrow) no se puede importar: un "import pyarrow" que se cuele en el cierre falla aqui, no en Vercel
blocked = json.loads(sys.argv[2])


class Blocker:
    def find_spec(self, name, path=None, target=None):
        if name.split(".")[0] in blocked:
            raise ModuleNotFoundError("No module named " + repr(name) + " (bloqueado en la prueba de humo: el despliegue no lo instala)", name=name)
        return None


sys.meta_path.insert(0, Blocker())
ctx = {}


def under(path):
    try:
        return Path(path).resolve().is_relative_to(out)
    except (OSError, ValueError):
        return False


def check(name, function):
    try:
        detail = function()
        result["checks"].append({"name": name, "ok": True, "detail": str(detail or "")})
    except Exception as exc:  # noqa: BLE001
        result["checks"].append({"name": name, "ok": False, "detail": type(exc).__name__ + ": " + str(exc)[:400]})


def expect(response, *statuses):
    statuses = statuses or (200,)
    if response.status_code not in statuses:
        raise AssertionError(response.request.url.path + " -> " + str(response.status_code) + " (se esperaba " + "/".join(map(str, statuses)) + "): " + response.text[:200])
    return response


try:
    started = time.perf_counter()
    spec = importlib.util.spec_from_file_location("vercel_entry", out / "app.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    result["timing"]["import_y_create_app_s"] = round(time.perf_counter() - started, 2)
    app = module.app

    outside = []
    count = 0
    for name, loaded in list(sys.modules.items()):
        if name == "gronestats" or name.startswith("gronestats."):
            count += 1
            files = [loaded.__file__] if getattr(loaded, "__file__", None) else list(getattr(loaded, "__path__", []))
            if files and not all(under(file) for file in files):
                outside.append(name)
    result["modules"], result["outside"] = count, outside

    def env_inside():
        names = ["GRONESTATS_WEB_BUNDLE", "GRONESTATS_COMPETITIONS_BUNDLE", "GRONESTATS_UPCOMING_FIXTURES", "GRONESTATS_IMAGES_DIR"]
        bad = [n for n in names if not os.environ.get(n) or not under(os.environ[n])]
        assert not bad, "variables fuera de la salida o sin fijar: " + ", ".join(bad)
        assert not outside, "modulos de gronestats cargados desde fuera de la salida: " + ", ".join(outside)
        return str(count) + " modulos gronestats, todos dentro de la salida"

    check("app.py fija las 4 variables y carga solo desde la salida", env_inside)

    from fastapi.testclient import TestClient
    client = TestClient(app)

    def status():
        body = expect(client.get("/v1/status")).json()
        ctx["release_id"] = body["release_id"]
        return "release " + str(body["release_id"])

    def seasons():
        body = expect(client.get("/v1/seasons")).json()["seasons"]
        ctx["season"], ctx["tournament"], ctx["seasons"] = body[0]["season"], body[0]["tournaments"][0], [item["season"] for item in body]
        return "temporadas " + ",".join(map(str, ctx["seasons"]))

    def table():
        url = "/v1/seasons/" + str(ctx["season"]) + "/league-table?tournament=" + ctx["tournament"]
        rows = expect(client.get(url)).json()["rows"]
        assert rows, "tabla vacia"
        ctx["table_url"] = url
        return str(len(rows)) + " filas en " + url

    def standings():
        rows = expect(client.get("/v1/seasons/" + str(ctx["season"]) + "/standings", params={"tournament": ctx["tournament"]})).json()["rows"]
        assert rows, "posiciones vacias"
        ctx["team_id"] = rows[0]["team_id"]
        ctx["crests"] = [row["crest"] for row in rows if row.get("crest")]
        return str(len(rows)) + " equipos, " + str(len(ctx["crests"])) + " con escudo"

    def match():
        rows = expect(client.get("/v1/seasons/" + str(ctx["season"]) + "/matches", params={"state": "played", "limit": 1})).json()["rows"]
        assert rows, "no hay partidos jugados"
        match_id = rows[0]["match_id"]
        body = expect(client.get("/v1/matches/" + str(match_id))).json()
        assert body, "detalle vacio"
        ctx["match_id"] = match_id
        return "partido " + str(match_id)

    def stretches():
        expect(client.get("/v1/matches/" + str(ctx["match_id"]) + "/stretches"), 200, 404)   # ejecuta analysis.stretches/line_minutes
        return "ok"

    def photos():
        rows = expect(client.get("/v1/seasons/" + str(ctx["season"]) + "/players", params={"min_minutes": 0, "limit": 200})).json()["rows"]
        ctx["photos"] = [row["photo"] for row in rows if row.get("photo")]
        return str(len(ctx["photos"])) + " con foto"

    def images():
        urls = ctx.get("crests", [])[:1] + ctx.get("photos", [])[:1]
        assert urls, "la API no devolvio ninguna URL de escudo ni de foto"
        for url in urls:
            response = expect(client.get(url))
            assert response.headers.get("content-type", "").startswith("image/") and response.content, url + ": no es una imagen"
        return ", ".join(urls)

    def lazy_import():
        others = [s for s in ctx["seasons"] if s != ctx["season"]]
        assert others, "solo hay una temporada: no se puede ejercitar compare-seasons"
        expect(client.get("/v1/teams/" + str(ctx["team_id"]) + "/compare-seasons", params={"target": ctx["season"], "reference": ",".join(map(str, others)), "n_boot": 200}), 200, 404, 422)
        return "importo analysis.season_compare al atender la peticion"

    def competitions():
        ligas = expect(client.get("/v1/competiciones")).json()["ligas"]
        assert ligas, "sin ligas"
        liga, season = ligas[0]["liga"], ligas[0]["temporadas"][0]["season"]
        base = "/v1/competiciones/" + liga + "/" + str(season)
        expect(client.get(base))
        expect(client.get(base + "/partidos", params={"limit": 1}))
        ctx["competitions_url"] = base
        return base

    def movements():
        body = expect(client.get("/v1/movimientos", params={"liga": "liga-1", "season": ctx["season"]})).json()
        expected = {"ascendieron", "descendieron", "llegaron_por_ascenso", "llegaron_por_descenso", "salieron_en_torneo", "repuestos", "suspendidos"}
        assert set(body["groups"]) == expected, "grupos de movimientos inesperados: " + ", ".join(sorted(body["groups"]))
        return str(body["count"]) + " movimientos en liga-1 " + str(ctx["season"])

    def etag(key):
        def run():
            url = ctx[key]
            first = expect(client.get(url))
            tag = first.headers.get("etag")
            assert tag, url + ": la API no devolvio ETag"
            second = client.get(url, headers={"If-None-Match": tag})
            assert second.status_code == 304 and not second.content, url + ": el segundo GET con If-None-Match dio " + str(second.status_code) + " en vez de 304"
            return "ETag " + tag + " -> 304"
        return run

    check("GET /v1/status", status)
    check("GET /v1/seasons", seasons)
    check("tabla de liga de una temporada que existe", table)
    check("posiciones y escudos", standings)
    check("detalle de un partido", match)
    check("partido: tramos (stretches)", stretches)
    check("jugadores y fotos", photos)
    check("una imagen servida (escudo o foto)", images)
    check("import dentro de funcion (compare-seasons)", lazy_import)
    check("competiciones (Liga 2 o 3)", competitions)
    check("movimientos de clubes (/v1/movimientos)", movements)
    check("ETag + If-None-Match -> 304 (Liga 1)", etag("table_url"))
    check("ETag + If-None-Match -> 304 (competiciones)", etag("competitions_url"))

    def reload_is_gone():
        response = client.post("/internal/reload")   # TestClient llega como "testclient", que la API trata como local: si la ruta existiera, recargaría (200/409)
        assert response.status_code in (404, 405), "POST /internal/reload respondio " + str(response.status_code) + " (se esperaba 404 o 405): en Vercel esa ruta no debe existir"
        return "POST /internal/reload -> " + str(response.status_code)

    check("POST /internal/reload no existe (404/405)", reload_is_gone)

    def blocked_not_loaded():
        loaded = sorted({name.split(".")[0] for name in sys.modules if name.split(".")[0] in blocked})
        assert not loaded, "se cargaron paquetes que el despliegue no instala: " + ", ".join(loaded)
        return "no se cargo " + ", ".join(blocked)

    check("paquetes bloqueados (" + ", ".join(blocked) + ") no se cargaron", blocked_not_loaded)
except Exception:  # noqa: BLE001
    result["error"] = traceback.format_exc()

result["ok"] = result["error"] is None and bool(result["checks"]) and all(item["ok"] for item in result["checks"])
sys.stdout.write("\nSMOKE_RESULT=" + json.dumps(result) + "\n")
sys.stdout.flush()
'''


@dataclass
class SmokeResult:
    ok: bool
    checks: list[dict]
    timing: dict
    error: str | None
    modules: int
    stderr: str = ""
    sys_path: list[str] = field(default_factory=list)

    def render(self) -> str:
        lines = ["Prueba de humo sobre la salida ensamblada (subproceso con cwd en la salida, sin la raíz del repo en sys.path)"]
        for item in self.checks:
            lines.append(f"  [{'OK' if item['ok'] else 'FALLA'}] {item['name']}" + (f": {item['detail']}" if item["detail"] else ""))
        if self.error:
            lines += ["  ERROR al cargar la aplicacion:", *("    " + line for line in self.error.strip().splitlines()[-12:])]
        if self.timing:
            lines.append("  Tiempos en este PC: " + ", ".join(f"{key}={value}" for key, value in self.timing.items()))
        lines.append(f"  Resultado: {'OK' if self.ok else 'FALLO'} ({self.modules} módulos gronestats cargados)")
        return "\n".join(lines)


def smoke(out: Path, *, repo: Path = REPO, timeout: int = 900) -> SmokeResult:
    """Importa ``app`` de la salida y la recorre con TestClient en un proceso nuevo: ``cwd`` en la salida y ``sys.path`` sin la raíz del repo."""
    out = Path(out).resolve()
    if not (out / "app.py").is_file():
        raise BuildError(f"{out} no tiene app.py: arma la salida primero (sin --smoke-only)")
    env = {key: value for key, value in os.environ.items() if not key.startswith("GRONESTATS_") and key != "PYTHONPATH"}   # que la prueba use las rutas de app.py, no las de tu shell
    env.update({"PYTHONDONTWRITEBYTECODE": "1", "PYTHONIOENCODING": "utf-8"})   # sin __pycache__ dentro de lo que se sube
    process = subprocess.run(
        [sys.executable, "-c", _SMOKE_CHILD, json.dumps([str(repo)]), json.dumps(list(SMOKE_BLOCKED))], cwd=out, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout,
    )
    payload = next((line[len("SMOKE_RESULT="):] for line in reversed(process.stdout.splitlines()) if line.startswith("SMOKE_RESULT=")), None)
    if payload is None:
        return SmokeResult(False, [], {}, f"el subproceso terminó con código {process.returncode} sin dar resultado.\n{process.stderr[-1500:]}", 0, process.stderr)
    data = json.loads(payload)
    ok = bool(data["ok"]) and process.returncode == 0
    return SmokeResult(ok, data["checks"], data["timing"], data["error"], data["modules"], process.stderr, data.get("sys_path", []))


# ----------------------------------------------------------------------------------------------------------------------------------------------
# Línea de comandos
# ----------------------------------------------------------------------------------------------------------------------------------------------


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Arma el directorio de despliegue de la API para Vercel (ver docs/recursos-dashboard/despliegue-vercel.md).")
    parser.add_argument("--out", default=".vercel-api", help="carpeta de salida; se borra y se recrea, salvo su .vercel/ (por omisión .vercel-api)")
    parser.add_argument("--liga1-release", help="release de Liga 1 a publicar (por omisión, el que apunta current/manifest.json)")
    parser.add_argument("--competitions-release", help="release de competiciones a publicar (por omisión, el que apunta current/manifest.json)")
    parser.add_argument("--budget-mb", type=float, default=LIMIT_MB, help=f"límite de tamaño de la función en MB (por omisión {LIMIT_MB}, el de Vercel para Python): ADVERTENCIA al pasar del {int(WARN_FRACTION * 100)} %% del límite y salida con código {EXIT_OVER_BUDGET} al pasar del límite")
    parser.add_argument("--all-images", action="store_true", help="copiar enteras las carpetas de imágenes en vez de solo las fotos y escudos que citan los releases")
    parser.add_argument("--smoke", action="store_true", help="después de armar, probar la API ensamblada en un subproceso")
    parser.add_argument("--smoke-only", action="store_true", help="solo probar una salida ya armada, sin reconstruirla")
    parser.add_argument("--liga1-dir", type=Path, default=DEFAULT_LIGA1, help="carpeta web/ de Liga 1 (con current/ y releases/)")
    parser.add_argument("--competitions-dir", type=Path, default=DEFAULT_COMPETITIONS, help="carpeta web/ de competiciones")
    parser.add_argument("--fixtures", type=Path, default=DEFAULT_FIXTURES, help="fixtures.parquet de partidos programados")
    parser.add_argument("--images-dir", type=Path, default=DEFAULT_IMAGES, help="carpeta con players/ y teams/")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")   # UTF-8 también por tubería (y en --help); la consola de Windows recibe Unicode con cualquier página de códigos
    args = parse_args(argv)
    out = Path(args.out).resolve()
    over_budget = False
    try:
        if not args.smoke_only:
            report = build(
                out, liga1_dir=args.liga1_dir, competitions_dir=args.competitions_dir, fixtures=args.fixtures, images_dir=args.images_dir,
                liga1_release=args.liga1_release, competitions_release=args.competitions_release, all_images=args.all_images,
            )
            print(f"Listo: {report.out}\n  Liga 1: release {report.liga1_release}\n  Competiciones: release {report.competitions_release}")
            print(render_budget(report, args.budget_mb))
            over_budget = budget_status(report, args.budget_mb) == "over"
        if args.smoke or args.smoke_only:
            result = smoke(out)
            print(result.render())
            if not result.ok:
                print("ERROR: la prueba de humo falló; no despliegues esta salida", file=sys.stderr)
                return EXIT_SMOKE_FAILED
        else:
            print("Sin --smoke: no se probó la salida. Recomendado: py -3.11 scripts/build_vercel_api.py --out", args.out, "--smoke-only")
    except BuildError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return EXIT_BUILD_ERROR
    if over_budget:
        print(f"ERROR: el total estimado supera los {args.budget_mb:g} MB (código de salida {EXIT_OVER_BUDGET})", file=sys.stderr)
        return EXIT_OVER_BUDGET
    return 0


if __name__ == "__main__":
    sys.exit(main())
