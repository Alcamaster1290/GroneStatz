"""Entrada de la API de GroneStats en Vercel (plantilla que copia ``scripts/build_vercel_api.py``).

Vercel busca aquí un objeto ``app`` de nivel superior. Este archivo viaja dentro del directorio de despliegue ``.vercel-api/``, junto a:

    gronestats/          solo los módulos que importa la API (el cierre de imports de gronestats.api.app)
    data/liga1/          current/manifest.json + releases/<id>/ (el release de Liga 1 que se publica)
    data/competiciones/  igual, para Liga 2 y Liga 3
    data/upcoming/       fixtures.parquet (partidos programados)
    images/              escudos (teams/) y fotos (players/)

Las rutas se fijan aquí, relativas a este archivo, así que el proyecto de Vercel no necesita variables de entorno. ``setdefault`` deja ganar a una
variable ya definida (por ejemplo para probar otro release en local sin tocar el directorio).
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:   # el paquete gronestats vive junto a este archivo
    sys.path.insert(0, str(ROOT))

os.environ.setdefault("GRONESTATS_WEB_BUNDLE", str(ROOT / "data" / "liga1"))
os.environ.setdefault("GRONESTATS_COMPETITIONS_BUNDLE", str(ROOT / "data" / "competiciones"))
os.environ.setdefault("GRONESTATS_UPCOMING_FIXTURES", str(ROOT / "data" / "upcoming" / "fixtures.parquet"))
os.environ.setdefault("GRONESTATS_IMAGES_DIR", str(ROOT / "images"))

from gronestats.api.app import create_app  # noqa: E402  (después de fijar las variables: create_app las lee al construirse)

app = create_app()

# POST /internal/reload recarga el release en caliente y solo se protege mirando la IP del cliente (request.client.host, con "testclient" entre las locales). En Vercel
# no sirve para nada, porque cada cambio de datos es un despliegue nuevo, y no se sabe qué IP ve ASGI detrás del proxy: si fuera 127.0.0.1 quedaría abierta a cualquiera.
# Se quita la ruta aquí, sin tocar gronestats/api/app.py; la prueba de humo comprueba que responde 404 o 405.
app.router.routes[:] = [route for route in app.router.routes if getattr(route, "path", None) != "/internal/reload"]
