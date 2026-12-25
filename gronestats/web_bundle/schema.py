"""Contrato del bundle de servicio: tablas, columnas y claves.

El constructor (``build``) lo escribe, ``validate`` lo comprueba y la API lo lee. Un cambio de versión mayor rompe a la API:
ella rechaza un release con otra versión mayor y sigue sirviendo el anterior.

Coordenadas (verificadas con el código de Streamlit, ver ``docs/recursos-dashboard/coordenadas-y-orientacion.md``):
- ``shot_events.x``: distancia a la línea de fondo del arco que se ataca (0 = línea de gol), igual para local y visita;
  ``y`` va de 0 a 100, centrado en 50.
- ``heatmap_points.x``: dirección de ataque (0 = arco propio, 100 = arco rival).
"""

from __future__ import annotations

from dataclasses import dataclass

from gronestats.analysis.line_score import WEIGHT_COLUMNS as LINE_WEIGHT_COLUMNS
from gronestats.analysis.lines import COLUMNS as LINE_COLUMNS, SUMMARY_COLUMNS as LINE_SUMMARY_COLUMNS
from gronestats.analysis.match_forecast import COLUMNS as FORECAST_COLUMNS
from gronestats.analysis.nationality import COLUMNS as NATIONALITY_COLUMNS
from gronestats.analysis.preseason import FORECAST_COLUMNS as PRESEASON_COLUMNS, POSITION_COLUMNS as PRESEASON_POSITION_COLUMNS

# 1.1.0: data_coverage clasifica cada hueco con el registro de scrapeo y se añade team_cards.
# 1.2.0: se añade team_match_stats (estadísticas de equipo por partido para las tablas de liga). Cambios compatibles: solo añaden.
# 1.3.0: se añaden player_season (totales por jugador y temporada), player_percentiles y player_similarity (scouting). Cambios compatibles: solo añaden.
# 1.4.0: se añade team_stat_values (las estadísticas de equipo de «Team Stats» por partido, en formato largo, para comparar clubes). Cambios compatibles: solo añaden.
# 1.5.0: se añaden match_momentum (impulso por minuto) y average_positions (posición media de cada jugador en el partido) para el detalle del partido. Cambios compatibles: solo añaden.
# 1.6.0: se añade title_odds (probabilidad de campeonar fecha a fecha del Apertura, el Clausura y la acumulada). Cambios compatibles: solo añaden.
# 1.7.0: se añade final_matches (los partidos «Grand Final»: llaves de fin de año, con los penales aparte del marcador). Cambios compatibles: solo añaden.
# 1.8.0: se añade player_pairs (compañeros de equipo: minutos juntos estimados, resultados con y sin, sinergia, zona compartida; ``season`` 0 es la carrera). Cambios compatibles: solo añaden.
# 1.9.0: se añade player_stints (minutos de entrada y salida de cada jugador en cada partido: exactos con las fichas de DeChalaca o estimados con los minutos de SofaScore). Cambios compatibles: solo añaden.
# 1.10.0: player_stints gana ``yellows`` (amarillas del jugador en el partido, de la ficha de DeChalaca). Cambios compatibles: solo añaden.
# 1.11.0: shot_events gana la ubicación del tiro en la portería (``goal_mouth_y``, ``goal_mouth_z``) y player_pairs puede ganar columnas de la sinergia recalibrada. Cambios compatibles: solo añaden.
# 1.12.0: se añade match_incidents (tarjetas, cambios y goles de SofaScore por partido, con minuto efectivo y equipo) y player_stints gana el valor ``sofascore`` en ``source`` (minuto exacto por incidentes, manda sobre la ficha) y la columna ``reds`` (rojas del jugador; ``yellows`` ya existía). Cambios compatibles: solo añaden.
# 1.13.0: se añaden team_match (una fila por equipo y partido de la fase regular, con el espejo del rival, xG, xPts, penales, descanso y minutos según el marcador) y team_season (cada métrica de equipo con valor, puesto y z dentro de la liga de su temporada). Cambios compatibles: solo añaden.
# 1.14.0: se añade team_level (nivel de cada club en cada temporada según su puesto en la acumulada de esa temporada; ``teams.level`` queda como nivel de referencia). Cambios compatibles: solo añaden.
# 1.15.0: se añaden coach_matches y coaches (entrenador de cada equipo y partido, de las fichas de DeChalaca, con alias de ortografía) y goalkeeper_season (paradas de los arqueros con y sin penales). Cambios compatibles: solo añaden.
# 1.16.0: player_percentiles gana ``rank`` (puesto del jugador en su grupo, 1 = el mejor) y ``mean`` (media de la métrica en ese grupo). Cambios compatibles: solo añaden.
# 1.17.0: se añade match_stretches (tramos entre cambios y rojas de cada equipo en cada partido, con su impulso relativo y si cumplen las reglas de validez). Cambios compatibles: solo añaden.
# 1.18.0: se añaden line_combos (las mejores duplas de centrales y duplas de delanteros: partidos juntos como titulares, la métrica que ordena con su intervalo, el contraste con el equipo sin ellos y el puesto encogido) y line_coverage (qué partidos entran y cuáles quedan fuera por línea). ``season`` 0 es la carrera. Cambios compatibles: solo añaden.
# 1.19.0: line_combos gana la evidencia graduada (z, p_better) y el contraste por minutos en cancha (on_*/off_*, diferencias por 90 con su intervalo), las líneas medios (duplas) y trios, y se añade line_summary (el resultado agregado de cada línea y alcance). Cambios compatibles: solo añaden.
# 1.20.0: se añaden club_seasons (la plantilla de cada liga por temporada) y club_movements (ascensos, descensos, reposiciones, retiros y expulsiones entre Liga 1, 2 y 3). Cambios compatibles: solo añaden.
# 1.21.0: se añade club_registry (clubes sin partidos en los datos, de ``clubes_registro.csv``: id, nombre y escudo) y club_movements admite el tipo ``suspendido`` y el origen ``copa-peru``. Cambios compatibles: solo añaden.
# 1.22.0: se añade match_forecast (la predicción previa de cada partido de los torneos cortos: 1X2 y probabilidad de título antes y después, sin ver ese partido ni los posteriores). Cambios compatibles: solo añaden.
# 1.23.0: matches gana ``result_note`` (el motivo y la fuente de un resultado administrativo, de ``partidos_motivos.csv``: «<motivo> Fuente: <fuente>.», hasta 300 caracteres; nulo si el partido no tiene nota). Solo añade, pero el código nuevo exige la columna: un release 1.22.0 ya no se abre (hay que reconstruir antes de reiniciar la API).
# 1.24.0: Estadísticas de Torneo de las líneas. line_combos gana las variables nuevas por combinación (tiros, imbatidas, goles, asistencias, tiros y xG de los integrantes, on/off y proporciones del equipo),
# su z y percentil dentro de la línea y alcance, el puntaje (``score``, ``score_shrunk``), ``p_improves`` y ``rank_metric`` (el puesto viejo); ``rank`` pasa a ordenar por ``score_shrunk`` y el mínimo publicado baja a 3 partidos.
# Se añade line_weights (los pesos del puntaje de cada línea, su penalización, la validación dejando una temporada fuera y si hay señal). Añade columnas y una tabla, pero NO es
# compatible hacia atrás: la API abre todas las tablas del esquema y un release 1.23.0 no trae line_weights (hay que reconstruir antes de reiniciar la API). ``rank`` puede ser nulo
# (combinación sin datos para su puntaje) y ``order`` es la posición única que usa la API.
# 1.25.0: matches gana ``field_home_score``, ``field_away_score`` (el resultado jugado en cancha, anulado por una resolución) y ``official_home_score``, ``official_away_score`` (el resultado oficial),
# enteros anulables que van siempre juntos y quedan nulos salvo en los partidos cuyo resultado cambió una resolución (columnas ``cancha`` y ``oficial`` de ``partidos_motivos.csv``). En Liga 1
# ``home_score``/``away_score`` siguen siendo el oficial. Solo añade, pero el código nuevo exige las columnas: un release 1.24.0 ya no se abre (hay que reconstruir antes de reiniciar la API).
# 1.26.0: se añaden preseason_forecast (la simulación de la tabla final del primer torneo de una temporada que aún no empieza: una fila por club con puntos esperados y su rango del 10
# al 90 %, puesto esperado, primero, mitad de arriba y de abajo; ``analysis/preseason.py``) y preseason_positions (la probabilidad de cada club en cada puesto). Son tablas OPCIONALES
# (``OPTIONAL_TABLES``): van juntas o no van, y un release 1.25.0 sin ellas sigue abriéndose (la API responde 404 en /v1/pretemporada y la web no muestra la sección).
# 1.27.0: se añade player_nationality (una fila por jugador: sus nacionalidades conocidas en alpha2, la más frecuente, si es extranjero y cuántas temporadas y filas con dato;
# ``analysis/nationality.py``). Extranjero = sin ninguna nacionalidad peruana entre las conocidas; ``is_foreign`` es una ESTIMACIÓN (un país por fila) y es nulo sin dato. Tabla
# OPCIONAL de su propio grupo (``OPTIONAL_GROUPS``): va o no va sin depender de la pretemporada, y un release 1.26.0 sin ella sigue abriéndose. Cambios compatibles: solo añaden.
SCHEMA_VERSION = "1.27.0"
TOURNAMENTS = ("Apertura", "Clausura")  # los torneos cortos; ``standings`` agrega "Acumulada"


@dataclass(frozen=True)
class TableSpec:
    columns: tuple[str, ...]
    key: tuple[str, ...] = ()  # vacío = sin clave única


TABLES: dict[str, TableSpec] = {
    "matches": TableSpec(
        ("season", "tournament", "round_number", "match_id", "status", "home_id", "away_id", "home_score", "away_score", "date", "estadio", "ciudad", "arbitro", "result_note",
         "field_home_score", "field_away_score", "official_home_score", "official_away_score"),
        ("match_id",),
    ),
    "teams": TableSpec(("team_id", "name", "full_name", "color", "level", "stadium", "department", "region"), ("team_id",)),
    "players": TableSpec(("player_id", "name", "short_name", "position", "team_id", "photo"), ("player_id",)),
    "player_match": TableSpec(
        ("season", "match_id", "player_id", "team_id", "position", "minutesplayed", "goals", "assists", "yellowcards", "redcards", "saves", "rating"),
        ("season", "match_id", "player_id"),
    ),
    "shot_events": TableSpec(
        ("season", "match_id", "shot_id", "player_id", "team_id", "is_home", "shot_type", "situation", "body_part", "minute", "x", "y", "is_goal", "xg", "goal_mouth_y", "goal_mouth_z", "goal_mouth_zone"),
        ("season", "match_id", "shot_id"),
    ),
    "heatmap_points": TableSpec(("season", "match_id", "player_id", "team_id", "x", "y")),
    "lineups": TableSpec(("season", "match_id", "side", "team_id", "formation", "expected", "counted", "consistent", "defenders_ok"), ("season", "match_id", "side")),
    "match_importance": TableSpec(
        ("season", "tournament", "match_id", "round_number", "team_id", "matches_before", "points_before", "matches_remaining", "threshold_used", "points_needed", "lives", "band", "band_name"),
        ("season", "match_id", "team_id"),
    ),
    "title_probability": TableSpec(("season", "tournament", "match_id", "team_id", "k", "p_title", "points", "rating"), ("season", "tournament", "team_id", "k")),
    "standings": TableSpec(
        ("season", "tournament", "round_number", "team_id", "pos", "pj", "pg", "pe", "pp", "gf", "gc", "dg", "pts"),
        ("season", "tournament", "round_number", "team_id"),
    ),
    # Nivel de cada club en cada temporada (Candidato, Competitivo, Promedio, Descenso) por su puesto en la acumulada de esa temporada, con los cortes de la liga de 18 (4/4/6/4) en proporción
    # (``analysis.season_level``). ``basis`` es «final» o «parcial» (temporada en curso). ``teams.level`` es el nivel de referencia fijo (la acumulada de 2024), no el de cada año.
    "team_level": TableSpec(("season", "team_id", "level", "final_pos", "basis"), ("season", "team_id")),
    # Entrenador de cada equipo en cada partido (fase regular y final) con el cruce de las fichas de DeChalaca; ``match_rule`` es «fecha», «fecha_corrida» o «pareja_marcador». Un partido sin ficha o sin técnico no
    # tiene fila y queda declarado en ``known_gaps`` (``kind`` = coach). ``coaches`` es el catálogo (``coach_key`` agrupa las variantes de ortografía).
    "coach_matches": TableSpec(("season", "match_id", "team_id", "coach_key", "coach_name", "match_rule", "source_slug"), ("match_id", "team_id")),
    "coaches": TableSpec(("coach_key", "name"), ("coach_key",)),
    # Arqueros por temporada y equipo (``analysis.goalkeepers``): solo se atribuyen los tiros de los partidos en que el equipo usó un único arquero de 90 minutos o más; ``excluded_matches`` son los demás.
    # ``save_pct`` incluye los penales y ``np_*`` los excluye; ``saves_provider`` son las paradas que registra el proveedor (pueden diferir de las de los tiros).
    "goalkeeper_season": TableSpec(
        (
            "season", "player_id", "team_id", "matches", "minutes", "full_matches", "excluded_matches", "shots_on_target_against", "goals_against", "saves", "save_pct",
            "np_shots_on_target_against", "np_goals_against", "np_saves", "np_save_pct", "pens_faced", "pens_saved", "pens_scored", "saves_provider",
        ),
        ("season", "player_id", "team_id"),
    ),
    "venues": TableSpec(("estadio", "ciudad", "altitud_msnm", "precision", "fuente"), ("estadio", "ciudad")),
    "model_runs": TableSpec(("model", "version", "trained_on", "params", "metrics"), ("model", "version")),
    # missing = missing_from_source (SofaScore respondió 404) + pending (nunca se pidió) + failed (error) + blocked (bloqueo)
    "data_coverage": TableSpec(("season", "kind", "expected", "present", "missing", "missing_from_source", "pending", "failed", "blocked"), ("season", "kind")),
    # Estadísticas de equipo por partido, de «Team Stats» (periodo ALL), y el xG propio (suma de los tiros del equipo). Nulo = el partido no la trae.
    "team_match_stats": TableSpec(
        ("season", "match_id", "team_id", "possession", "shots", "shots_on_target", "shots_inside_box", "corners", "saves", "fouls", "passes", "accurate_passes", "tackles", "interceptions", "xg_provider", "xg"),
        ("season", "match_id", "team_id"),
    ),
    # Estadísticas de equipo por partido en formato largo (catálogo en ``analysis.team_metrics``): ``key`` es la clave de «Team Stats» o ``xgOwn`` (xG propio),
    # ``value`` el dato del equipo en ese partido y ``total`` los intentos cuando la estadística es «aciertos/intentos». Una clave que el partido no trae no tiene fila
    # (dato ausente); los ceros que SofaScore omite se completan en los partidos con detalle.
    "team_stat_values": TableSpec(("season", "match_id", "team_id", "key", "value", "total"), ("season", "match_id", "team_id", "key")),
    # Tarjetas por equipo y partido, de «Team Stats» (periodo ALL). «Player Stats» no trae tarjetas por jugador.
    "team_cards": TableSpec(("season", "match_id", "team_id", "yellow", "red"), ("season", "match_id", "team_id")),
    # Totales por jugador y temporada (ver ``analysis.player_scouting``). Nulo = la estadística no se registró ese año, no un cero.
    # ``role`` es la posición con más minutos (G, D, M, F); ``age`` es la edad al 1 de julio; ``goals`` y ``assists`` suman todo partido y ``*_timed`` solo
    # los de minutos registrados; ``minutes_detail`` y ``minutes_shots`` son los minutos de partidos con estadísticas detalladas y con mapa de tiros.
    # Cuenta todos los partidos del jugador en la temporada, la fase final (``final_matches``) incluida (desde 2026-12-21; antes solo la liga). Sin cambio de columnas.
    "player_season": TableSpec(
        (
            "season", "player_id", "team_id", "role", "age", "height", "matches", "starts", "minutes", "minutes_detail", "minutes_shots", "rating",
            "goals", "assists", "xa", "big_chances_created", "big_chances_missed", "key_passes", "crosses", "crosses_accurate", "dribbles", "dribbles_won", "dispossessed", "fouled",
            "passes", "passes_accurate", "long_balls", "long_balls_accurate", "touches", "carries", "progressive_carries", "carry_distance",
            "tackles", "tackles_won", "interceptions", "clearances", "blocks", "recoveries", "duels_won", "duels_lost", "aerials_won", "aerials_lost", "fouls",
            "saves", "goals_conceded", "saves_inside_box", "punches", "high_claims", "sweeper", "goals_timed", "assists_timed", "shots", "shots_on_target", "xg", "npxg",
        ),
        ("season", "player_id"),
    ),
    # Percentil (más alto = mejor) de cada jugador con minutos suficientes frente a los de su rol y temporada; ``value`` es la cifra sin invertir.
    "player_percentiles": TableSpec(("season", "player_id", "role", "metric", "value", "percentile", "pool", "rank", "mean"), ("season", "player_id", "metric")),
    # Los cinco jugadores más parecidos (mismo rol y temporada); ``similarity`` es 100 con un perfil idéntico.
    "player_similarity": TableSpec(("season", "player_id", "neighbor_id", "rank", "similarity"), ("season", "player_id", "rank")),
    # Impulso del partido por minuto (de SofaScore): positivo = domina el local, negativo = la visita. ``minute`` es decimal: 45,5 y 90,5 son los bloques de descuento.
    "match_momentum": TableSpec(("season", "match_id", "minute", "value"), ("season", "match_id", "minute")),
    # Posición media de cada jugador en el partido, en el sentido de ataque de su equipo (``average_x``: 0 = arco propio, 100 = arco rival), igual que ``heatmap_points``.
    # Incluye a los titulares y a los que entraron; ``points_count`` son los toques que sostienen el promedio.
    # Minutos de entrada y salida de cada jugador que jugó. ``minute_in`` es 0 para el titular y nulo si no se sabe; ``minute_out`` es nulo si jugó hasta el final; ``minutes`` son los de
    # SofaScore. ``exit_reason`` es «cambio» o «expulsion». ``source`` es «sofascore» (minuto exacto de los incidentes de SofaScore; manda donde existen), «dechalaca» (minuto exacto de la ficha) o «estimado» (deducido de los minutos: las entradas pueden errar
    # unos minutos). ``review`` marca la fila cuya ficha contradice a SofaScore (otro titular o un tiempo en cancha que no cuadra con sus minutos). ``yellows`` cuenta las amarillas de la ficha
    # (0 si la ficha no lista ninguna; nulo sin ficha o con la pareja dudosa); ``reds`` cuenta las rojas con el mismo criterio de nulo/cero: en filas «sofascore» (y en el estimado de un partido
    # con incidentes) son las rojas del jugador por ``player_id`` (red + yellowRed, también la de minuto desconocido o la de quien ya había salido en un cambio); en filas «dechalaca», 1 si ``exit_reason`` es «expulsion». ``exit_reason``
    # sigue diciendo cómo salió: una roja de minuto −5 de quien ya había salido en cambio no cambia su salida. El jugador que no jugó no tiene fila: su tarjeta solo está en ``match_incidents``.
    "player_stints": TableSpec(
        ("season", "match_id", "player_id", "team_id", "shirt_number", "is_starter", "minute_in", "minute_out", "minutes", "exit_reason", "source", "review", "yellows", "reds"),
        ("season", "match_id", "player_id"),
    ),
    # Incidentes de SofaScore (``/event/{id}/incidents``) de los partidos descargados (cobertura parcial): ``type`` es card, substitution o goal; ``class`` la clase de SofaScore (yellow, red,
    # yellowRed, regular, injury...); ``minute`` y ``added_time`` son los de la fuente (45'+8) y ``effective_minute`` su suma (nulo si ``minute`` es negativo: −5 es «minuto desconocido»; ``minute`` conserva el valor crudo); ``team_id`` sale de ``is_home``; ``player_id`` es nulo en el
    # cambio (usa ``player_in_id`` y ``player_out_id``) y en la tarjeta de un integrante del cuerpo técnico; ``assist_id`` solo en goles; ``is_staff`` es verdadero en la tarjeta sin ``player_id`` (el DT o el cuerpo técnico del equipo: no se atribuye a ningún jugador). ``seq`` es el orden en la fuente.
    "match_incidents": TableSpec(
        ("season", "match_id", "seq", "type", "class", "minute", "added_time", "effective_minute", "is_home", "team_id", "player_id", "player_in_id", "player_out_id", "assist_id", "is_staff"),
        ("season", "match_id", "seq"),
    ),
    "average_positions": TableSpec(("season", "match_id", "player_id", "team_id", "shirt_number", "position", "average_x", "average_y", "points_count", "is_starter"), ("season", "match_id", "player_id")),
    # Probabilidad de campeonar de cada equipo tras cada fecha, con el estado completo del torneo en ese momento (las probabilidades de una fecha suman 1). ``tournament`` es
    # Apertura, Clausura o Acumulada (terminar primero entre los dos torneos; sus fechas cuentan las del Apertura y luego las del Clausura); ``round`` 0 es antes del primer
    # partido y ``points`` son los de los partidos (sin sanciones). Las sanciones oficiales solo cuentan en la última fecha de un torneo terminado.
    "title_odds": TableSpec(("season", "tournament", "round", "team_id", "p_title", "points"), ("season", "tournament", "round", "team_id")),
    # Predicción previa de cada partido del Apertura y el Clausura (``analysis.match_forecast``), jugado o con fecha: el estado del torneo estrictamente antes de ``as_of`` (la fecha y
    # hora del partido; los aplazados cuentan por su fecha real y dos partidos a la misma hora no se ven), los ratings y el 1X2 de ese estado, y la probabilidad de ganar el torneo
    # antes y después (después = antes más ese partido; nulo si no se jugó). ``as_of_estimated`` marca el partido jugado sin fecha (se usa el día de su ronda). Los anulados no tienen fila.
    "match_forecast": TableSpec(tuple(FORECAST_COLUMNS), ("match_id",)),  # las columnas viven en analysis/match_forecast.py
    # Partidos «Grand Final» de la fuente: las llaves de fin de año (semifinales y final por el título o, desde 2025, la llave por el subcampeonato). No son parte de ``matches``
    # (no son de ningún torneo corto). El marcador es el del tiempo reglamentario; ``pens_*`` son los penales de la tanda, si la hubo. ``round_number`` es el de la fuente y no ordena nada.
    "final_matches": TableSpec(
        ("season", "match_id", "round_number", "status", "home_id", "away_id", "home_score", "away_score", "pens_home", "pens_away", "date", "estadio", "ciudad"),
        ("match_id",),
    ),
    # Parejas de compañeros de equipo (una fila por jugador y compañero, en las dos direcciones). ``season`` 0 es toda la carrera. ``n_with`` son los partidos en que los dos jugaron
    # 20 minutos o más y ``n_one`` los del equipo en que solo uno lo hizo, mientras los dos estaban en el club. ``pae_*`` son los puntos por partido sobre los que el Elo esperaba;
    # ``synergy`` es su diferencia (juntos menos uno solo) encogida hacia cero con su intervalo del 95 %. Los minutos juntos son una estimación (no hay minuto de los cambios).
    "player_pairs": TableSpec(
        (
            "season", "player_id", "mate_id", "team_id", "n_with", "n_one", "starts_together", "minutes_together", "share_of_player", "share_of_mate", "pts_with", "pts_one", "pae_with", "pae_one",
            "gd_with", "gd_one", "xgd_with", "xgd_one", "distance_m", "lane_gap_m", "heat_overlap", "synergy", "synergy_low", "synergy_high",
        ),
        ("season", "player_id", "mate_id"),
    ),
    # Una fila por equipo y partido jugado de la fase regular (``analysis.team_tables``). ``xga`` y los ``*_against`` son los del rival en el mismo partido; ``administrative`` marca
    # el resultado adjudicado sin partido. Nulo = el partido no trae el dato (no un cero). ``xpts`` son los puntos esperados con el xG propio y en contra; ``lead/level/trail_minutes`` los minutos
    # ganando, empatando y perdiendo (nulos si los tiros de gol no cuadran con el marcador); ``rest_days`` los días desde el partido anterior del equipo en la temporada.
    "team_match": TableSpec(
        (
            "season", "tournament", "round_number", "match_id", "date", "team_id", "opp_id", "is_home", "administrative", "gf", "ga", "points", "win", "clean_sheet",
            "xg", "xga", "npxg", "npxga", "xpts", "xg_provider", "xga_provider", "shots", "shots_against", "shots_on_target", "shots_on_target_against", "shots_inside_box", "shots_inside_box_against",
            "pens_for", "pens_against", "pen_goals_for", "pen_goals_against", "rest_days", "lead_minutes", "level_minutes", "trail_minutes",
        ),
        ("season", "match_id", "team_id"),
    ),
    # Cada métrica de equipo por temporada y torneo (Apertura, Clausura y Acumulada): ``value`` es el promedio por partido (o el total en las ``*_total``), ``rank`` el puesto en su liga (1 = mejor),
    # ``z`` la distancia a la media de esa liga en desviaciones (positivo = mejor que la media, también en las métricas donde menos es mejor) y ``pool`` los equipos con dato.
    "team_season": TableSpec(("season", "tournament", "team_id", "metric", "value", "rank", "z", "pool"), ("season", "tournament", "team_id", "metric")),
    # Tramos de cada equipo en cada partido (``analysis.stretches``): el intervalo entre dos eventos que cambian su XI (cambio o roja), en el reloj del impulso (0 a 91; 45,5 y 90,5 son los descuentos).
    # ``lineup`` son los ids de los jugadores en cancha separados por coma; ``team_momentum`` es el impulso medio del tramo desde la perspectiva del equipo (positivo = domina) y ``relative`` ese valor menos
    # el impulso medio del equipo en todo el partido. ``valid`` es verdadero si el tramo cumple las reglas (minutos exactos, sin roja, sin gol reciente, duración mínima); si no, ``reason`` dice la primera que falla.
    "match_stretches": TableSpec(
        ("season", "match_id", "team_id", "is_home", "stretch", "start", "end", "duration", "lineup", "xi_size", "exact", "team_momentum", "relative", "valid", "reason"),
        ("season", "match_id", "team_id", "stretch"),
    ),
    # Combinaciones de jugadores por línea (``analysis.lines``): ``centrales`` = dupla de centrales con 4 atrás, ``delanteros`` = dupla con exactamente 2 delanteros titulares; ``medios`` no se publica. ``player_ids`` son los ids
    # ordenados y separados por coma; ``matches`` los partidos en que todos empezaron (45 minutos o más) en la fase regular. ``metric`` es la columna que ordena (``ga_pg``: menos es mejor; ``gf_pg``: más es mejor) y ``without_*`` las cifras
    # del mismo equipo en los partidos sin la combinación; ``diff`` (con menos sin) trae su IC95 y ``distinguishable`` dice si ese intervalo no cruza el cero (si cruza, la combinación no se distingue de su equipo sin ella). ``shrunk`` acerca ``value`` a la media de la liga
    # con ``n/(n+6)`` y ``rank_metric`` se asigna por él dentro de cada temporada y línea (1 = el mejor). Desde 1.24.0 ``rank`` ordena por ``score_shrunk`` (el puntaje compuesto encogido de ``analysis.line_score``),
    # el mínimo publicado es 3 partidos juntos en todas las líneas y ``sample``/``distinguishable`` quedan solo por compatibilidad (la API ya no los usa para ordenar ni para rotular).
    "line_combos": TableSpec(tuple(LINE_COLUMNS), ("season", "line", "team_id", "player_ids")),  # las columnas viven en analysis/lines.py (una sola fuente de verdad; ver el docstring)
    # Cuántos equipo-partido de cada línea entran y por qué quedan fuera los demás (formación de 3 o 5 atrás, sin posición media, número de titulares distinto, menos de 45 minutos...).
    # Resultado agregado de cada línea y alcance (``analysis.lines.line_summary``): cuántas combinaciones concedieron menos o rindieron más que su equipo sin ellas, la media de la diferencia y del z, cuántas muestran tendencia
    # favorable (probabilidad ≥ 0,80 de ser mejores que su equipo sin ellas; sin efecto real se esperaría un 20 %) y la prueba binomial de que más de la mitad son favorables; con la versión por minutos en cancha. Combinaciones que comparten jugadores no son independientes.
    "line_summary": TableSpec(tuple(LINE_SUMMARY_COLUMNS), ("season", "line")),
    "line_coverage": TableSpec(("season", "line", "reason", "team_matches")),
    # Pesos del puntaje de las líneas (``analysis.line_score``): una fila por línea y variable, con el peso (puntos por partido por desviación, sobre la variable orientada «más es mejor»), la prior de
    # la línea base, la penalización elegida, el k del encogimiento, la desviación de la prior del «% de mejora» y la validación dejando una temporada fuera (repetida en cada fila de la línea).
    "line_weights": TableSpec(tuple(LINE_WEIGHT_COLUMNS), ("line", "variable")),
    # Plantilla de cada liga por temporada (derivada) y movimientos de clubes entre ligas (a mano, con fuente en el CSV): ascensos, descensos, reposiciones, retiros, expulsiones.
    # ``club_id`` es el team_id como texto o, si el club no lo tiene, su club_key. Solo entran los de confianza alta o media.
    "club_seasons": TableSpec(("liga", "season", "club_id", "club_key", "team_id", "name", "n_matches", "first_date", "last_date"), ("liga", "season", "club_id")),
    "club_movements": TableSpec(("club_id", "liga", "season", "tipo", "momento", "fecha", "desde_liga", "hacia_liga", "motivo", "partidos_afectados", "confianza"), ("club_id", "liga", "season", "tipo")),
    # Clubes que el validador acepta sin plantilla (recién llegados de la Copa Perú): ``crest_id`` es el id numérico del escudo como texto o nulo (la web pinta el monograma).
    "club_registry": TableSpec(("club_id", "nombre", "crest_id"), ("club_id",)),
    "known_gaps": TableSpec(("season", "kind", "scope", "reason", "source")),
    "release_log": TableSpec(("release_id", "built_at", "matches", "data_as_of"), ("release_id",)),
}

# Tablas que un release puede no traer (``validate`` las comprueba solo si están; la API crea la vista solo si existe el archivo). Van por grupos (``OPTIONAL_GROUPS``): las de un
# mismo grupo van juntas (una sin la otra no cumple el contrato) y cada grupo va o no va por su cuenta.
OPTIONAL_TABLES: dict[str, TableSpec] = {
    # Simulación de pretemporada del primer torneo (``analysis/preseason.py``): ``liga`` deja sitio a Liga 2 y 3 sin cambiar el contrato; ``in_dispute`` marca un club incluido cuya plaza está en disputa.
    "preseason_forecast": TableSpec(tuple(PRESEASON_COLUMNS), ("liga", "season", "tournament", "club_id")),
    "preseason_positions": TableSpec(tuple(PRESEASON_POSITION_COLUMNS), ("liga", "season", "tournament", "club_id", "position")),
    # Nacionalidad de cada jugador y si es extranjero (``analysis/nationality.py``); ``is_foreign`` es una estimación y es nulo sin dato.
    "player_nationality": TableSpec(tuple(NATIONALITY_COLUMNS), ("player_id",)),
}
OPTIONAL_GROUPS: dict[str, tuple[str, ...]] = {
    "preseason": ("preseason_forecast", "preseason_positions"),
    "nationality": ("player_nationality",),
}
assert sorted(name for group in OPTIONAL_GROUPS.values() for name in group) == sorted(OPTIONAL_TABLES), "cada tabla opcional va en exactamente un grupo"


def major(version: str) -> int:
    return int(str(version).split(".")[0])
