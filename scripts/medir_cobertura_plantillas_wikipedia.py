"""Mide cuántos jugadores de Liga 2 y Liga 3 (2026) están en las plantillas de es.wikipedia con fecha de nacimiento y nacionalidad. Solo mide: no ingiere nada en el paquete de competiciones.

Tarea T2 de `docs/superpowers/plans/2026-12-22-edad-nacionalidad-liga2-3.md`. Para cada club de Liga 2 y Liga 3 de 2026 (paquete `gronestats/data/competiciones/web/current`, solo lectura):

1. busca su artículo en es.wikipedia por título directo (`redirects=1`), con unos pocos títulos candidatos escritos a mano; la búsqueda de texto solo se usa para los clubes que quedan sin artículo;
2. descarga el wikitexto con la API de MediaWiki (`prop=revisions`, `rvprop=ids|timestamp|content`) y guarda cada respuesta en una caché local con el id de revisión y la fecha (hacen falta para la
   atribución CC BY-SA 4.0);
3. lee la plantilla del club con expresiones regulares (sin dependencias nuevas), documenta cada variante que encuentra y cuenta las que no reconoce: nada se descarta en silencio;
4. cruza con los jugadores de 2026 con 450 minutos o más por club (alineaciones del paquete) con el criterio de nombres del proyecto (`gronestats/scrapers/dechalaca/normalize.py`, `FUZZY_MIN_RATIO`);
   los homónimos dudosos quedan sin cruzar.

Red: solo `es.wikipedia.org/w/api.php`, con la biblioteca estándar, en serie, con pausa mínima de 4 s, `Retry-After` respetado (una espera y un reintento), parada tras 3 fallos seguidos y un tope de 250
peticiones en total (el registro `peticiones.jsonl` de la carpeta de caché cuenta las de todas las ejecuciones). El wikitexto de la caché es local y no se versiona (`.gitignore`).

    py -3.11 scripts/medir_cobertura_plantillas_wikipedia.py                 # descubre, descarga lo que falta y mide
    py -3.11 scripts/medir_cobertura_plantillas_wikipedia.py --sin-red       # solo recalcula con la caché (falla si falta algo)
    py -3.11 scripts/medir_cobertura_plantillas_wikipedia.py --busqueda      # permite usar la búsqueda de texto para los clubes sin artículo
"""

from __future__ import annotations

import argparse
import csv
import difflib
import gzip
import hashlib
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from gronestats.scrapers.dechalaca.normalize import FUZZY_MIN_RATIO, fold, person_key  # noqa: E402

API = "https://es.wikipedia.org/w/api.php"
USER_AGENT = "GroneStatz-research/0.1 (analítica de fútbol peruano, uso personal)"
PAUSA_SEGUNDOS = 4.0
TOPE_PETICIONES = 250
FALLOS_SEGUIDOS_MAX = 3
REINTENTABLES = {"maxlag", "ratelimited", "cirrussearch-too-busy-error"}
ESPERA_MAXIMA = 600          # un `Retry-After` mayor que esto no se espera: se reporta como fallo
TIEMPO_ESPERA_HTTP = 60

PAQUETE = ROOT / "gronestats" / "data" / "competiciones" / "web" / "current"
CARPETA = ROOT / "gronestats" / "data" / "wikipedia"
CACHE = CARPETA / "plantillas"
INFORME = CARPETA / "informe"
TEMPORADA = 2026
MINUTOS_MINIMOS = 450
UMBRAL_COBERTURA = 0.60       # umbral propuesto en el plan: ingerir una liga solo si cubre al menos el 60 % de sus jugadores con 450 minutos o más
LIGAS = ("liga-2", "liga-3")

# Títulos candidatos de es.wikipedia por club (se prueban todos en una sola petición y se queda el primero que existe, no es desambiguación y es de un club peruano). Son suposiciones de títulos:
# lo que no existe se registra como «sin artículo», no se inventa. Las filiales («B») no llevan el título del primer equipo: si redirigen a él, se registran como sin artículo propio.
CANDIDATOS: dict[str, list[str]] = {
    "academia-cantolao": ["Academia Deportiva Cantolao", "Academia Cantolao", "Cantolao"],
    "ada-jaen": ["ADA Jaén", "Asociación Deportiva Agropecuaria"],
    "alianza-universidad": ["Alianza Universidad", "Club Alianza Universidad", "Alianza Universidad de Huánuco"],
    "ayacucho-fc": ["Ayacucho Fútbol Club", "Ayacucho FC", "Club Deportivo Ayacucho Fútbol Club"],
    "bentin-tacna-heroica": ["Bentín Tacna Heroica", "Club Bentín Tacna Heroica", "Club Deportivo Bentín Tacna Heroica"],
    "carlos-a-mannucci": ["Carlos A. Mannucci", "Club Deportivo Carlos A. Mannucci", "Carlos Mannucci"],
    "comerciantes-fc": ["Comerciantes Fútbol Club", "Comerciantes FC", "Club Comerciantes Fútbol Club"],
    "deportivo-binacional": ["Club Deportivo Binacional", "Deportivo Binacional", "Binacional"],
    "deportivo-llacuabamba": ["Deportivo Llacuabamba", "Club Deportivo Llacuabamba", "Llacuabamba"],
    "estudiantil-cni": ["Estudiantil CNI", "Club Estudiantil CNI", "Club Deportivo Estudiantil CNI"],
    "fc-san-marcos": ["Fútbol Club San Marcos (Áncash)", "FC San Marcos", "Fútbol Club San Marcos"],   # el título con «(Áncash)» sale del enlace en el artículo de ADA Jaén
    "pirata-fc": ["Pirata Fútbol Club", "Pirata FC", "Club Deportivo Pirata"],
    "santos-fc": ["Santos FC (Perú)", "Santos Fútbol Club (Perú)", "Santos de Nasca", "Santos FC"],
    "sport-huancayo-b": ["Sport Huancayo B"],
    "union-comercio": ["Unión Comercio", "Club Deportivo Unión Comercio", "Club Unión Comercio"],
    "union-minas": ["Unión Minas", "Club Deportivo Unión Minas", "Unión Minas de Orcopampa"],
    "universidad-cesar-vallejo": ["Club Deportivo Universidad César Vallejo", "Universidad César Vallejo (club)", "Universidad César Vallejo Club de Fútbol", "Universidad César Vallejo"],
    "universidad-san-martin": ["Club Deportivo Universidad San Martín de Porres", "Universidad San Martín de Porres (club)", "Club Deportivo Universidad San Martín", "Universidad San Martín"],
    "ad-tahuishco": ["AD Tahuishco", "Asociación Deportiva Tahuishco", "Deportivo Tahuishco"],
    "adt-b": ["ADT B"],
    "alianza-lima-b": ["Alianza Lima B"],
    "amazon-callao": ["Amazon Callao", "Amazon FC (Callao)"],
    "anba-peru": ["ANBA Perú", "ANBA Perú FC"],
    "asa-fc": ["ASA FC", "ASA Fútbol Club"],
    "carlos-stein": ["Carlos Stein", "Club Carlos Stein", "Club Deportivo Carlos Stein"],
    "centro-social-pariacoto": ["Centro Social Pariacoto", "Club Centro Social Pariacoto", "Centro Social Deportivo Pariacoto"],
    "cienciano-b": ["Cienciano B"],
    "corazon-de-leon": ["Corazón de León", "Corazón de León Fútbol Club"],
    "cultural-volante": ["Cultural Volante", "Club Cultural Volante"],
    "defensor-arguedas": ["Defensor Arguedas"],
    "deportivo-coopsol": ["Deportivo Coopsol", "Club Deportivo Coopsol", "Coopsol"],
    "deportivo-lute": ["Deportivo Lute", "Club Deportivo Lute"],
    "deportivo-ucrania": ["Deportivo Ucrania", "Club Deportivo Ucrania"],
    "ecosem-pasco": ["Ecosem Pasco", "Club Ecosem Pasco"],
    "fbc-melgar-b": ["FBC Melgar B"],
    "juan-aurich": ["Juan Aurich", "Club Juan Aurich"],
    "juventud-cautivo": ["Juventud Cautivo", "Club Juventud Cautivo"],
    "juventud-huracan": ["Juventud Huracán", "Juventud Huracán (Perú)"],
    "juventud-santo-domingo": ["Juventud Santo Domingo", "Club Juventud Santo Domingo"],
    "juventus-huamachuco": ["Juventus Huamachuco", "Club Juventus Huamachuco"],
    "municipal-de-pangoa": ["Municipal de Pangoa", "Club Municipal de Pangoa"],
    "nacional-fbc": ["Nacional FBC", "Nacional Foot Ball Club"],
    "nuevo-san-cristobal": ["Nuevo San Cristóbal", "Club Nuevo San Cristóbal"],
    "pacifico-fc": ["Pacífico FC", "Pacífico Fútbol Club", "Club Deportivo Pacífico"],
    "patriotas-fc": ["Patriotas FC", "Patriotas Fútbol Club"],
    "sport-boys-b": ["Sport Boys B"],
    "sporting-company": ["Sporting Company", "Club Sporting Company"],
    "sporting-cristal-b": ["Sporting Cristal B"],
    "ucayali-fc": ["Ucayali FC", "Ucayali Fútbol Club"],
    "uda": ["Unión Deportivo Ascensión", "UDA (Perú)", "UDA (club)", "UDA"],   # «UDA» es una desambiguación: el club peruano que lista es Unión Deportivo Ascensión (Huancavelica)
    "union-huaral": ["Unión Huaral", "Club Unión Huaral"],
    "union-santo-domingo": ["Unión Santo Domingo", "Club Unión Santo Domingo"],
    "universidad-cesar-vallejo-b": ["Universidad César Vallejo B"],
    "universitario-b": ["Universitario B"],
    "valle-sagrado-fc": ["Valle Sagrado FC", "Valle Sagrado Fútbol Club"],
}


# --- red: cliente de la API de MediaWiki --------------------------------------------------------------------------------------------------------------------------------------


class DetenerPorFallos(RuntimeError):
    """Tres fallos seguidos de red: se para y se informa, no se insiste."""


class TopeAlcanzado(RuntimeError):
    """Se llegó al tope de peticiones permitido."""


class FaltaEnCache(RuntimeError):
    """Con `--sin-red` se pidió algo que no está en la caché."""


class RespuestaHTTP:
    def __init__(self, status: int, headers: dict[str, str], body: bytes):
        self.status, self.headers, self.body = status, headers, body


def abrir_http(url: str, headers: dict[str, str]) -> RespuestaHTTP:
    """Una petición GET con `urllib`. Los errores HTTP (429, 5xx) vuelven como respuesta, no como excepción; los de red (DNS, tiempo agotado) sí lanzan."""
    request = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=TIEMPO_ESPERA_HTTP) as resp:  # noqa: S310 (la URL es siempre es.wikipedia.org/w/api.php)
            return RespuestaHTTP(resp.status, {k.lower(): v for k, v in resp.headers.items()}, resp.read())
    except urllib.error.HTTPError as error:
        return RespuestaHTTP(error.code, {k.lower(): v for k, v in error.headers.items()}, error.read() or b"")


class Cliente:
    """Peticiones a `es.wikipedia.org/w/api.php` en serie, con caché, pausa, `Retry-After`, parada tras 3 fallos seguidos y un tope total.

    `abrir`, `dormir` y `reloj` se inyectan solo para las pruebas: ninguna prueba sale a la red."""

    def __init__(self, cache: Path, *, tope: int = TOPE_PETICIONES, pausa: float = PAUSA_SEGUNDOS, sin_red: bool = False, abrir=abrir_http, dormir=time.sleep, reloj=time.monotonic):
        self.cache = Path(cache)
        self.tope, self.pausa, self.sin_red = tope, pausa, sin_red
        self.abrir, self.dormir, self.reloj = abrir, dormir, reloj
        self.fallos_seguidos = 0
        self.ultima = None
        self.hechas = 0                      # peticiones HTTP de esta ejecución (los reintentos cuentan)
        self.respuestas = self.cache / "respuestas"
        self.registro = self.cache / "peticiones.jsonl"

    # -- caché y registro
    def ruta(self, params: dict[str, str]) -> Path:
        huella = hashlib.sha1(json.dumps(params, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:20]
        return self.respuestas / f"{huella}.json"

    def previas(self) -> int:
        """Peticiones HTTP de todas las ejecuciones (líneas del registro)."""
        if not self.registro.exists():
            return 0
        return sum(1 for linea in self.registro.read_text(encoding="utf-8").splitlines() if linea.strip())

    def anotar(self, params: dict[str, str], status: int | str, nota: str) -> None:
        self.cache.mkdir(parents=True, exist_ok=True)
        entrada = {"n": self.previas() + 1, "cuando": datetime.now(timezone.utc).isoformat(timespec="seconds"), "status": status, "nota": nota, "params": {k: (v if len(v) < 300 else v[:300] + "…") for k, v in params.items()}}
        with self.registro.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(entrada, ensure_ascii=False) + "\n")

    # -- una petición
    def consultar(self, params: dict[str, str]) -> dict:
        """Respuesta JSON de la API para `params` (de la caché si ya se pidió). `format`, `formatversion` y `maxlag` se añaden solos."""
        completos = {**params, "format": "json", "formatversion": "2", "maxlag": "5"}
        archivo = self.ruta(completos)
        if archivo.exists():
            return json.loads(archivo.read_text(encoding="utf-8"))["respuesta"]
        if self.sin_red:
            raise FaltaEnCache(f"no está en la caché: {params}")
        cuerpo = self._pedir_con_reintento(completos)
        self.respuestas.mkdir(parents=True, exist_ok=True)
        archivo.write_text(json.dumps({"params": completos, "obtenida": datetime.now(timezone.utc).isoformat(timespec="seconds"), "respuesta": cuerpo}, ensure_ascii=False), encoding="utf-8")
        return cuerpo

    def _esperar_turno(self) -> None:
        if self.ultima is not None:
            falta = self.pausa - (self.reloj() - self.ultima)
            if falta > 0:
                self.dormir(falta)

    def _una_peticion(self, params: dict[str, str]) -> tuple[RespuestaHTTP | None, str, dict | None]:
        if self.previas() >= self.tope:
            raise TopeAlcanzado(f"tope de {self.tope} peticiones alcanzado")
        self._esperar_turno()
        url = f"{API}?{urllib.parse.urlencode(params)}"
        cabeceras = {"User-Agent": USER_AGENT, "Accept": "application/json", "Accept-Encoding": "gzip"}
        self.hechas += 1
        try:
            resp = self.abrir(url, cabeceras)
            error = ""
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            resp, error = None, f"red: {exc}"
        self.ultima = self.reloj()
        datos = self._json(resp) if resp is not None and resp.status == 200 else None
        if resp is None:
            self.anotar(params, "sin respuesta", error)
        elif resp.status != 200:
            self.anotar(params, resp.status, f"HTTP {resp.status}")
        elif datos is None:
            self.anotar(params, resp.status, "respuesta ilegible")
        elif "error" in datos:
            self.anotar(params, resp.status, f"error de la API: {datos['error'].get('code')}")
        else:
            self.anotar(params, resp.status, "ok")
        return resp, error, datos

    @staticmethod
    def _json(resp: RespuestaHTTP) -> dict | None:
        cuerpo = resp.body
        if resp.headers.get("content-encoding") == "gzip":
            cuerpo = gzip.decompress(cuerpo)
        try:
            return json.loads(cuerpo.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return None

    def _pedir_con_reintento(self, params: dict[str, str]) -> dict:
        """Una petición y, si responde 429/503, `maxlag` o «búsqueda ocupada», una espera (`Retry-After`, o 10 s si no lo dice) y un único reintento. Un fallo definitivo cuenta para la parada de 3 seguidos."""
        for intento in (1, 2):
            resp, error, datos = self._una_peticion(params)
            if datos is not None and "error" not in datos:
                self.fallos_seguidos = 0
                return datos
            codigo = (datos or {}).get("error", {}).get("code") if datos else None
            espera = None
            if resp is not None and (resp.status in (429, 503) or codigo in REINTENTABLES):
                try:
                    espera = float(resp.headers.get("retry-after", "") or 10)
                except ValueError:
                    espera = 10.0
            if intento == 1 and espera is not None and espera <= ESPERA_MAXIMA:
                self.dormir(max(espera, self.pausa))
                continue
            self.fallos_seguidos += 1
            motivo = error or (f"HTTP {resp.status}" if resp is not None and resp.status != 200 else f"error de la API: {codigo or 'respuesta ilegible'}")
            if self.fallos_seguidos >= FALLOS_SEGUIDOS_MAX:
                raise DetenerPorFallos(f"{self.fallos_seguidos} fallos seguidos (último: {motivo}); detenido")
            raise PeticionFallida(motivo)
        raise PeticionFallida("sin respuesta")  # pragma: no cover


class PeticionFallida(RuntimeError):
    """Una petición falló (tras su reintento): el club queda marcado como no medido y se sigue, salvo que sean 3 seguidas."""


# --- clubes y jugadores de 2026 (paquete de competiciones, solo lectura) --------------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Club:
    liga: str
    club_key: str
    nombre: str

    @property
    def es_filial(self) -> bool:
        return bool(re.search(r"(^| )b$", fold(self.nombre)))


@dataclass(frozen=True)
class JugadorNuestro:
    club_key: str
    player_key: str
    nombre: str
    minutos: int


def cargar_paquete(paquete: Path = PAQUETE, temporada: int = TEMPORADA) -> tuple[list[Club], dict[tuple[str, str], list[JugadorNuestro]]]:
    """Clubes de Liga 2 y 3 de la temporada y, por (liga, club), sus jugadores con los minutos jugados sumados (todos; el filtro de 450 minutos es de `medir`)."""
    import pandas as pd

    equipos = pd.read_parquet(paquete / "teams.parquet")
    nombres = dict(zip(equipos["club_key"], equipos["name"]))
    grupos = pd.read_parquet(paquete / "group_teams.parquet")
    grupos = grupos[(grupos["season"] == temporada) & grupos["liga"].isin(LIGAS)].drop_duplicates(["liga", "club_key"])
    clubes = [Club(r.liga, r.club_key, nombres.get(r.club_key, r.club_key)) for r in grupos.sort_values(["liga", "club_key"]).itertuples()]

    partidos = pd.read_parquet(paquete / "matches.parquet", columns=["match_id", "liga", "season"])
    alineaciones = pd.read_parquet(paquete / "lineups.parquet", columns=["match_id", "club_key", "player_key", "player", "minutes"])
    datos = alineaciones.merge(partidos[(partidos["season"] == temporada) & partidos["liga"].isin(LIGAS)], on="match_id")
    datos["minutes"] = datos["minutes"].fillna(0).astype(int)
    jugadores: dict[tuple[str, str], list[JugadorNuestro]] = defaultdict(list)
    for (liga, club, clave), grupo in datos.groupby(["liga", "club_key", "player_key"]):
        nombre = grupo["player"].dropna().mode()
        jugadores[(liga, club)].append(JugadorNuestro(club, clave, str(nombre.iloc[0]) if len(nombre) else clave, int(grupo["minutes"].sum())))
    return clubes, jugadores


# --- descubrir el artículo de cada club ---------------------------------------------------------------------------------------------------------------------------------------

STOP = {"club", "deportivo", "de", "del", "la", "el", "fc", "fbc", "futbol", "foot", "ball", "sport", "asociacion", "academia", "cd", "ca"}


def lotes(items: list, tamano: int):
    for i in range(0, len(items), tamano):
        yield items[i : i + tamano]


def titulo_se_parece(nombre_club: str, titulo: str) -> bool:
    """Para resultados de búsqueda: al menos 60 % de las palabras distintivas del club están en el título."""
    palabras = [p for p in fold(nombre_club).split() if p not in STOP and len(p) > 1] or fold(nombre_club).split()
    del_titulo = set(fold(titulo).split())
    return bool(palabras) and sum(p in del_titulo for p in palabras) / len(palabras) >= 0.6


@dataclass
class Resolucion:
    """Qué se halló para un título solicitado: `existe`, el título final tras redirecciones, y si es página de desambiguación."""

    pedido: str
    titulo: str | None = None
    existe: bool = False
    desambiguacion: bool = False


def resolver_titulos(cliente: Cliente, titulos: list[str]) -> dict[str, Resolucion]:
    """Resuelve títulos de a 50 por petición (`redirects=1`, `prop=pageprops&ppprop=disambiguation`)."""
    salida: dict[str, Resolucion] = {}
    for lote in lotes(sorted(set(titulos)), 50):
        datos = cliente.consultar({"action": "query", "titles": "|".join(lote), "redirects": "1", "prop": "pageprops", "ppprop": "disambiguation"})
        consulta = datos.get("query", {})
        normalizado = {n["from"]: n["to"] for n in consulta.get("normalized", [])}
        redirigido = {r["from"]: r["to"] for r in consulta.get("redirects", [])}
        paginas = {p.get("title"): p for p in consulta.get("pages", [])}
        for pedido in lote:
            final = normalizado.get(pedido, pedido)
            final = redirigido.get(final, final)
            pagina = paginas.get(final, {})
            salida[pedido] = Resolucion(pedido, final, existe=bool(pagina) and not pagina.get("missing") and not pagina.get("invalid"), desambiguacion="disambiguation" in (pagina.get("pageprops") or {}))
    return salida


def buscar_articulo(cliente: Cliente, club: Club) -> list[str]:
    """Búsqueda de texto (solo cuando se pide con `--busqueda`): hasta 3 títulos candidatos. Ya dio 429 en el pasado: va una petición por club y con la misma pausa."""
    datos = cliente.consultar({"action": "query", "list": "search", "srsearch": f"{club.nombre} club de fútbol Perú", "srlimit": "3", "srnamespace": "0", "srprop": ""})
    return [r["title"] for r in datos.get("query", {}).get("search", [])]


@dataclass
class Articulo:
    """Wikitexto de un artículo con lo necesario para atribuirlo (título, `pageid`, `revid`, fecha de la revisión y fecha de consulta)."""

    titulo: str
    pageid: int
    revid: int
    revision: str
    consultado: str
    wikitexto: str


def descargar_articulos(cliente: Cliente, titulos: list[str], tamano_lote: int = 8) -> dict[str, Articulo]:
    """Wikitexto de la última revisión de cada título (de a `tamano_lote` por petición). Un título sin página no aparece en el resultado."""
    salida: dict[str, Articulo] = {}
    for lote in lotes(sorted(set(titulos)), tamano_lote):
        datos = cliente.consultar({"action": "query", "titles": "|".join(lote), "redirects": "1", "prop": "revisions", "rvprop": "ids|timestamp|content", "rvslots": "main"})
        for pagina in datos.get("query", {}).get("pages", []):
            revisiones = pagina.get("revisions") or []
            if pagina.get("missing") or not revisiones:
                continue
            rev = revisiones[0]
            contenido = ((rev.get("slots") or {}).get("main") or {}).get("content", "")
            salida[pagina["title"]] = Articulo(pagina["title"], int(pagina["pageid"]), int(rev["revid"]), rev["timestamp"], date.today().isoformat(), contenido)
    return salida


def es_club_peruano(wikitexto: str) -> bool:
    """Guarda contra homónimos (un «Santos FC» brasileño): el artículo debe hablar de Perú en su inicio o estar en una categoría de Perú."""
    inicio = wikitexto[:4000]
    return bool(re.search(r"Perú|Peru", inicio) or re.search(r"\[\[Categor[ií]a:[^\]]*(Perú|peruan)", wikitexto, flags=re.I))


@dataclass
class Hallazgo:
    """Resultado de buscar el artículo de un club: `estado` es `ok`, `sin_articulo`, `desambiguacion`, `filial_sin_articulo_propio`, `no_es_club_peruano` o `no_medido`."""

    club: Club
    estado: str
    titulo: str | None = None
    articulo: Articulo | None = None
    detalle: str = ""


def es_titulo_de_filial(titulo: str) -> bool:
    palabras = fold(titulo).split()
    return bool(palabras) and (palabras[-1] == "b" or any(p in ("reserva", "reservas", "filial") for p in palabras))


def url_permanente(articulo: Articulo) -> str:
    return f"https://es.wikipedia.org/w/index.php?title={urllib.parse.quote(articulo.titulo.replace(' ', '_'))}&oldid={articulo.revid}"


def _descargar_y_validar(cliente: Cliente, clubes: list[Club], aciertos: dict[str, list[str]], descartes: dict[str, list[str]]) -> dict[str, Hallazgo]:
    """Baja el primer título de cada club (de a 8 por petición) y comprueba que sea de Perú; si no, prueba el siguiente título de ese club."""
    hallados: dict[str, Hallazgo] = {}
    cola = {c.club_key: list(aciertos.get(c.club_key, [])) for c in clubes}
    por_clave = {c.club_key: c for c in clubes}
    while True:
        titulos = sorted({ts[0] for k, ts in cola.items() if ts and k not in hallados})
        if not titulos:
            return hallados
        articulos = descargar_articulos(cliente, titulos)
        for clave, ts in cola.items():
            if clave in hallados or not ts:
                continue
            art = articulos.get(ts[0])
            if art is not None and es_club_peruano(art.wikitexto):
                hallados[clave] = Hallazgo(por_clave[clave], "ok", art.titulo, art)
            else:
                descartes[clave].append(f"{ts[0]}: " + ("no parece un club de Perú" if art is not None else "sin contenido"))
                ts.pop(0)


def descubrir(cliente: Cliente, clubes: list[Club], *, usar_busqueda: bool = False) -> list[Hallazgo]:
    """Encuentra y descarga el artículo de cada club: primero por títulos directos y, solo con `usar_busqueda`, por búsqueda de texto para los que siguen sin artículo (una petición por club).
    Lo que no existe queda registrado como tal."""
    candidatos = {c.club_key: list(CANDIDATOS.get(c.club_key) or [c.nombre]) for c in clubes}
    resueltos = resolver_titulos(cliente, [t for lista in candidatos.values() for t in lista])

    aciertos: dict[str, list[str]] = {}
    descartes: dict[str, list[str]] = defaultdict(list)

    def aceptar(club: Club, r: Resolucion, pedido: str) -> None:
        lista = aciertos.setdefault(club.club_key, [])
        if not r.existe:
            return
        if r.desambiguacion:
            descartes[club.club_key].append(f"{r.titulo}: desambiguación")
        elif club.es_filial and not es_titulo_de_filial(r.titulo or ""):
            descartes[club.club_key].append(f"{pedido} redirige a «{r.titulo}» (primer equipo)")
        elif r.titulo not in lista:
            lista.append(r.titulo)

    for club in clubes:
        for pedido in candidatos[club.club_key]:
            aceptar(club, resueltos[pedido], pedido)

    hallados = _descargar_y_validar(cliente, clubes, aciertos, descartes)

    if usar_busqueda:
        pendientes = [c for c in clubes if c.club_key not in hallados and not c.es_filial]
        encontrados: dict[str, list[str]] = {}
        ya_probados = {r.titulo for r in resueltos.values() if r.existe}
        for club in pendientes:
            try:
                encontrados[club.club_key] = [t for t in buscar_articulo(cliente, club) if titulo_se_parece(club.nombre, t) and t not in ya_probados]
            except PeticionFallida as exc:
                encontrados[club.club_key] = []
                descartes[club.club_key].append(f"la búsqueda falló: {exc}")
        if any(encontrados.values()):
            resueltos2 = resolver_titulos(cliente, [t for ts in encontrados.values() for t in ts])
            aciertos2: dict[str, list[str]] = {}
            for club in pendientes:
                lista = aciertos2.setdefault(club.club_key, [])
                for t in encontrados[club.club_key]:
                    r = resueltos2[t]
                    if r.existe and not r.desambiguacion and r.titulo not in lista:
                        lista.append(r.titulo)
            hallados.update(_descargar_y_validar(cliente, pendientes, aciertos2, descartes))

    salida = []
    for club in clubes:
        if club.club_key in hallados:
            salida.append(hallados[club.club_key])
            continue
        motivos = descartes.get(club.club_key, [])
        if any("búsqueda falló" in m for m in motivos):
            estado = "no_medido"
        elif any("redirige" in m for m in motivos):
            estado = "filial_sin_articulo_propio"
        elif any("desambiguación" in m for m in motivos):
            estado = "desambiguacion"
        elif any("no parece" in m for m in motivos):
            estado = "no_es_club_peruano"
        else:
            estado = "sin_articulo"
        salida.append(Hallazgo(club, estado, None, None, "; ".join(motivos) or f"probados: {', '.join(candidatos[club.club_key])}"))
    return salida


def guardar_hallazgos(hallazgos: list[Hallazgo], cache: Path = CACHE) -> None:
    """Un JSON por club (con el wikitexto, el `revid` y las fechas) en la caché ignorada por git."""
    cache.mkdir(parents=True, exist_ok=True)
    for h in hallazgos:
        registro = {"liga": h.club.liga, "club_key": h.club.club_key, "club": h.club.nombre, "estado": h.estado, "detalle": h.detalle}
        if h.articulo:
            a = h.articulo
            registro.update({"titulo": a.titulo, "pageid": a.pageid, "revid": a.revid, "revision": a.revision, "consultado": a.consultado, "url_permanente": url_permanente(a), "wikitexto": a.wikitexto})
        (cache / f"{h.club.liga}__{h.club.club_key}.json").write_text(json.dumps(registro, ensure_ascii=False, indent=1), encoding="utf-8")


# --- leer la plantilla del wikitexto (solo `re`) ---------------------------------------------------------------------------------------------------------------------------------

# Nombres de plantilla de fila de jugador reconocidos (plegados con `fold`). Cualquier otra plantilla con campos de nacionalidad y nombre dentro de una sección de plantilla es una variante NO reconocida.
PLANTILLAS_FILA = {"jugador de futbol", "jugador de futbol cedido", "jugador futbol", "plantilla jugador", "jugador", "futbolista", "fila jugador"}   # «cedido»: mismas columnas, para los cedidos a otro club
PLANTILLAS_FECHA = {"edad", "edad2", "fecha de nacimiento y edad", "nacimiento y edad", "fecha de nacimiento"}   # {{edad|día|mes|año}} (o con el año primero: se detecta por los 4 dígitos)
CLAVES = {
    "numero": {"num", "no", "n", "numero", "dorsal", "nº", "n°"},
    "nacionalidad": {"nat", "nac", "nacionalidad", "pais", "bandera"},
    "nombre": {"name", "nombre", "jugador"},
    "posicion": {"pos", "posicion"},
    "fecha": {"edad", "fecha", "nacimiento", "fecha nacimiento", "fecha de nacimiento", "fecha_nacimiento"},
    "origen": {"procedencia", "origen", "club", "club anterior"},
    "otros": {"cedido", "internacional", "formativo", "contrato", "nota", "notas", "extra", "capitan", "cap", "ref", "referencia", "prestamo", "cedido", "lesion", "estado", "id", "nat2", "nac2", "nacionalidad2", "nacionalidad 2", "nat 2"},
}
MESES = {"enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6, "julio": 7, "agosto": 8, "septiembre": 9, "setiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12}
SIN_DATO = re.compile(r"\{\{\s*(?:-|\?|n/d|s/d|desconocid[oa])\s*\}\}|[-—?]|n/d|s/d", re.I)   # `{{-}}`, `?`: el editor marcó que no hay dato
SECCION_PLANTILLA = re.compile(r"plantill|plantel|jugadores|equipo|n[oó]mina|squad", re.I)
SECCION_HISTORICA = re.compile(r"hist[oó]ric|goleador|asistent|m[aá]xim|leyend|ex ?jugador|futbolistas|palmar", re.I)   # listas de jugadores que no son la plantilla del año


class VarianteNoReconocida(ValueError):
    """Con `estricto=True`, una variante de la plantilla que el lector no sabe leer: falla en vez de descartarse."""


def quitar_ruido(texto: str) -> str:
    texto = re.sub(r"<!--.*?-->", "", texto, flags=re.S)
    texto = re.sub(r"<ref[^>/]*/>", "", texto)
    return re.sub(r"<ref[^>]*>.*?</ref>", "", texto, flags=re.S)


@dataclass
class PlantillaWiki:
    """Una plantilla `{{nombre|arg|clave=valor}}` encontrada en el wikitexto (las anidadas se encuentran aparte)."""

    nombre: str
    posicional: list[str]
    claves: dict[str, str]
    inicio: int
    fin: int
    crudo: str


def dividir_argumentos(cuerpo: str) -> list[str]:
    """Parte `a|b={{x|y}}|c=[[p|q]]` por las barras de primer nivel (ni las de plantillas ni las de enlaces anidados)."""
    partes: list[str] = []
    actual: list[str] = []
    en_plantilla = en_enlace = 0
    i = 0
    while i < len(cuerpo):
        par = cuerpo[i : i + 2]
        if par == "{{":
            en_plantilla += 1
            actual.append(par)
            i += 2
        elif par == "}}":
            en_plantilla -= 1
            actual.append(par)
            i += 2
        elif par == "[[":
            en_enlace += 1
            actual.append(par)
            i += 2
        elif par == "]]":
            en_enlace -= 1
            actual.append(par)
            i += 2
        elif cuerpo[i] == "|" and en_plantilla == 0 and en_enlace == 0:
            partes.append("".join(actual))
            actual = []
            i += 1
        else:
            actual.append(cuerpo[i])
            i += 1
    partes.append("".join(actual))
    return partes


def encontrar_plantillas(wikitexto: str) -> list[PlantillaWiki]:
    """Todas las plantillas del texto (también las anidadas), con su posición. Llaves sin cerrar se ignoran."""
    pila: list[int] = []
    pares: list[tuple[int, int]] = []
    i = 0
    while i < len(wikitexto) - 1:
        par = wikitexto[i : i + 2]
        if par == "{{" and wikitexto[i : i + 3] != "{{{":
            pila.append(i)
            i += 2
        elif par == "}}" and pila:
            pares.append((pila.pop(), i + 2))
            i += 2
        else:
            i += 1
    resultado = []
    for inicio, fin in sorted(pares):
        crudo = wikitexto[inicio:fin]
        argumentos = dividir_argumentos(crudo[2:-2])
        nombre = argumentos[0].strip()
        posicional: list[str] = []
        claves: dict[str, str] = {}
        for arg in argumentos[1:]:
            m = re.match(r"^\s*([^=\[\]{}]+?)\s*=(.*)$", arg, flags=re.S)
            if m:
                claves[fold(m.group(1)) or m.group(1).strip().lower()] = m.group(2).strip()
            else:
                posicional.append(arg.strip())
        resultado.append(PlantillaWiki(nombre, posicional, claves, inicio, fin, crudo))
    return resultado


def encontrar_encabezados(wikitexto: str) -> list[tuple[int, int, str]]:
    """(posición, nivel, texto) de cada encabezado `== X ==`."""
    return [(m.start(), len(m.group(1)), m.group(2).strip()) for m in re.finditer(r"^(={2,6})\s*([^=\n].*?)\s*\1[ \t]*$", wikitexto, flags=re.M)]


def cadena_de_encabezados(encabezados: list[tuple[int, int, str]], posicion: int) -> list[str]:
    """Los encabezados que contienen una posición, del más externo al más cercano."""
    cadena: list[tuple[int, str]] = []
    for pos, nivel, texto in encabezados:
        if pos > posicion:
            break
        while cadena and cadena[-1][0] >= nivel:
            cadena.pop()
        cadena.append((nivel, texto))
    return [t for _, t in cadena]


def anio_de_seccion(cadena: list[str]) -> int | None:
    """El año de la plantilla según el encabezado más cercano que hable de plantilla/jugadores/equipo y traiga un año (`Plantilla y cuerpo técnico 2026`, `Plantilla: 2026`)."""
    for texto in reversed(cadena):
        if SECCION_PLANTILLA.search(texto):
            anios = re.findall(r"\b(19\d{2}|20\d{2})\b", texto)
            if anios:
                return int(anios[-1])
    return None


def en_seccion_de_plantilla(cadena: list[str]) -> bool:
    """Alguna sección de la cadena habla de plantilla/jugadores/equipo y la más cercana no es una lista histórica (goleadores, planteles históricos...)."""
    return any(SECCION_PLANTILLA.search(t) for t in cadena) and not (cadena and SECCION_HISTORICA.search(cadena[-1]))


def clasificar_clave(clave: str) -> str | None:
    for campo, alias in CLAVES.items():
        if clave in alias:
            return campo
    return None


def texto_visible(valor: str) -> str:
    """`[[Luis Alejandro Duque|Luis Duque]]` -> `Luis Duque`; sin enlaces, comillas ni llaves."""
    valor = re.sub(r"\[\[([^\]|]*)\|([^\]]*)\]\]", r"\2", valor)
    valor = re.sub(r"\[\[([^\]]*)\]\]", r"\1", valor)
    valor = re.sub(r"\{\{[^{}]*\}\}", "", valor)
    valor = re.sub(r"'{2,}", "", valor)
    return re.sub(r"\s+", " ", valor).strip()


def destino_del_enlace(valor: str) -> str | None:
    """El título completo al que apunta el primer enlace (`[[Luis Alejandro Duque|Luis Duque]]` -> `Luis Alejandro Duque`), sin el paréntesis de desambiguación."""
    m = re.search(r"\[\[([^\]|#]+)", valor)
    return re.sub(r"\s*\([^)]*\)\s*$", "", m.group(1)).strip() if m else None


def _fecha_valida(dia: int, mes: int, anio: int) -> date | None:
    try:
        return date(anio, mes, dia)
    except ValueError:
        return None


def leer_fecha(valor: str) -> tuple[date | None, int | None, str]:
    """(fecha completa o `None`, año de nacimiento o `None`, variante). La variante es una etiqueta de forma, para contar: `plantilla_edad_dma`, `plantilla_edad_amd`, `texto_dd/mm/aaaa`, `texto_largo`,
    `solo_anio`, `edad_en_anios`, `vacia` o `no_reconocida`."""
    valor = quitar_ruido(valor).strip()
    if not valor:
        return None, None, "vacia"
    if SIN_DATO.fullmatch(valor):
        return None, None, "sin_dato_marcado"
    m = re.fullmatch(r"\{\{\s*([^|{}]+?)\s*\|\s*(\d{1,4})\s*\|\s*(\d{1,2})\s*\|\s*(\d{1,4})\s*(?:\|[^{}]*)?\}\}", valor)
    if m and fold(m.group(1)) in PLANTILLAS_FECHA:
        a, b, c = int(m.group(2)), int(m.group(3)), int(m.group(4))
        if c >= 1900 and a <= 31:
            return _fecha_valida(a, b, c), c, "plantilla_edad_dma"        # día | mes | año
        if a >= 1900 and c <= 31:
            return _fecha_valida(c, b, a), a, "plantilla_edad_amd"        # año | mes | día
        return None, None, "no_reconocida"
    m = re.fullmatch(r"(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})", valor)
    if m:
        return _fecha_valida(int(m.group(1)), int(m.group(2)), int(m.group(3))), int(m.group(3)), "texto_dd/mm/aaaa"
    m = re.fullmatch(r"(\d{1,2})\s+de\s+([a-záéíóú]+)\s+de\s+(\d{4})", valor, flags=re.I)
    if m and fold(m.group(2)) in MESES:
        return _fecha_valida(int(m.group(1)), MESES[fold(m.group(2))], int(m.group(3))), int(m.group(3)), "texto_largo"
    if re.fullmatch(r"(19|20)\d{2}", valor):
        return None, int(valor), "solo_anio"
    if re.fullmatch(r"\d{1,2}", valor):
        return None, None, "edad_en_anios"
    return None, None, "no_reconocida"


def leer_nacionalidad(valor: str) -> tuple[str | None, str]:
    """(nacionalidad o `None`, variante): `codigo_3` (`PER`), `nombre` (`Perú`), `bandera_plantilla` (`{{bandera|PER}}`), `vacia` o `no_reconocida`."""
    valor = quitar_ruido(valor).strip()
    if not valor:
        return None, "vacia"
    if SIN_DATO.fullmatch(valor):
        return None, "sin_dato_marcado"
    m = re.fullmatch(r"\{\{\s*(?:bandera|flagicon|bandera2|flag)\s*\|\s*([^|{}]+?)\s*(?:\|[^{}]*)?\}\}", valor, flags=re.I)
    if m:
        return m.group(1).strip(), "bandera_plantilla"
    if re.fullmatch(r"[A-Z]{3}", valor):
        return valor, "codigo_3"
    limpio = texto_visible(valor)
    if limpio and re.fullmatch(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ .'-]{3,40}", limpio) and "{{" not in valor:
        return limpio, "nombre"
    return None, "no_reconocida"


@dataclass
class Fila:
    """Una fila de plantilla de jugador, ya normalizada."""

    seccion: str
    anio_seccion: int | None
    plantilla: str
    claves_usadas: str
    nombre: str
    nombre_enlace: str | None
    nacionalidad: str | None
    variante_nacionalidad: str
    fecha: date | None
    anio_nacimiento: int | None
    variante_fecha: str

    @property
    def completa(self) -> bool:
        """Tiene (al menos) año de nacimiento y nacionalidad."""
        return self.anio_nacimiento is not None and self.nacionalidad is not None

    @property
    def claves_de_nombre(self) -> list[str]:
        nombres = [n for n in (self.nombre, self.nombre_enlace) if n]
        return sorted({person_key(n) for n in nombres if person_key(n)})


@dataclass
class Lectura:
    """Lo que se leyó de un artículo: filas, variantes contadas y lo que no se reconoció (a la vista, nunca descartado)."""

    filas: list[Fila] = field(default_factory=list)
    variantes: Counter = field(default_factory=Counter)
    no_reconocidas: list[str] = field(default_factory=list)
    claves_desconocidas: Counter = field(default_factory=Counter)
    encabezados_de_plantilla: list[str] = field(default_factory=list)

    def anios(self) -> Counter:
        return Counter(f.anio_seccion for f in self.filas)

    def filas_de(self, anio: int) -> list[Fila]:
        return [f for f in self.filas if f.anio_seccion == anio]


def leer_plantilla(wikitexto: str, *, estricto: bool = False) -> Lectura:
    """Lee todas las filas de jugador del artículo y las agrupa por el año del encabezado. `estricto=True` lanza `VarianteNoReconocida` ante lo que no sabe leer; si no, queda en `no_reconocidas`."""
    texto = quitar_ruido(wikitexto)
    encabezados = encontrar_encabezados(texto)
    lectura = Lectura(encabezados_de_plantilla=[t for _, _, t in encabezados if SECCION_PLANTILLA.search(t)])

    def no_reconocida(descripcion: str) -> None:
        lectura.no_reconocidas.append(descripcion)
        if estricto:
            raise VarianteNoReconocida(descripcion)

    for plantilla in encontrar_plantillas(texto):
        cadena = cadena_de_encabezados(encabezados, plantilla.inicio)
        campos: dict[str, str] = {}
        desconocidas: list[str] = []
        for clave, valor in plantilla.claves.items():
            campo = clasificar_clave(clave)
            if campo is None:
                desconocidas.append(clave)
            else:
                campos.setdefault(campo, valor)
        if fold(plantilla.nombre) not in PLANTILLAS_FILA:
            if en_seccion_de_plantilla(cadena) and "nombre" in campos and "nacionalidad" in campos:
                no_reconocida(f"plantilla «{plantilla.nombre}» con nombre y nacionalidad en «{' > '.join(cadena)}»")
            continue
        for clave in desconocidas:
            lectura.claves_desconocidas[clave] += 1
        fecha, anio, variante_fecha = leer_fecha(campos.get("fecha", ""))
        nacionalidad, variante_nat = leer_nacionalidad(campos.get("nacionalidad", ""))
        nombre = texto_visible(campos.get("nombre", ""))
        if not nombre:
            no_reconocida(f"fila sin nombre en «{' > '.join(cadena)}»: {plantilla.crudo[:80]}")
            continue
        if variante_fecha == "no_reconocida":
            no_reconocida(f"fecha no reconocida «{campos.get('fecha', '')[:60]}» en «{nombre}»")
        if variante_nat == "no_reconocida":
            no_reconocida(f"nacionalidad no reconocida «{campos.get('nacionalidad', '')[:60]}» en «{nombre}»")
        claves_usadas = "+".join(sorted(k for k in plantilla.claves if clasificar_clave(k) in ("numero", "nacionalidad", "nombre")))
        fila = Fila(" > ".join(cadena), anio_de_seccion(cadena), plantilla.nombre, claves_usadas, nombre, destino_del_enlace(campos.get("nombre", "")), nacionalidad, variante_nat, fecha, anio, variante_fecha)
        lectura.filas.append(fila)
        lectura.variantes[f"plantilla:{plantilla.nombre}[{claves_usadas}]"] += 1
        lectura.variantes[f"fecha:{variante_fecha}"] += 1
        lectura.variantes[f"nacionalidad:{variante_nat}"] += 1
    for tabla in re.finditer(r"^\{\|.*?^\|\}", texto, flags=re.M | re.S):
        cadena = cadena_de_encabezados(encabezados, tabla.start())
        cabecera = fold(tabla.group(0)[:600])
        if en_seccion_de_plantilla(cadena) and re.search(r"\b(nac|nacionalidad|pais)\b", cabecera) and re.search(r"\b(jugador|nombre)\b", cabecera):
            no_reconocida(f"tabla wiki con jugadores y nacionalidad en «{' > '.join(cadena)}»")
    return lectura


# --- cruce con nuestros jugadores -------------------------------------------------------------------------------------------------------------------------------------------------

NIVEL_EXACTO, NIVEL_DIFUSO, NIVEL_CONTENCION = 1, 2, 3
NOMBRE_NIVEL = {NIVEL_EXACTO: "exacta", NIVEL_DIFUSO: "difusa", NIVEL_CONTENCION: "contencion"}
COINCIDENCIAS_MINIMAS_CLUB = 3   # un artículo cuya plantilla no cruza con al menos 3 de nuestros jugadores del club se toma por artículo de otro club (o plantilla vieja): no se cuenta


def nivel_de_cruce(clave_nuestra: str, claves_wiki: list[str]) -> tuple[int | None, float]:
    """Cómo se parece el nombre de uno de nuestros jugadores (`person_key`: palabras plegadas y ordenadas) al de una fila de Wikipedia, con el criterio de nombres del proyecto:

    1 = misma clave; 2 = parecido de texto de al menos `FUZZY_MIN_RATIO` (0,88, el mismo umbral de `resolve_players`); 3 = contención: el nombre más corto (2 palabras o más) está entero dentro del más largo
    (`Luis Duque` dentro de `Luis Alejandro Duque`). El nivel 3 no baja ningún umbral: es una regla aparte y se informa por separado. Nunca se cruza por dorsal."""
    mejor: tuple[int | None, float] = (None, 0.0)
    palabras = set(clave_nuestra.split())
    for clave in claves_wiki:
        if clave == clave_nuestra:
            return NIVEL_EXACTO, 1.0
        ratio = difflib.SequenceMatcher(None, clave_nuestra, clave).ratio()
        if ratio >= FUZZY_MIN_RATIO:
            candidato: tuple[int | None, float] = (NIVEL_DIFUSO, ratio)
        else:
            otras = set(clave.split())
            corto, largo = (palabras, otras) if len(palabras) <= len(otras) else (otras, palabras)
            if len(corto) >= 2 and corto <= largo:
                candidato = (NIVEL_CONTENCION, len(corto) / len(largo))
            else:
                continue
        if mejor[0] is None or (candidato[0], -candidato[1]) < (mejor[0], -mejor[1]):
            mejor = candidato
    return mejor


@dataclass
class Cruce:
    jugador: JugadorNuestro
    estado: str                       # `cruzado`, `ambiguo` o `sin_candidato`
    fila: Fila | None = None
    nivel: int | None = None

    @property
    def cubierto(self) -> bool:
        """Cruzado con una fila que trae año de nacimiento y nacionalidad."""
        return self.estado == "cruzado" and self.fila is not None and self.fila.completa


def cruzar(nuestros: list[JugadorNuestro], filas: list[Fila], nivel_maximo: int = NIVEL_CONTENCION) -> list[Cruce]:
    """Cruza a nuestros jugadores de un club con las filas de su plantilla. No adivina:

    * si un jugador tiene dos o más filas candidatas en su mejor nivel, queda `ambiguo` (homónimo dudoso);
    * si dos jugadores nuestros reclaman la misma fila, gana el de nivel más fuerte y, si empatan, los dos quedan `ambiguo`."""
    claves_filas = [fila.claves_de_nombre for fila in filas]
    candidatas: dict[int, list[tuple[int, float, int]]] = {}
    for i, jugador in enumerate(nuestros):
        encontradas = []
        for j, claves in enumerate(claves_filas):
            nivel, puntaje = nivel_de_cruce(jugador.player_key, claves)
            if nivel is not None and nivel <= nivel_maximo:
                encontradas.append((nivel, puntaje, j))
        candidatas[i] = encontradas

    elegida: dict[int, tuple[int, int]] = {}      # jugador -> (fila, nivel)
    ambiguos: set[int] = set()
    for i, encontradas in candidatas.items():
        if not encontradas:
            continue
        mejor_nivel = min(n for n, _, _ in encontradas)
        del_nivel = [c for c in encontradas if c[0] == mejor_nivel]
        if len(del_nivel) > 1:
            ambiguos.add(i)
        else:
            elegida[i] = (del_nivel[0][2], mejor_nivel)

    reclamantes: dict[int, list[int]] = defaultdict(list)
    for i, (fila, _) in elegida.items():
        reclamantes[fila].append(i)
    for fila, quienes in reclamantes.items():
        if len(quienes) < 2:
            continue
        mejor = min(elegida[i][1] for i in quienes)
        ganadores = [i for i in quienes if elegida[i][1] == mejor]
        for i in quienes:
            if not (len(ganadores) == 1 and i == ganadores[0]):
                ambiguos.add(i)
                elegida.pop(i, None)

    salida = []
    for i, jugador in enumerate(nuestros):
        if i in elegida:
            fila, nivel = elegida[i]
            salida.append(Cruce(jugador, "cruzado", filas[fila], nivel))
        elif i in ambiguos:
            salida.append(Cruce(jugador, "ambiguo"))
        else:
            salida.append(Cruce(jugador, "sin_candidato"))
    return salida


# --- medir por club y por liga -------------------------------------------------------------------------------------------------------------------------------------------------


@dataclass
class ResultadoClub:
    club: Club
    hallazgo: Hallazgo
    lectura: Lectura | None = None
    plantilla: str = "sin_articulo"                # `plantilla_2026`, `plantilla_sin_anio`, `plantilla_de_otro_anio`, `sin_plantilla`, `plantilla_no_coincide` o el estado del artículo
    anios: dict = field(default_factory=dict)      # año del rótulo -> filas
    filas_usadas: int = 0
    filas_completas: int = 0
    n450: int = 0
    n_jugadores: int = 0
    cubiertos_estricto: int = 0                    # cruce exacto o difuso (>= 0,88)
    cubiertos_amplio: int = 0                      # además, contención de palabras
    ambiguos: int = 0
    sin_candidato: int = 0
    coincidencias_club: int = 0                    # cuántos de nuestros jugadores del club cruzan (exacto/difuso) con alguna fila del artículo: prueba de que es el club correcto
    # sensibilidad: si se aceptara el rótulo sin año como plantilla 2026
    cubiertos_estricto_con_sin_anio: int = 0
    cubiertos_amplio_con_sin_anio: int = 0
    sin_cruzar_nombres: list[str] = field(default_factory=list)

    @property
    def pct_estricto(self) -> float:
        return self.cubiertos_estricto / self.n450 if self.n450 else 0.0

    @property
    def pct_amplio(self) -> float:
        return self.cubiertos_amplio / self.n450 if self.n450 else 0.0


def _cubiertos(cruces: list[Cruce]) -> int:
    return sum(1 for c in cruces if c.jugador.minutos >= MINUTOS_MINIMOS and c.cubierto)


def _medir_con(jugadores: list[JugadorNuestro], filas: list[Fila]) -> tuple[int, int, int, list[Cruce]]:
    """(cubiertos con cruce estricto, cubiertos con cruce amplio, jugadores del club que cruzan, cruces amplios). Si la plantilla no cruza con al menos `COINCIDENCIAS_MINIMAS_CLUB` de nuestros jugadores no se cuenta
    ninguno: el artículo es de otro club (un homónimo) o su plantilla no es la de este equipo."""
    if not filas:
        return 0, 0, 0, []
    estricto = cruzar(jugadores, filas, NIVEL_DIFUSO)
    amplio = cruzar(jugadores, filas, NIVEL_CONTENCION)
    coincidencias = sum(1 for c in estricto if c.estado == "cruzado")
    if coincidencias < COINCIDENCIAS_MINIMAS_CLUB:
        return 0, 0, coincidencias, amplio
    return _cubiertos(estricto), _cubiertos(amplio), coincidencias, amplio


def medir_club(club: Club, hallazgo: Hallazgo, jugadores: list[JugadorNuestro], anio: int = TEMPORADA) -> ResultadoClub:
    """Cobertura de un club. La cifra principal usa solo filas cuyo rótulo de sección dice `anio`; la de sensibilidad acepta además un rótulo sin año (`Plantilla y cuerpo técnico`) si no hay ninguno con año."""
    resultado = ResultadoClub(club, hallazgo, n450=sum(1 for j in jugadores if j.minutos >= MINUTOS_MINIMOS), n_jugadores=len(jugadores), plantilla=hallazgo.estado)
    if hallazgo.articulo is None:
        return resultado
    lectura = leer_plantilla(hallazgo.articulo.wikitexto)
    resultado.lectura = lectura
    resultado.anios = {("sin año" if k is None else k): v for k, v in lectura.anios().items()}
    if not lectura.filas:
        resultado.plantilla = "sin_plantilla"
        return resultado
    filas = lectura.filas_de(anio)
    sin_anio = [f for f in lectura.filas if f.anio_seccion is None]
    resultado.plantilla = "plantilla_2026" if filas else ("plantilla_sin_anio" if sin_anio else "plantilla_de_otro_anio")
    resultado.filas_usadas = len(filas)
    resultado.filas_completas = sum(1 for f in filas if f.completa)

    resultado.cubiertos_estricto, resultado.cubiertos_amplio, resultado.coincidencias_club, amplio = _medir_con(jugadores, filas)
    if filas:
        if resultado.coincidencias_club < COINCIDENCIAS_MINIMAS_CLUB:
            resultado.plantilla = "plantilla_no_coincide"
        else:
            grandes = [c for c in amplio if c.jugador.minutos >= MINUTOS_MINIMOS]
            resultado.ambiguos = sum(1 for c in grandes if c.estado == "ambiguo")
            resultado.sin_candidato = sum(1 for c in grandes if c.estado == "sin_candidato")
            resultado.sin_cruzar_nombres = sorted(c.jugador.nombre for c in grandes if not c.cubierto)
        resultado.cubiertos_estricto_con_sin_anio, resultado.cubiertos_amplio_con_sin_anio = resultado.cubiertos_estricto, resultado.cubiertos_amplio
    elif sin_anio:
        resultado.cubiertos_estricto_con_sin_anio, resultado.cubiertos_amplio_con_sin_anio, coincidencias, _ = _medir_con(jugadores, sin_anio)
        resultado.coincidencias_club = coincidencias
        if coincidencias < COINCIDENCIAS_MINIMAS_CLUB:
            resultado.plantilla = "plantilla_sin_anio_no_coincide"
    return resultado


def medir(clubes: list[Club], jugadores: dict[tuple[str, str], list[JugadorNuestro]], hallazgos: list[Hallazgo]) -> list[ResultadoClub]:
    por_club = {h.club.club_key: h for h in hallazgos}
    return [medir_club(c, por_club[c.club_key], jugadores.get((c.liga, c.club_key), [])) for c in clubes]


@dataclass
class ResumenLiga:
    liga: str
    clubes: int
    con_articulo: int
    con_plantilla_2026: int
    clubes_sin_articulo: list[str]
    clubes_sin_plantilla: list[str]
    jugadores_450: int
    cubiertos_estricto: int
    cubiertos_amplio: int
    cubiertos_estricto_con_sin_anio: int
    cubiertos_amplio_con_sin_anio: int
    clubes_sobre_umbral_estricto: int
    clubes_sobre_umbral_amplio: int
    filas: int
    filas_completas: int
    variantes: Counter
    no_reconocidas: int
    jugadores_450_de_clubes_con_plantilla_2026: int
    revision_primera: str = ""        # fechas (de la última edición del artículo) de los clubes con plantilla 2026: la plantilla es una foto de esa fecha o anterior
    revision_ultima: str = ""
    fuera_de_rango: int = 0           # filas con año de nacimiento fuera de 1975-2012 (el rango de la validación del plan): posibles errores de Wikipedia

    @property
    def pct_estricto(self) -> float:
        return self.cubiertos_estricto / self.jugadores_450 if self.jugadores_450 else 0.0

    @property
    def pct_amplio(self) -> float:
        return self.cubiertos_amplio / self.jugadores_450 if self.jugadores_450 else 0.0

    @property
    def pct_estricto_con_sin_anio(self) -> float:
        return self.cubiertos_estricto_con_sin_anio / self.jugadores_450 if self.jugadores_450 else 0.0

    @property
    def pct_amplio_con_sin_anio(self) -> float:
        return self.cubiertos_amplio_con_sin_anio / self.jugadores_450 if self.jugadores_450 else 0.0

    @property
    def techo(self) -> float:
        """Cobertura máxima posible con lo que hay: si cada jugador de un club con plantilla 2026 estuviera cruzado."""
        return self.jugadores_450_de_clubes_con_plantilla_2026 / self.jugadores_450 if self.jugadores_450 else 0.0


def resumir(resultados: list[ResultadoClub]) -> list[ResumenLiga]:
    salida = []
    for liga in LIGAS:
        rs = [r for r in resultados if r.club.liga == liga]
        variantes: Counter = Counter()
        no_rec = 0
        for r in rs:
            if r.lectura:
                variantes.update(r.lectura.variantes)
                no_rec += len(r.lectura.no_reconocidas)
        con_plantilla = [r for r in rs if r.plantilla in ("plantilla_2026",)]
        revisiones = sorted(r.hallazgo.articulo.revision[:10] for r in con_plantilla if r.hallazgo.articulo)
        fuera = sum(1 for r in con_plantilla for f in (r.lectura.filas_de(TEMPORADA) if r.lectura else []) if f.anio_nacimiento is not None and not 1975 <= f.anio_nacimiento <= 2012)
        salida.append(
            ResumenLiga(
                liga=liga,
                clubes=len(rs),
                con_articulo=sum(1 for r in rs if r.hallazgo.articulo is not None),
                con_plantilla_2026=len(con_plantilla),
                clubes_sin_articulo=sorted(r.club.club_key for r in rs if r.hallazgo.articulo is None),
                clubes_sin_plantilla=sorted(r.club.club_key for r in rs if r.hallazgo.articulo is not None and r.plantilla != "plantilla_2026"),
                jugadores_450=sum(r.n450 for r in rs),
                cubiertos_estricto=sum(r.cubiertos_estricto for r in rs),
                cubiertos_amplio=sum(r.cubiertos_amplio for r in rs),
                cubiertos_estricto_con_sin_anio=sum(r.cubiertos_estricto_con_sin_anio for r in rs),
                cubiertos_amplio_con_sin_anio=sum(r.cubiertos_amplio_con_sin_anio for r in rs),
                clubes_sobre_umbral_estricto=sum(1 for r in rs if r.n450 and r.pct_estricto >= UMBRAL_COBERTURA),
                clubes_sobre_umbral_amplio=sum(1 for r in rs if r.n450 and r.pct_amplio >= UMBRAL_COBERTURA),
                filas=sum(r.filas_usadas for r in rs),
                filas_completas=sum(r.filas_completas for r in rs),
                variantes=variantes,
                no_reconocidas=no_rec,
                jugadores_450_de_clubes_con_plantilla_2026=sum(r.n450 for r in con_plantilla),
                revision_primera=revisiones[0] if revisiones else "",
                revision_ultima=revisiones[-1] if revisiones else "",
                fuera_de_rango=fuera,
            )
        )
    return salida


def veredicto(resumen: ResumenLiga) -> str:
    """Una frase: pasa o no el umbral del plan (60 % de los jugadores con 450 minutos o más), con el margen medido por el criterio estricto y por el amplio."""
    margen_e = (resumen.pct_estricto - UMBRAL_COBERTURA) * 100
    margen_a = (resumen.pct_amplio - UMBRAL_COBERTURA) * 100
    if resumen.pct_estricto >= UMBRAL_COBERTURA:
        estado = "PASA"
    elif resumen.pct_amplio >= UMBRAL_COBERTURA:
        estado = "PASA SOLO con el cruce amplio"
    else:
        estado = "NO PASA"
    return (
        f"{resumen.liga}: {estado} el umbral del {UMBRAL_COBERTURA:.0%}: cobertura {resumen.pct_estricto:.1%} (cruce estricto, {margen_e:+.1f} puntos) y {resumen.pct_amplio:.1%} (cruce amplio, {margen_a:+.1f} puntos) "
        f"de {resumen.jugadores_450} jugadores con {MINUTOS_MINIMOS}+ min; techo con las plantillas 2026 que existen: {resumen.techo:.1%}."
    )


# --- informe y línea de comandos -------------------------------------------------------------------------------------------------------------------------------------------------


def cargar_hallazgos(clubes: list[Club], cache: Path = CACHE) -> list[Hallazgo]:
    """Los hallazgos guardados por `guardar_hallazgos` (para medir sin red). Falla si falta un club."""
    salida = []
    for club in clubes:
        archivo = cache / f"{club.liga}__{club.club_key}.json"
        if not archivo.exists():
            raise FaltaEnCache(f"no hay hallazgo guardado de {club.club_key}: ejecutar sin --sin-red")
        r = json.loads(archivo.read_text(encoding="utf-8"))
        articulo = Articulo(r["titulo"], r["pageid"], r["revid"], r["revision"], r["consultado"], r["wikitexto"]) if r.get("wikitexto") is not None and r.get("titulo") else None
        salida.append(Hallazgo(club, r["estado"], r.get("titulo"), articulo, r.get("detalle", "")))
    return salida


def pct(parte: int, total: int) -> str:
    return f"{parte / total:.1%}" if total else "—"


def lineas_resumen(resumenes: list[ResumenLiga], resultados: list[ResultadoClub], peticiones: int) -> list[str]:
    """Salida agregada (sin datos de jugadores): la misma que va a la consola."""
    lineas = [f"Peticiones a es.wikipedia.org/w/api.php acumuladas: {peticiones} (tope {TOPE_PETICIONES})"]
    for r in resumenes:
        lineas += [
            "",
            f"== {r.liga} {TEMPORADA} ==",
            f"clubes: {r.clubes}; con artículo: {r.con_articulo}; con «Plantilla {TEMPORADA}» leída: {r.con_plantilla_2026}",
            f"filas de plantilla {TEMPORADA}: {r.filas}; con año de nacimiento y nacionalidad: {r.filas_completas} ({pct(r.filas_completas, r.filas)})",
            f"jugadores con {MINUTOS_MINIMOS}+ min: {r.jugadores_450}; cubiertos (cruce estricto): {r.cubiertos_estricto} ({pct(r.cubiertos_estricto, r.jugadores_450)}); (cruce amplio): {r.cubiertos_amplio} ({pct(r.cubiertos_amplio, r.jugadores_450)})",
            f"sensibilidad (aceptando rótulo sin año): estricto {pct(r.cubiertos_estricto_con_sin_anio, r.jugadores_450)}, amplio {pct(r.cubiertos_amplio_con_sin_anio, r.jugadores_450)}; techo: {r.techo:.1%}",
            f"clubes con cobertura >= {UMBRAL_COBERTURA:.0%}: {r.clubes_sobre_umbral_estricto} (estricto) / {r.clubes_sobre_umbral_amplio} (amplio) de {r.clubes}",
            f"última edición de los artículos con plantilla {TEMPORADA}: de {r.revision_primera or '—'} a {r.revision_ultima or '—'}; filas con año de nacimiento fuera de 1975-2012: {r.fuera_de_rango}",
            f"variantes no reconocidas: {r.no_reconocidas}",
            veredicto(r),
        ]
    estados = Counter(res.plantilla for res in resultados)
    lineas += ["", "Estado por club: " + ", ".join(f"{k}={v}" for k, v in sorted(estados.items()))]
    return lineas


def escribir_informe(resultados: list[ResultadoClub], resumenes: list[ResumenLiga], peticiones: int, carpeta: Path = INFORME) -> tuple[Path, Path]:
    """Informe privado (carpeta ignorada por git): detalle por club, nombres sin cruzar, variantes y no reconocidas. Devuelve (markdown, csv)."""
    carpeta.mkdir(parents=True, exist_ok=True)
    hoy = date.today().isoformat()
    md = carpeta / f"cobertura_plantillas_{hoy}.md"
    csv_path = carpeta / f"cobertura_plantillas_{hoy}.csv"
    columnas = [
        "liga", "club_key", "club", "estado_articulo", "titulo", "revid", "revision", "plantilla", "anios_de_seccion", "filas_2026", "filas_2026_completas", "jugadores", "jugadores_450", "cubiertos_estricto",
        "cubiertos_amplio", "pct_estricto", "pct_amplio", "ambiguos_450", "sin_candidato_450", "coincidencias_club", "url_permanente",
    ]
    with csv_path.open("w", encoding="utf-8", newline="") as fh:
        escritor = csv.writer(fh)
        escritor.writerow(columnas)
        for r in resultados:
            a = r.hallazgo.articulo
            escritor.writerow(
                [
                    r.club.liga, r.club.club_key, r.club.nombre, r.hallazgo.estado, r.hallazgo.titulo or "", a.revid if a else "", a.revision if a else "", r.plantilla,
                    ";".join(f"{k}:{v}" for k, v in sorted(r.anios.items(), key=lambda kv: str(kv[0]))), r.filas_usadas, r.filas_completas, r.n_jugadores, r.n450, r.cubiertos_estricto, r.cubiertos_amplio,
                    f"{r.pct_estricto:.3f}", f"{r.pct_amplio:.3f}", r.ambiguos, r.sin_candidato, r.coincidencias_club, url_permanente(a) if a else "",
                ]
            )
    partes = [f"# Cobertura de las plantillas de es.wikipedia (T2), {hoy}", "", "Informe PRIVADO (carpeta ignorada por git). Wikitexto bajo CC BY-SA 4.0: no se versiona.", ""]
    partes += ["```", *lineas_resumen(resumenes, resultados, peticiones), "```", ""]
    partes += ["## Variantes encontradas (todas las filas leídas del artículo, de cualquier rótulo de año)", ""]
    for resumen in resumenes:
        partes.append(f"### {resumen.liga}")
        for clave, n in sorted(resumen.variantes.items()):
            partes.append(f"- `{clave}`: {n}")
        partes.append("")
    claves_desc: Counter = Counter()
    for r in resultados:
        if r.lectura:
            claves_desc.update(r.lectura.claves_desconocidas)
    partes += ["### Claves de plantilla de jugador que el lector no usa (informativo)", ""] + [f"- `{k}`: {n}" for k, n in claves_desc.most_common()] + [""]
    partes += ["## Variantes NO reconocidas (lectura incompleta: se cuentan, no se descartan en silencio)", ""]
    hubo = False
    for r in resultados:
        if r.lectura and r.lectura.no_reconocidas:
            hubo = True
            partes.append(f"- {r.club.liga} / {r.club.club_key}: {len(r.lectura.no_reconocidas)}")
            partes += [f"  - {texto}" for texto in r.lectura.no_reconocidas[:10]]
    partes += ["- (ninguna)" if not hubo else "", "", "## Por club", ""]
    partes.append("| liga | club | artículo | plantilla | revisión | filas | 450+ | estricto | amplio | % amplio |")
    partes.append("|---|---|---|---|---|---|---|---|---|---|")
    for r in resultados:
        a = r.hallazgo.articulo
        partes.append(f"| {r.club.liga} | {r.club.club_key} | {r.hallazgo.titulo or '—'} | {r.plantilla} | {a.revision[:10] if a else '—'} | {r.filas_usadas} | {r.n450} | {r.cubiertos_estricto} | {r.cubiertos_amplio} | {r.pct_amplio:.0%} |")
    partes += ["", "## Jugadores con 450+ min sin cubrir (solo clubes con plantilla 2026 que coincide)", ""]
    for r in resultados:
        if r.sin_cruzar_nombres:
            partes.append(f"- {r.club.club_key} ({len(r.sin_cruzar_nombres)}): " + "; ".join(r.sin_cruzar_nombres))
    md.write_text("\n".join(partes) + "\n", encoding="utf-8")
    return md, csv_path


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0], formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sin-red", action="store_true", help="solo recalcula con la caché local; falla si falta algo")
    ap.add_argument("--busqueda", action="store_true", help="usa la búsqueda de texto de la API para los clubes sin artículo por título directo")
    ap.add_argument("--tope", type=int, default=TOPE_PETICIONES, help=f"tope total de peticiones (por defecto {TOPE_PETICIONES})")
    ap.add_argument("--pausa", type=float, default=PAUSA_SEGUNDOS, help=f"segundos entre peticiones (mínimo {PAUSA_SEGUNDOS})")
    args = ap.parse_args(argv)
    if args.pausa < PAUSA_SEGUNDOS:
        ap.error(f"la pausa mínima es {PAUSA_SEGUNDOS} s")

    clubes, jugadores = cargar_paquete()
    cliente = Cliente(CACHE, tope=args.tope, pausa=args.pausa, sin_red=args.sin_red)
    try:
        if args.sin_red:
            hallazgos = cargar_hallazgos(clubes)
        else:
            hallazgos = descubrir(cliente, clubes, usar_busqueda=args.busqueda)
            guardar_hallazgos(hallazgos)
    except (DetenerPorFallos, TopeAlcanzado, PeticionFallida, FaltaEnCache) as exc:
        print(f"DETENIDO: {exc} (peticiones acumuladas: {cliente.previas()})", file=sys.stderr)
        return 1
    resultados = medir(clubes, jugadores, hallazgos)
    resumenes = resumir(resultados)
    md, csv_path = escribir_informe(resultados, resumenes, cliente.previas())
    for linea in lineas_resumen(resumenes, resultados, cliente.previas()):
        print(linea)
    print(f"\nInforme privado: {md}\nDetalle por club: {csv_path}")
    no_reconocidas = sum(r.no_reconocidas for r in resumenes)
    if no_reconocidas:
        print(f"\nATENCIÓN: {no_reconocidas} variantes de plantilla NO reconocidas (ver el informe): la lectura es incompleta.", file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
