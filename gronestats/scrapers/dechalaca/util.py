from __future__ import annotations

import re
import unicodedata


def safe_stem(match_id: str) -> str:
    """Nombre de archivo ASCII y seguro derivado del slug (maneja acentos y U+FFFD)."""
    norm = unicodedata.normalize("NFKD", match_id)
    ascii_only = norm.encode("ascii", "ignore").decode("ascii")
    ascii_only = re.sub(r"[^a-zA-Z0-9]+", "-", ascii_only).strip("-").lower()
    return ascii_only or "match"


def match_stem(fase: str, match_id: str) -> str:
    """Nombre de archivo de un partido: la fase evita choques entre slugs iguales de fases o ligas distintas."""
    return safe_stem(f"{fase}-{match_id}")
