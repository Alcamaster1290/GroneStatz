"""El release del bundle de competiciones (Liga 2 y Liga 3) abierto en DuckDB y el almacén que lo recarga sin cortar el servicio.

Es independiente del de Liga 1 (``store.py``): otro esquema, otro puntero ``current`` y otro ETag. ``CompetitionStore.release`` es ``None``
mientras no haya un bundle que abrir; los endpoints responden entonces 404 «competiciones no disponibles» y Liga 1 sigue igual.
"""

from __future__ import annotations

import json
import logging
import threading
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd

from gronestats.api.store import ReleaseError, records
from gronestats.web_bundle.competitions_schema import COMPETITION_TABLES, COMPETITIONS_SCHEMA_VERSION, OPTIONAL_COMPETITION_TABLES
from gronestats.web_bundle.parquet_io import count_duplicated_keys, parquet_columns
from gronestats.web_bundle.schema import major

log = logging.getLogger("gronestats.competitions")

PHOTO_EXTENSIONS = (".png", ".jpg", ".jpeg", ".webp")


def _ascii_digits(text: str) -> bool:
    """``str.isdigit()`` acepta también «²» o «٣», que ``int()`` no convierte: el nombre de un archivo de foto es el id y solo vale con dígitos ASCII."""
    return text.isascii() and text.isdigit()


def player_photo_files(images_dir: Path | None) -> dict[int, str]:
    """``{id de jugador: nombre de archivo}`` de ``<images_dir>/players`` (``<id>.png``, ``.jpg``, ``.jpeg`` o ``.webp``), o vacío sin carpeta.

    Si un id tiene varios archivos gana el ÚLTIMO por nombre (``.webp`` sobre ``.png`` sobre ``.jpg``): es lo que Liga 1 elige hoy (``web_bundle.build.build_players`` toma el último de
    ``iterdir()``, que en Windows sale por orden de nombre), así que el mismo jugador muestra la misma foto en las dos ligas. Aquí el orden es explícito y no depende del sistema. El empaquetado
    de Vercel (``scripts/build_vercel_api.py``) usa esta misma función para llevar el archivo que la API va a elegir."""
    directory = Path(images_dir) / "players" if images_dir is not None else None
    if directory is None or not directory.is_dir():
        return {}
    names = sorted((path.name for path in directory.iterdir() if path.is_file() and _ascii_digits(path.stem) and path.suffix.lower() in PHOTO_EXTENSIONS), key=str.lower)
    return {int(Path(name).stem): name for name in names}   # el último por nombre pisa a los anteriores


def check_release(path: Path) -> list[str]:
    """Errores de estructura del release: manifest, versión mayor, tablas, columnas y claves únicas (el contenido lo comprueba el constructor). Las tablas opcionales
    (``OPTIONAL_COMPETITION_TABLES``) pueden faltar: un release 1.6.0 sin ``player_ids`` se sirve igual; si el archivo está, se comprueba como las demás."""
    errors: list[str] = []
    manifest_path = path / "manifest.json"
    if not manifest_path.exists():
        return ["manifest.json: no existe"]
    version = json.loads(manifest_path.read_text(encoding="utf-8")).get("schema_version")
    if version is None or major(version) != major(COMPETITIONS_SCHEMA_VERSION):
        errors.append(f"manifest.json: schema_version {version!r} incompatible con {COMPETITIONS_SCHEMA_VERSION} (otra versión mayor)")
    for name, spec in COMPETITION_TABLES.items():
        file = path / f"{name}.parquet"
        if not file.exists():
            if name not in OPTIONAL_COMPETITION_TABLES:
                errors.append(f"{name}: falta la tabla")
            continue
        missing = [column for column in spec.columns if column not in set(parquet_columns(file))]
        if missing:
            errors.append(f"{name}: faltan columnas {missing}")
            continue
        if spec.key and count_duplicated_keys(file, spec.key):
            errors.append(f"{name}: hay filas que repiten la clave {list(spec.key)}")
    return errors


class CompetitionRelease:
    def __init__(self, path: Path, allow_draft: bool = False, images_dir: Path | None = None) -> None:
        self.path = Path(path)
        errors = check_release(self.path)
        if errors:
            raise ReleaseError("; ".join(errors))
        self.manifest: dict[str, Any] = json.loads((self.path / "manifest.json").read_text(encoding="utf-8"))
        if self.manifest.get("draft") and not allow_draft:
            raise ReleaseError(f"el release {self.manifest.get('release_id')} es un borrador (draft) y la API no lo sirve sin GRONESTATS_COMPETITIONS_ALLOW_DRAFT=1")
        self._con = duckdb.connect(":memory:")
        self.optional = frozenset(name for name in OPTIONAL_COMPETITION_TABLES if (self.path / f"{name}.parquet").exists())   # las opcionales que este release trae (``check_release`` ya las comprobó)
        for name in COMPETITION_TABLES:
            if name in OPTIONAL_COMPETITION_TABLES and name not in self.optional:
                continue
            self._con.execute(f"CREATE VIEW {name} AS SELECT * FROM read_parquet('{(self.path / f'{name}.parquet').as_posix()}')")
        self.teams: dict[str, dict[str, Any]] = {row["club_key"]: row for row in records(self.q("SELECT * FROM teams"))}
        self._crests = self._stems(images_dir)
        self._photos = self._photo_urls(images_dir)

    @staticmethod
    def _stems(images_dir: Path | None) -> dict[int, str]:
        """``{id de equipo: nombre de archivo}`` de ``<images_dir>/teams`` (los escudos son ``<id>.png`` o ``<id>.webp``), como ``Release._stems`` de Liga 1."""
        directory = Path(images_dir) / "teams" if images_dir is not None else None
        if directory is None or not directory.exists():
            return {}
        return {int(path.stem): path.name for path in directory.iterdir() if path.is_file() and _ascii_digits(path.stem)}

    def _photo_urls(self, images_dir: Path | None) -> dict[tuple[str, int, str, str], str]:
        """``{(liga, temporada, club_key, player_key): URL de la foto}`` de las filas de ``player_ids`` con confianza ``alta`` cuyo archivo existe en ``<images_dir>/players``.

        Se arma una vez al abrir el release (una consulta y un recorrido del diccionario de archivos), no por fila: la lista de Liga 3 tiene ~1.100. Sin la tabla (un release 1.6.0), sin carpeta de
        imágenes o sin archivo para un id, esa fila simplemente no está y ``photo_of`` da ``None``: nunca una URL a un archivo que no existe."""
        files = player_photo_files(images_dir)
        if "player_ids" not in self.optional or not files:
            return {}
        rows = self.q("SELECT liga, season, club_key, player_key, player_id FROM player_ids WHERE confidence = 'alta' AND player_id IS NOT NULL AND season IS NOT NULL")
        return {
            (liga, int(season), club, key): f"/assets/players/{files[int(player_id)]}"
            for liga, season, club, key, player_id in zip(rows["liga"], rows["season"], rows["club_key"], rows["player_key"], rows["player_id"]) if int(player_id) in files
        }

    def photo_of(self, liga: str, season: int, club_key: str, player_key: str | None) -> str | None:
        """La URL de la foto del jugador en esa temporada y club (``/assets/players/<id>.<ext>``, la misma forma que usa Liga 1), o ``None``: sin id, id de confianza ``media``, o sin archivo."""
        return self._photos.get((liga, int(season), club_key, player_key))

    @property
    def release_id(self) -> str:
        return str(self.manifest["release_id"])

    @property
    def draft(self) -> bool:
        return bool(self.manifest.get("draft"))

    def q(self, sql: str, params: list[Any] | tuple[Any, ...] = ()) -> pd.DataFrame:
        cursor = self._con.cursor()  # un cursor por consulta: la conexión no se comparte entre hilos
        try:
            return cursor.execute(sql, list(params)).df()
        finally:
            cursor.close()

    def reserve_crest(self, key: str | None) -> str | None:
        """El escudo del club principal de una filial («B»): el de su ``crest_id``. ``None`` si el club no es una filial o ese escudo no tiene imagen (ahí vale el de su propio id)."""
        crest_id = (self.teams.get(key) or {}).get("crest_id") if key else None
        if crest_id is None or pd.isna(crest_id):
            return None
        name = self._crests.get(int(crest_id))
        return f"/assets/teams/{name}" if name else None

    def club(self, key: str | None) -> dict[str, Any] | None:
        """El club como lo muestra la API: clave, nombre, color y escudo (``None`` si no hay clave).

        El escudo es la URL de ``/assets/teams/<id>.<ext>`` si el club tiene id de SofaScore en el bundle y su imagen está en la carpeta de imágenes; si no, ``None`` y la web pinta el monograma."""
        if key is None or (isinstance(key, float) and pd.isna(key)):
            return None
        team = self.teams.get(key)
        crest_id = next((value for value in ((team or {}).get("crest_id"), (team or {}).get("team_id")) if value is not None and not pd.isna(value)), None)   # el escudo de la filial es el de su club principal
        crest = self._crests.get(int(crest_id)) if crest_id is not None else None
        return {"key": key, "name": team["name"] if team else key, "color": team["color"] if team else None, "crest": f"/assets/teams/{crest}" if crest else None}


class CompetitionStore:
    """El release de competiciones que se sirve. ``reload`` abre el que apunta ``current`` y, si falla, no toca el actual."""

    def __init__(self, bundle_dir: Path, allow_draft: bool = False, images_dir: Path | None = None) -> None:
        self.bundle_dir = Path(bundle_dir)
        self.allow_draft = allow_draft
        self.images_dir = images_dir
        self._lock = threading.Lock()
        self.release: CompetitionRelease | None = None
        self.error: str | None = None
        try:
            self.reload()
        except ReleaseError as exc:   # un bundle roto o borrador al arrancar no tumba Liga 1: se queda sin competiciones hasta el próximo reload
            self.error = str(exc)
            log.warning("competiciones no disponibles: %s", exc)

    def _resolve(self) -> Path | None:
        if (self.bundle_dir / "manifest.json").exists():  # se pasó la carpeta de un release
            return self.bundle_dir
        pointer = self.bundle_dir / "current" / "manifest.json"
        if not pointer.exists():
            return None
        release_id = json.loads(pointer.read_text(encoding="utf-8")).get("release_id")
        immutable = self.bundle_dir / "releases" / str(release_id)
        return immutable if immutable.exists() else self.bundle_dir / "current"

    def reload(self) -> CompetitionRelease | None:
        """Abre el release actual. ``None`` si todavía no hay bundle; ``ReleaseError`` (y se conserva el anterior) si el candidato no sirve."""
        path = self._resolve()
        if path is None:
            return None
        try:
            candidate = CompetitionRelease(path, self.allow_draft, self.images_dir)
        except ReleaseError as exc:
            self.error = str(exc)
            raise
        with self._lock:
            self.release = candidate
            self.error = None
        return candidate
