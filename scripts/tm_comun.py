"""Utilidades comunes de los lectores locales de la muestra privada de Transfermarkt.

Reciben texto ya extraído de una página guardada a mano; no abren archivos ni usan la red. Un formato que no se reconoce falla con `ValueError` en vez de adivinar:
así una página nueva o cambiada aparece como error y no como un dato silenciosamente mal leído.
"""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal

SIN_DATO = ("", "-", "?")   # cómo muestra el sitio una celda vacía

VALOR = re.compile(r"^(?P<numero>\d+(?:,\d+)?)\s*(?P<unidad>M|mil)?\s*€$")   # «12,34 M€», «41 mil €», «900 €»
MULTIPLICADOR = {None: 1, "mil": 1_000, "M": 1_000_000}
FECHA = re.compile(r"^(?P<dia>\d{1,2})/(?P<mes>\d{1,2})/(?P<anio>\d{4})$")
ALTURA = re.compile(r"^(?P<metros>\d),(?P<centimetros>\d{2})\s*m$")   # «1,66m»
ENLACE = re.compile(r"/(?P<clave>spieler|verein|spielbericht)/(?P<id>\d+)")


def limpio(texto: str | None) -> str:
    """El texto con los espacios (también los de no separación) colapsados a uno; vacío si es None."""
    return " ".join((texto or "").split())


def valor_en_euros(texto: str | None) -> int | None:
    """Euros enteros; None si la celda viene vacía o con guion."""
    plano = limpio(texto)
    if plano in SIN_DATO:
        return None
    encontrado = VALOR.match(plano)
    if not encontrado:
        raise ValueError(f"valor no reconocido: {texto!r}")
    numero = Decimal(encontrado["numero"].replace(",", "."))   # la expresión ya garantiza dígitos con coma decimal
    return int(numero * MULTIPLICADOR[encontrado["unidad"]])


def fecha_a_iso(texto: str | None) -> str | None:
    """«dd/mm/aaaa» a «aaaa-mm-dd»; None si viene vacía. Un año de dos cifras o una fecha imposible fallan."""
    plano = limpio(texto)
    if plano in SIN_DATO:
        return None
    encontrado = FECHA.match(plano)
    if not encontrado:
        raise ValueError(f"fecha no reconocida: {texto!r}")
    try:
        return date(int(encontrado["anio"]), int(encontrado["mes"]), int(encontrado["dia"])).isoformat()
    except ValueError as error:
        raise ValueError(f"fecha imposible: {texto!r}") from error


def altura_en_cm(texto: str | None) -> int | None:
    """«1,66m» a 166; None si viene vacía."""
    plano = limpio(texto)
    if plano in SIN_DATO:
        return None
    encontrado = ALTURA.match(plano)
    if not encontrado:
        raise ValueError(f"altura no reconocida: {texto!r}")
    return int(encontrado["metros"]) * 100 + int(encontrado["centimetros"])


def id_de_enlace(href: str | None, clave: str) -> int | None:
    """El id numérico que sigue a `/<clave>/` en un enlace (`spieler`, `verein` o `spielbericht`); None si el enlace no lo trae."""
    if clave not in ("spieler", "verein", "spielbericht"):
        raise ValueError(f"clave de enlace no admitida: {clave!r}")
    for encontrado in ENLACE.finditer(href or ""):
        if encontrado["clave"] == clave:
            return int(encontrado["id"])
    return None


def enlace_canonico(sopa) -> str | None:
    """El `<link rel="canonical">` de la página (un `BeautifulSoup`) o, si falta, su `og:url`; None si no hay ninguno."""
    enlace = sopa.find("link", rel="canonical")
    if enlace is not None and enlace.get("href"):
        return enlace["href"]
    meta = sopa.find("meta", property="og:url")
    return meta["content"] if meta is not None and meta.get("content") else None
