"""Comprobación de un release contra el esquema: tablas, columnas, claves únicas y versión mayor; las opcionales, solo si están (y con sus reglas de contenido)."""

from __future__ import annotations

import json
from pathlib import Path

from gronestats.web_bundle.parquet_io import count_duplicated_keys, parquet_columns, read_parquet_frame
from gronestats.web_bundle.schema import OPTIONAL_GROUPS, OPTIONAL_TABLES, SCHEMA_VERSION, TABLES, TableSpec, major


def validate_bundle(path: Path) -> list[str]:
    """Lista de errores (vacía si el release cumple el contrato)."""
    path = Path(path)
    errors: list[str] = []
    manifest_path = path / "manifest.json"
    if not manifest_path.exists():
        errors.append("manifest.json: no existe")
    else:
        version = json.loads(manifest_path.read_text(encoding="utf-8")).get("schema_version")
        if version is None or major(version) != major(SCHEMA_VERSION):
            errors.append(f"manifest.json: schema_version {version!r} incompatible con {SCHEMA_VERSION} (otra versión mayor)")
    for name, spec in TABLES.items():
        file = path / f"{name}.parquet"
        if not file.exists():
            errors.append(f"{name}: falta la tabla")
            continue
        errors += _table_errors(name, file, spec)
    for group, names in OPTIONAL_GROUPS.items():  # cada grupo de opcionales va o no va por su cuenta; las de un mismo grupo, juntas
        optional = [name for name in names if (path / f"{name}.parquet").exists()]
        if optional and len(optional) != len(names):
            errors.append(f"{', '.join(optional)}: las tablas opcionales de {group} van juntas (faltan {[name for name in names if name not in optional]})")
            continue
        if not optional:
            continue
        structural = [error for name in optional for error in _table_errors(name, path / f"{name}.parquet", OPTIONAL_TABLES[name])]
        errors += structural
        if not structural:
            errors += _optional_content_errors(group, path)
    return errors


def _optional_content_errors(group: str, path: Path) -> list[str]:
    """Las reglas de contenido de cada grupo opcional, ya comprobado que trae sus columnas y claves."""
    if group == "preseason":
        from gronestats.analysis.preseason import played_tournaments, preseason_errors  # solo si el release trae la simulación

        forecast, positions = (read_parquet_frame(path / f"{name}.parquet") for name in ("preseason_forecast", "preseason_positions"))
        matches = path / "matches.parquet"  # una pretemporada de un torneo que ya tiene partidos jugados no vale
        played = played_tournaments(read_parquet_frame(matches, ["season", "tournament", "home_score", "away_score"])) if matches.exists() else None
        return [f"preseason: {error}" for error in preseason_errors(forecast, positions, played=played)]
    if group == "nationality":
        from gronestats.analysis.nationality import nationality_errors  # la cobertura frente a player_match no es error: va contada en el manifiesto (``build``)

        return [f"player_nationality: {error}" for error in nationality_errors(read_parquet_frame(path / "player_nationality.parquet"))]
    return []


def _table_errors(name: str, file: Path, spec: TableSpec) -> list[str]:
    present = set(parquet_columns(file))
    missing = [column for column in spec.columns if column not in present]
    if missing:
        return [f"{name}: faltan columnas {missing}"]
    if spec.key:
        duplicated = count_duplicated_keys(file, spec.key)
        if duplicated:
            return [f"{name}: {duplicated} filas repiten la clave {list(spec.key)}"]
    return []
