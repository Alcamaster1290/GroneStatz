"""Prueba de humo de la web con datos reales: cada página responde 200 y trae su contenido clave.

Requiere la API (127.0.0.1:8000) y la web (127.0.0.1:3000) en marcha:
    py -3.11 -m gronestats.api            # en una terminal
    cd web && npm run dev                 # en otra
    py -3.11 scripts/smoke_web.py
"""

from __future__ import annotations

import html
import re
import sys

import httpx

WEB = "http://127.0.0.1:3000"
API = "http://127.0.0.1:8000"
NOTED_WALKOVER = "w-o-fc-san-marcos-pirata-fc"  # un walkover de FC San Marcos (Liga 2 2026, 0-3) con su motivo y fuente en partidos_motivos.csv
OVERRIDDEN_MATCH = "2026-04-19-sport-huancayo-b-alianza-universidad"  # Liga 2 2026: 1-1 en cancha, 0-3 oficial por alineación indebida (cancha/oficial en partidos_motivos.csv)
ESTIMATED_XI_MATCH = "2026-12-13-ada-jaen-carlos-a-mannucci"  # Liga 2 2026: ficha con 11 titulares por club, ya con el XI estimado
ADMIN_FOOTNOTE = "(*) El resultado cambió administrativamente"  # el pie bajo las listas que muestran el resultado jugado de un partido cambiado en mesa
OVERRIDDEN_LIGA1 = 14935675  # Liga 1 2025: Ayacucho 1-0 Comerciantes Unidos suspendido; la FPF lo adjudicó 3-0 (0-3 oficial)


def visible_text(page: str) -> str:
    """Lo que ve la persona: sin scripts, estilos ni etiquetas (los atributos como href no cuentan)."""
    page = re.sub(r"<(script|style)\b.*?</\1>", " ", page, flags=re.S)
    return html.unescape(re.sub(r"<[^>]+>", " ", page))


# Estadísticas de Torneo (Alvaro, 2026-12-19): sin etiquetas de evidencia por fila ni en las notas
FORBIDDEN_STATS = re.compile(r"muestra corta|falta evidencia|distingu|tendencia|suficiente", re.I)
STATS_PATHS = {"/estadisticas", "/estadisticas?linea=medios", "/estadisticas?linea=trios&season=2026", "/estadisticas?linea=delanteros", "/liga-2/2026/estadisticas", "/liga-3/2026/estadisticas", "/liga-2/2027/estadisticas"}


STATS_ABSENT: dict[str, list[str]] = {  # lo que una página de estadísticas NO debe traer (aviso de línea sin señal, «% de mejora» que la API no publica)
    "/liga-2/2026/estadisticas": ['href="/liga-2/2027/estadisticas"'],  # 2027 (por empezar) solo es pestaña de la tabla: ni Partidos ni Estadísticas la ofrecen
    "/liga-3/2026/estadisticas": ['href="/liga-3/2027/estadisticas"'],
    "/liga-2/2026": ["Las asistencias no se registran en esta liga."],  # con la API al día, esa nota cede su lugar a los arqueros: si sale, la API corre con un código anterior (sin /porterias-a-cero)
    "/liga-3/2026": ["Las asistencias no se registran en esta liga."],
}


def stats_checks(api: httpx.Client) -> list[tuple[str, list[str]]]:
    """La pestaña «Estadísticas de Torneo»: Liga 1 con las líneas (una combinación conocida: la primera de centrales en la carrera), Liga 2 y 3 con goleadores y porterías a cero, y 2027 sin romperse.
    El aviso de la línea (`notice` de la API) aparece solo en las líneas que lo traen; «Mejora a su equipo» solo si alguna fila trae `p_improves`."""
    top = api.get("/v1/lines", params={"line": "centrales", "season": 0, "limit": 1}).json()["rows"][0]
    extra: dict[str, list[str]] = {}
    for line, path in (("centrales", "/estadisticas"), ("medios", "/estadisticas?linea=medios"), ("trios", "/estadisticas?linea=trios&season=2026"), ("delanteros", "/estadisticas?linea=delanteros")):
        params = {"line": line, "season": 2026 if line == "trios" else 0, "limit": 20}
        body = api.get("/v1/lines", params=params).json()
        notice = (body.get("notice") or "").strip()
        extra[path] = ["data-line-notice", html.escape(notice, quote=False)] if notice else []
        STATS_ABSENT[path] = ([] if notice else ["data-line-notice"]) + ([] if any(row.get("p_improves") is not None for row in body["rows"]) else ["Mejora a su equipo"])
    surname = top["players"][0]["short_name"].split()[-1] if top["players"][0]["short_name"] else top["players"][0]["name"].split()[-1]
    return [
        ("/estadisticas", ["Estadísticas de Torneo", "Duplas de centrales", "Porterías imbatidas", "Percentil", "Nota metodológica", "Cómo se calcula", "Pesos del puntaje", surname, top["team"]["name"]] + extra["/estadisticas"]),
        ("/estadisticas?linea=medios", ["Duplas de mediocampistas", "Tiros a favor por 90 min", "Asistencias de sus integrantes"] + extra["/estadisticas?linea=medios"]),
        ("/estadisticas?linea=trios&season=2026", ["Tríos de mediocampistas"] + extra["/estadisticas?linea=trios&season=2026"]),
        ("/estadisticas?linea=delanteros", ["Duplas de delanteros", "Goles de sus integrantes", "les tocaría"] + extra["/estadisticas?linea=delanteros"]),
        ("/liga-2/2026/estadisticas", ["Estadísticas de Torneo · Liga 2 2026", "Goleadores", "Porterías a cero y goles por club", "Solo cuentan los partidos jugados", "solo existen en la Liga 1"]),
        ("/liga-3/2026/estadisticas", ["Estadísticas de Torneo · Liga 3 2026", "Goleadores", "Porterías a cero y goles por club"]),
        ("/liga-2/2027/estadisticas", ["Todavía no hay estadísticas de Liga 2 2027"]),
    ]


def competition_checks(api: httpx.Client) -> tuple[list[tuple[str, list[str]]], tuple[str, ...], list[str]]:
    """Liga 2 y Liga 3: temporada (tabla, método), partidos, ficha, club, una serie y /estado. Se salta si la API no tiene competiciones (404).
    Devuelve también los fallos que no son de una página (el walkover con motivo que la API debe traer): el smoke se corre contra el release nuevo y ahí no se omite nada."""
    index = api.get("/v1/competiciones")
    if index.status_code == 404:
        print("-- competiciones: la API no tiene el bundle (404); se omiten sus comprobaciones")
        return [], (), []
    index = index.json()
    liga, season = "liga-2", next(item for item in index["ligas"] if item["liga"] == "liga-2")["temporadas"][0]["season"]
    view = api.get(f"/v1/competiciones/{liga}/{season}").json()
    club = next(g for p in view["phases"] for g in p["groups"] if g["kind"] == "tabla")["table"][0]["club"]
    rows = api.get(f"/v1/competiciones/{liga}/{season}/partidos", params={"limit": 100}).json()["rows"]
    match = next(row for row in rows if row["has_sheet"] and not row["walkover"])
    serie = next((p["phase"] for p in view["phases"] if any(g["kind"] == "serie" for g in p["groups"])), None)
    draft = ["Borrador: datos sin verificar"] if index["draft"] else []
    # una serie empatada en el global que se decidió por penales dice quién pasa y la tanda («pasa X por penales (3–1)»)
    shootout = next(((p["phase"], g["definition"]) for p in view["phases"] for g in p["groups"] if g["kind"] == "serie" and (g.get("definition") or "").startswith("por penales")), None)
    checks = [
        (f"/{liga}/{season}", ["PTS", "no incluye sanciones", "Tabla de", "Todos los partidos", "Liga 3"] + draft),
        (f"/{liga}/{season}?fase=inventada", ["PTS"]),  # una fase inválida cae a la de por defecto
        (f"/{liga}/{season}/partidos", ["Aplicar", "Siguiente →", "Partidos · "]),
        (f"/{liga}/{season}/partidos?pag=2&club={club['key']}", ["Partidos · "]),
        (f"/{liga}/{season}/partidos?fase=inventada", ["Los filtros no son válidos"]),  # la API responde 422 y la web lo explica
        (f"/{liga}/{season}/partidos/{match['slug']}", ["Goles", "Minutos en cancha", "Jugadores"]),
        (f"/{liga}/{season}/clubes/{club['key']}", ["Plantel", "Técnicos", "Partido a partido"]),
        ("/estado", ["Liga 2 y Liga 3", "Cobertura de Liga 2 y Liga 3 por temporada"]),
    ]
    # un walkover con su motivo y fuente (partidos_motivos.csv): FC San Marcos, Liga 2 2026. Se corre contra el release nuevo: si la API no lo trae, no tiene la columna o el partido no tiene nota, FALLA.
    problems: list[str] = []
    noted_path = f"/v1/competiciones/liga-2/2026/partidos/{NOTED_WALKOVER}"
    noted = api.get(noted_path)
    if noted.status_code != 200:
        problems.append(f"GET {noted_path} devolvió {noted.status_code}: el partido con motivo ya no está en el release (¿cambió el slug {NOTED_WALKOVER!r}? hay que actualizar NOTED_WALKOVER o reconstruir y reiniciar la API)")
    elif "result_note" not in noted.json():
        problems.append(f"{noted_path} no trae result_note: la API corre con un release o un código anteriores a las notas (esquema 1.4.0); reconstruir y reiniciar")
    elif not noted.json()["result_note"]:
        problems.append(f"{noted_path} trae result_note vacío: falta su fila en partidos_motivos.csv o el release no se reconstruyó con ella")
    else:
        checks.append((f"/liga-2/2026/partidos/{NOTED_WALKOVER}", ["Motivo", "FC San Marcos renunció al torneo", "Fuente: "]))
    # un partido con resultado oficial distinto del de cancha: el oficial en grande y el de cancha tachado. Mismo criterio: contra el release nuevo, si falta el campo, FALLA.
    overridden_path = f"/v1/competiciones/liga-2/2026/partidos/{OVERRIDDEN_MATCH}"
    overridden = api.get(overridden_path)
    if overridden.status_code != 200:
        problems.append(f"GET {overridden_path} devolvió {overridden.status_code}: el partido con resultado oficial ya no está en el release (¿cambió el slug {OVERRIDDEN_MATCH!r}?)")
    elif overridden.json().get("result_override") != {"field": {"home": 1, "away": 1}, "official": {"home": 0, "away": 3}}:
        problems.append(f"{overridden_path} no trae result_override 1-1 → 0-3 ({overridden.json().get('result_override')!r}): la API corre con un release o un código anteriores (esquema 1.5.0); reconstruir y reiniciar")
    else:
        checks.append((f"/liga-2/2026/partidos/{OVERRIDDEN_MATCH}", ["Resultado oficial", "0 – 3", "1 – 1", "en cancha, anulado", "Goles"]))
        # y las vistas partido a partido muestran el jugado (1 – 1) con el «*» y el pie, no el oficial
        checks.append(("/liga-2/2026/clubes/sport-huancayo-b", [ADMIN_FOOTNOTE, "1 – 1", "Partido a partido"]))
        checks.append(("/liga-2/2026/partidos?club=sport-huancayo-b", [ADMIN_FOOTNOTE, "1 – 1"]))

    # el XI estimado de Liga 2/3 (esquema 1.6.0): la API estima los 11 titulares de cada club con el orden de la ficha y la web los dibuja rotulados como estimación, sin cifra de formación
    xi_path = f"/v1/competiciones/liga-2/2026/partidos/{ESTIMATED_XI_MATCH}"
    xi = api.get(xi_path)
    if xi.status_code != 200:
        problems.append(f"GET {xi_path} devolvió {xi.status_code}: el partido del XI estimado ya no está en el release (¿cambió el slug {ESTIMATED_XI_MATCH!r}?)")
    else:
        sides = xi.json()["lineups"]
        if any(sum(player.get("est_x") is not None for player in sides[side] if player["starter"]) != 11 for side in ("home", "away")):
            problems.append(f"{xi_path} no trae 11 titulares estimados por club: la API corre con un release o un código anteriores (esquema 1.5.0); reconstruir y reiniciar")
        else:
            xi_page = f"/liga-2/2026/partidos/{ESTIMATED_XI_MATCH}"
            checks.append((xi_page, ["Alineación estimada", "Contorno discontinuo: posición estimada", "No son datos registrados ni indican una formación"]))
            STATS_ABSENT[xi_page] = ["DeChalaca", "SofaScore", "4-4-2", "4-3-3"]  # ni la fuente ni una cifra de formación
    if shootout:
        checks.append((f"/{liga}/{season}?fase={shootout[0]}", [shootout[1], "pen."]))
    if serie:
        checks.append((f"/{liga}/{season}?fase={serie}", ["Global:"]))
    return checks, (f"/{liga}/partidos", f"/{liga}/9999", "/liga-4/2025", f"/{liga}/{season}/partidos/no-existe", f"/{liga}/{season}/clubes/no-existe"), problems


def liga1_override_problems(api: httpx.Client) -> list[str]:
    """El partido de Liga 1 con resultado oficial distinto del de cancha debe traer `result_override` (esquema 1.25.0); un release o un código anteriores darían un fallo genérico en la página."""
    path = f"/v1/matches/{OVERRIDDEN_LIGA1}"
    response = api.get(path)
    if response.status_code != 200:
        return [f"GET {path} devolvió {response.status_code}: el partido con resultado oficial ya no está en el release (¿cambió el match_id {OVERRIDDEN_LIGA1}?)"]
    override = (response.json().get("match") or {}).get("result_override")
    if override != {"field": {"home": 1, "away": 0}, "official": {"home": 0, "away": 3}}:
        return [f"{path} no trae result_override 1-0 -> 0-3 ({override!r}): la API corre con un release o un código anteriores (esquema 1.25.0); reconstruir y reiniciar"]
    return []


def main() -> int:
    api = httpx.Client(base_url=API, timeout=30)
    web = httpx.Client(base_url=WEB, timeout=60, follow_redirects=True)
    release = api.get("/v1/release").json()
    season = release["seasons"][0]
    standings = api.get(f"/v1/seasons/{season}/standings", params={"tournament": "Clausura"}).json()
    leader = standings["rows"][0]
    strip = api.get(f"/v1/teams/{leader['team_id']}/seasons/{season}/matches").json()
    first_match = next(match for match in strip["tournaments"]["Clausura"] if match["result"])
    squad = api.get(f"/v1/teams/{leader['team_id']}/seasons/{season}/players").json()["players"]
    with_photo = next(player for player in squad if player["photo"])
    without_photo = next((player for player in squad if not player["photo"]), squad[-1])
    top = api.get(f"/v1/seasons/{season}/player-leaders", params={"limit": 3}).json()["categories"][0]["rows"]
    scorer, runner_up = top[0], top[1]
    forwards = api.get(f"/v1/seasons/{season}/players", params={"role": "F", "limit": 3}).json()["rows"]
    keeper = api.get(f"/v1/seasons/{season}/players", params={"role": "G", "limit": 1}).json()["rows"][0]
    defender = api.get(f"/v1/seasons/{season}/players", params={"role": "D", "sort": "minutes", "order": "desc", "limit": 1}).json()["rows"][0]
    second = standings["rows"][1]
    forward_ids = ",".join(str(player["player_id"]) for player in forwards)
    open_fixture = api.get(f"/v1/seasons/{season}/simulator", params={"tournament": "Apertura", "round": 0}).json()["remaining"][0]["match_id"]

    checks = [
        ("/", ["Por empezar", "frente a las de"]),  # la portada abre 2027 (vista previa) mientras la API no lo liste; después, la última temporada
        (f"/liga/{season}/Clausura", ["Probabilidad de campeonar", "PTS", "Efec %", "Atajadas", "Evolución de los puntos", "Reproducir"]),
        (f"/liga/{season}/Apertura?fecha=5", ["Tabla tras la fecha 5"]),
        (f"/liga/{season}/Clausura?cond=local&valores=total&orden=shots", ["Totales acumulados", "Tiros", "Sin sanciones de puntos"]),
        (f"/liga/{season}/Clausura?cond=inventada&orden=magia", ["Efec %", "Pos %"]),  # un filtro inválido cae al valor por defecto
        (f"/liga/{season}/Acumulada", ["Tabla acumulada", "Evolución de los puntos", "Clausura, partido", "Probabilidad de campeonar", "Acumulado"]),
        (f"/liga/{season}/Apertura?fecha=5&orden=shots", ["tabla tras la fecha", "Probabilidad de campeonar"]),
        (f"/equipos/{leader['team_id']}-x?season={season}&torneo=Clausura", ["Partido a partido", "Plantel", "Próximamente", "Según la altitud de la sede", "En el llano", "En la altura", "Según el rival y la importancia", "Según el nivel del rival", "Según la importancia del partido", "Estilo de juego", "Posesión", "Torneo", leader["name"]]),
        (f"/jugadores/{with_photo['player_id']}-x?season={season}", ["Mapa de tiros", "Por temporada", with_photo["name"]]),
        (f"/jugadores/{without_photo['player_id']}-x?season={season}", [without_photo["name"]]),
        (f"/jugadores/{defender['player_id']}-x?season={season}", ["Vallas invictas", "su equipo no recibió gol", "Goles recibidos con él", "Partido a partido", "Vallas", defender["name"]]),
        (f"/jugadores/{keeper['player_id']}-x?season={season}", ["Vallas invictas", "su equipo no recibió gol", keeper["name"]]),
        (f"/jugadores/{scorer['player_id']}-x?season={season}", ["Posiciones en la cancha", "Perfil de scouting", "Jugadores parecidos", "similitud", scorer["name"]]),
        (f"/jugadores?season={season}", ["Líderes de", "Ataque y juego", "Defensa y portería", "Quites", "Despejes", "Atajadas", "Vallas invictas", "Explorar jugadores", "En la transmisión", "Scouting", scorer["name"]]),
        (f"/jugadores?season={season}&valores=por90&orden=xg&min=900", ["Por 90 minutos", "xG"]),
        (f"/jugadores?season={season}&rol=G&orden=saves", ["Atajadas", "ARQ"]),
        (f"/jugadores?season={season}&q={scorer['name'].split()[0]}&min=0", [scorer["name"]]),
        (f"/jugadores?season={season}&q=zzzzzz", ["No hay jugadores con esos filtros"]),
        (f"/jugadores?season={season}&pag=2", ["← Anterior", "Siguiente →"]),
        (f"/jugadores?season=inventada&orden=magia&rol=X", ["Explorar jugadores"]),  # parámetros inválidos caen al valor por defecto
        (f"/jugadores/lista?ids={scorer['player_id']},{runner_up['player_id']}&season={season}", ["Lista corta", scorer["name"], runner_up["name"]]),
        ("/jugadores/lista", ["Todavía no marcaste a nadie"]),
        (f"/partidos?season={season}", ["Partidos · ", "Local · empate · visita", "Marcador", "Sede", "Siguiente →"]),
        (f"/partidos?season={season}&torneo=Clausura&fecha=3", ["Clausura", "fecha 3", "Goles por partido"]),
        (f"/partidos?season={season}&equipo={leader['team_id']}&cond=local&res=ganado", ["Resultado", "Ganó", "Ganó · empató · perdió", "Ir a "]),
        (f"/partidos?season={season}&equipo={leader['team_id']}&rival={second['team_id']}", ["Comparar " + leader["name"] + " con " + second["name"], "Resultado"]),
        (f"/partidos?season={season}&q=zzzzzz", ["No hay partidos con esos filtros"]),
        (f"/partidos?season={season}&estado=pendientes&orden=xg&dir=asc", ["Partidos · "]),
        (f"/partidos?season={season}&pag=2", ["← Anterior"]),
        (f"/partidos?season=inventada&torneo=Verano&equipo=x&res=mal&orden=magia", ["Partidos · ", "Marcador"]),  # parámetros inválidos caen al valor por defecto
        (f"/partidos?season={season}&altura=altura", ["Altura de la sede", "Partidos · ", "Marcador"]),
        (f"/liga/{season}/Apertura?altura=llano", ["Altura de la sede", "Solo partidos en sedes de menos de", "Sin sanciones de puntos"]),
        (f"/liga/{season}/Clausura?cond=visita&altura=altura", ["Altura de la sede", "Solo partidos en sedes de 2.000 m o más"]),
        (f"/liga/{season}/Clausura?altura=inventada", ["Efec %", "Altura de la sede"]),  # un filtro inválido cae al valor por defecto
        (f"/altura?season={season}", ["Partidos en altura", "Clubes de altura en el llano", "Clubes de llano en la altura", "G-E-D", "% de puntos", "Efecto", "sede habitual a"]),
        (f"/altura?season={season}&torneo=Apertura", ["Partidos en altura", "Clubes de altura en el llano"]),
        ("/altura?season=inventada&torneo=Verano", ["Partidos en altura", "Clubes de altura en el llano"]),  # parámetros inválidos caen al valor por defecto
        (f"/liga/{season}/Clausura", ["Todos los partidos", "Jugadores de", "Comparar a los dos primeros"]),
        # la temporada que todavía no empieza: sin tabla ni partidos, con las reglas nuevas frente a las anteriores y cada dato con su estado
        ("/liga/2027/Acumulada", ["Por empezar", "frente a las de", "Hasta 6", "2.200 minutos", "Ventanas FIFA", "Copa de la Liga", "Licencias", "Sport Boys", "Confirmado", "lo dice un documento oficial", "Todavía sin publicar", 'href="/liga/2026/Acumulada"']),
        ("/liga-2/2027", ["Por empezar", "frente a las de", "Hasta 3", "4 sub-23", "Alianza Lima B", "FC San Marcos", "lo dice un documento oficial", "Equipos filiales", 'href="/liga-2/2026"']),
        ("/liga-3/2027", ["Por empezar", "frente a las de", "5 sub-20", "Aún sin publicar", "lo dice un documento oficial", "Todavía sin publicar", 'href="/liga-3/2026"']),
        # 2027 es la selección por defecto: las raíces de Liga 2 y 3 llevan a la vista previa y 2027 es una pestaña más en las temporadas con datos
        ("/liga-2", ["Por empezar", "Alianza Lima B"]),
        ("/liga-3", ["Por empezar", "frente a las de"]),
        (f"/liga/{season}/Clausura", ['href="/liga/2027/Acumulada"']),
        # el bloque del campeón (trofeo, podio) con los 5 goleadores y 5 asistentes; en Liga 2 y 3 no se registran asistencias
        (f"/liga/{season}/Acumulada", ["Podio de la Liga 1", "Goleadores", "Asistentes", "Máximos goleadores de la Liga 1"]),
        ("/liga-2/2026", ["Podio de la Liga 2", "Goleadores", "Arqueros: porterías a cero", "Emile Franco"]),  # sin asistencias, los arqueros con más porterías a cero (el primer titular de la ficha)
        ("/liga-3/2026", ["Podio de la Liga 3", "Goleadores", "Arqueros: porterías a cero", "Fabrisio Mesías"]),
        ("/liga-2/2026", ['href="/liga-2/2027"']),
        (f"/partidos/{first_match['match_id']}", ["Partidos entre ambos", "Comparar a los dos clubes", "Fecha "]),
        ("/comparador", ["Comparador · Clubes", "Posesión"]),  # redirige a la comparación de clubes, con los dos primeros de la tabla
        (f"/comparador/clubes?season={season}&a={leader['team_id']}&b={second['team_id']}", ["Comparador · Clubes", leader["name"], second["name"], "Posesión", "Liga:", "Precisión de pases", "Portería"]),
        (f"/comparador/clubes?season={season}&a={leader['team_id']}&b={second['team_id']}&torneo=Clausura&cond=local&lado=contra", ["Lo que le hacen", "Lo que hacen los rivales", "menos es mejor"]),
        (f"/comparador/clubes?season={season}&a={leader['team_id']}", ["Elige dos clubes para compararlos"]),
        (f"/comparador/clubes?season={season}&a={leader['team_id']}&b={leader['team_id']}", ["elige dos clubes distintos"]),
        (f"/comparador/jugadores?season={season}&ids={forward_ids}", ["Comparador · Jugadores", forwards[0]["name"], forwards[2]["name"], "Percentil frente a", "Quitar"]),
        (f"/comparador/jugadores?season={season}&ids={forwards[0]['player_id']}&q={forwards[1]['name'].split()[0]}", ["Resultados de la búsqueda", "Agregar a"]),
        (f"/comparador/jugadores?season={season}&ids={forwards[0]['player_id']},{keeper['player_id']}", ["misma posición"]),
        (f"/comparador/jugadores?season={season}", ["Busca al primer jugador"]),
        (f"/equipos/{leader['team_id']}-x?season={season}&torneo=Clausura", ["Comparar con otro club"]),
        (f"/jugadores/{scorer['player_id']}-x?season={season}", ["Comparar con otro jugador"]),
        (f"/jugadores/{scorer['player_id']}-x?season={season}", ["Con quién juega", "compañeros", "Frente a sus parecidos", "Con quién comparar", "Dónde juegan", "Estadísticas por 90", "Buscar por nombre", "De tu lista corta"]),
        (f"/jugadores/{scorer['player_id']}-x?season={season}&vs=-&buscar=a&lista=1,2", ["Con quién comparar", "No hay con quién comparar todavía", "Volver a los sugeridos"]),  # elección vacía, búsqueda y lista
        (f"/jugadores/{scorer['player_id']}-x?season={season}&vs=x,0,-3&alcance=siempre&lista=zz", ["Con quién juega", "Frente a sus parecidos"]),  # parámetros inválidos caen al valor por defecto
        (f"/partidos/{first_match['match_id']}", ["Tiros y xG", "Formación declarada", "Jugadores"]),
        (f"/partidos/{first_match['match_id']}", ["Minutos en cancha", "Mismo eje de minutos que el impulso", "Entró/Salió", "cambio"]),  # minutos de entrada y salida de cada jugador, junto al impulso
        (f"/partidos/{first_match['match_id']}", ["En la transmisión", "Quién llevó el partido", "Posiciones promedio", "Todas las estadísticas", "Precisión de pases", "Arqueros", "En esta página", "media móvil"]),
        (f"/simulador?season={season}&torneo=Clausura", ["Simulador ·", "Campeón", "Partidos que falta", "Elo con altitud", "Borrar el escenario", "Sin resultados elegidos"]),
        (f"/simulador?season={season}&torneo=Apertura&fecha=0&real=1", ["Antes del torneo", "ya terminó", "Final real", "Partir de los resultados reales", "Real"]),
        (f"/simulador?season={season}&torneo=Apertura&fecha=0&m{open_fixture}=V", ["resultado elegido", "cambio frente a la base", "pp"]),
        (f"/simulador?season=inventada&torneo=Verano&fecha=-4&m1=Z", ["Simulador ·", "Campeón"]),  # parámetros inválidos caen al valor por defecto
        (f"/simulador?season={season}&torneo=Apertura&fecha=0&m999={open_fixture}", ["Campeón"]),  # una hipótesis sobre un partido que no es de la lista no rompe la página
        ("/simulador?season=2022&torneo=Llaves", ["Llaves finales", "Campeón nacional", "Semifinal", "Final", "goles", "Real"]),
        ("/simulador?season=2025&torneo=Llaves", ["Un solo equipo ganó los dos torneos", "Fase 2", "penales (4–5)", "Subcampeón"]),
        ("/simulador?season=2026&torneo=Llaves", ["Semifinal", "Ver el partido"]),  # la ida jugada enlaza a su ficha
        (f"/partidos/{OVERRIDDEN_LIGA1}", ["Resultado oficial", "0 – 3", "1 – 0", "en cancha, anulado", "Motivo"]),  # adjudicado: el oficial en grande y el de cancha tachado (cancha/oficial en partidos_motivos.csv)
        ("/equipos/33894-x?season=2025&torneo=Clausura", [ADMIN_FOOTNOTE, 'title="Resultado oficial 0 – 3"', "Partido a partido"]),  # la tira del equipo: Ayacucho FC ganó en cancha, la tabla cuenta el 0-3
        ("/partidos/17621354", ["Llaves finales 2026", "Ver las llaves finales", "Impulso", "Minutos en cancha", "En esta página"]),  # ficha de un partido de fase final: sin fecha ni importancia
        (f"/simulador?season={season}&torneo=Llaves&k_final_1=Z&k_semi1_3=L", ["Llaves finales"]),  # hipótesis inválidas no rompen la página
        (f"/liga/{season}/Clausura", ["Simular el Clausura"]),
        (f"/partidos/{first_match['match_id']}", ["Simular desde este partido"]),
        (f"/liga/{season}/Clausura?altura=altura&valores=total", ["data-best", "data-worst", "Mejor de la columna", "Peor de la columna"]),  # verde y rojo también en altura y en totales
        (f"/liga/{season}/Clausura?cond=local&altura=llano", ["data-best", "data-worst"]),
        (f"/comparador/clubes?season={season}&a={leader['team_id']}&b={second['team_id']}&cond_a=local&cond_b=visita&altura_b=llano", ["Local contra visita", "Altura de la sede", "De local", "De visita · sedes de llano", "Cada club se mide en su propio contexto"]),
        (f"/comparador/clubes?season={season}&a={leader['team_id']}&b={second['team_id']}&cond=visita", ["De visita", "Local contra visita"]),  # el enlace antiguo con cond vale para los dos clubes
        (f"/equipos/{leader['team_id']}-x?season={season}&torneo=Clausura", ["Por temporada · altitud de la sede", "Por temporada · nivel del rival", "Por temporada · importancia del partido", "Total"]),
        ("/estado", ["Cobertura por temporada", "Huecos conocidos", "Modelos", "Últimos releases"]),
    ]
    checks += stats_checks(api)
    comp_checks, comp_404, comp_problems = competition_checks(api)
    comp_problems += liga1_override_problems(api)
    comp_paths = {path for path, _ in comp_checks}
    checks += comp_checks
    failures = len(comp_problems)
    for problem in comp_problems:
        print(f"FALLA {problem}")
    for path, needles in checks:
        response = web.get(path)
        missing = [needle for needle in needles if needle not in response.text]
        if path in STATS_PATHS:  # ni etiquetas de evidencia ni fuentes de datos
            text = visible_text(response.text)
            missing += [f"(etiqueta prohibida: {found})" for found in sorted(set(FORBIDDEN_STATS.findall(text)))]
            missing += [f"(nombra la fuente: {found})" for found in sorted(set(re.findall(r"dechalaca|sofascore", text, re.I)))]
            missing += [f"(no debería traer: {needle})" for needle in STATS_ABSENT.get(path, []) if needle in response.text]
        if path in comp_paths:  # la web de competiciones no nombra ninguna fuente de datos
            named = re.findall(r"dechalaca|sofascore", visible_text(response.text), re.I)
            missing += [f"(nombra la fuente: {named[0]})"] if named else []
        ok = response.status_code == 200 and not missing
        failures += not ok
        print(f"{'OK ' if ok else 'FALLA'} {response.status_code} {path}" + (f"  -> falta: {missing}" if missing else ""))
    not_found = ("/equipos/abc", "/liga/2026/Verano", "/partidos/1", "/jugadores?season=1999", "/comparador/clubes?season=1999", "/comparador/jugadores?season=1999", "/simulador?season=1999", "/partidos/1", "/jugadores?season=2027", "/liga-2/2027/partidos", "/liga-2/9999/estadisticas", "/liga-4/2026/estadisticas") + comp_404  # 2027 no tiene jugadores ni partidos: no es una pestaña de esas páginas
    for path in not_found:
        status = web.get(path).status_code
        failures += status != 404
        print(f"{'OK ' if status == 404 else 'FALLA'} {status} {path} (debe ser 404)")
    # la antigua pestaña «Líneas» redirige (permanente) a «Estadísticas de Torneo» conservando la línea, el alcance y el mínimo
    old = httpx.get(f"{WEB}/lineas?linea=delanteros&season=2025&min=20", timeout=60, follow_redirects=False)
    moved = old.status_code == 308 and old.headers.get("location", "").endswith("/estadisticas?linea=delanteros&season=2025&min=20")
    failures += not moved
    print(f"{'OK ' if moved else 'FALLA'} {old.status_code} /lineas?linea=delanteros&season=2025&min=20 -> {old.headers.get('location')}")
    total = len(checks) + len(not_found) + len(comp_problems) + 1
    print(f"\n{total - failures} de {total} comprobaciones correctas")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
