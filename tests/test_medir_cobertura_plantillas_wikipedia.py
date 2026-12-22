"""Medición de la cobertura de las plantillas de es.wikipedia (`scripts/medir_cobertura_plantillas_wikipedia.py`, tarea T2 del plan de edad y nacionalidad de Liga 2 y 3).

Todo es sintético: wikitexto, nombres, clubes y respuestas de la API están inventados, y ninguna prueba sale a la red (una guarda automática hace fallar cualquier `urlopen`). Lo que se prueba:

* el lector reconoce cada variante de plantilla vista (nombres de campo, país como código o nombre, fecha en `{{edad}}` con día primero o año primero, texto, solo año), ignora lo comentado y falla fuerte
  (`VarianteNoReconocida`) ante una variante que no sabe leer;
* el cruce con nuestros jugadores usa el criterio de nombres del proyecto, no baja el umbral, no cruza por dorsal y deja los homónimos dudosos sin cruzar;
* el cliente de la API respeta la pausa de 4 s, `Retry-After`, la parada tras 3 fallos seguidos, el tope total y la caché.
"""

from __future__ import annotations

import difflib
import gzip
import importlib.util
import json
import sys
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "medir_cobertura_plantillas_wikipedia.py"


@pytest.fixture(scope="module")
def med():
    spec = importlib.util.spec_from_file_location("medir_cobertura_plantillas_wikipedia_under_test", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module   # las dataclasses con anotaciones diferidas lo necesitan
    spec.loader.exec_module(module)
    return module


@pytest.fixture(autouse=True)
def sin_red(monkeypatch):
    def prohibido(*args, **kwargs):
        raise AssertionError("una prueba intentó abrir la red")

    monkeypatch.setattr(urllib.request, "urlopen", prohibido)


# --- datos sintéticos ---------------------------------------------------------------------------------------------------------------------------------------------------------------


def fila(*campos: str, plantilla: str = "Jugador de fútbol") -> str:
    return "{{" + plantilla + "|" + "|".join(campos) + "}}"


ARTICULO_2026 = """\
Texto de portada del club inventado.

== Jugadores ==
=== Plantilla 2026 ===
{{Equipo de fútbol inicio |edad=sí |procedencia=sí}}
""" + "\n".join(
    [
        fila("num=1", "nat=PER", "name=[[Ana Pérez]]", "pos=POR", "edad={{edad|3|7|1999}}", "procedencia={{bandera|PER}} [[Club Uno|Uno]]"),
        fila("no=5", "nac=Perú", "nombre=[[Luis Alejandro Duque|Luis Duque]]", "edad={{edad|04|09|2002}}"),
        fila("num=7", "nat=URU", "pos=DEL", "nombre=[[Mateo Rivas]]", "edad={{edad|2001|11|23}}"),
        fila("num=9", "nat={{bandera|ARG}}", "nombre=Bruno Salas", "edad=23/11/2000"),
        fila("num=10", "nac=PER", "nombre=Cesar Vera", "edad=7 de marzo de 1998"),
        fila("num=11", "nac=PER", "nombre=Diego Mora", "edad=2003"),
        fila("num=12", "nac=PER", "nombre=Ever Gil", "edad={{-}}"),
        fila("num=13", "nac=PER", "nombre=Fabio Ruiz", "edad="),
        fila("num=14", "nac=PER", "nombre=Gino Paz", "edad=24"),
        fila("num=15", "nombre=Hugo Lara", "edad={{edad|1|1|2000}}"),
        fila("num=16", "nat=PER", "nombre=Ivan Solis", "edad={{edad|9|9|1999}}", "cedido={{bandera|PER}} [[Club Dos|Dos]]", plantilla="Jugador de fútbol cedido"),
        fila("n=17", "nat=PER", "jugador=Juan Toro", "edad={{edad|1|2|1997}}", plantilla="jugador de fútbol"),
    ]
) + """
{{Equipo de fútbol fin}}

=== Cuerpo técnico ===
Texto sin jugadores.
"""


@pytest.fixture(scope="module")
def lectura(med):
    return med.leer_plantilla(ARTICULO_2026)


def por_nombre(lectura, nombre):
    return next(f for f in lectura.filas if f.nombre == nombre)


# --- lector: cada variante -------------------------------------------------------------------------------------------------------------------------------------------------------


def test_lee_doce_filas_en_el_rotulo_2026_y_nada_queda_sin_reconocer(lectura):
    assert len(lectura.filas) == 12
    assert {f.anio_seccion for f in lectura.filas} == {2026}
    assert lectura.no_reconocidas == []


def test_variante_nat_name_y_fecha_con_dia_primero(lectura):
    f = por_nombre(lectura, "Ana Pérez")
    assert (f.nacionalidad, f.variante_nacionalidad) == ("PER", "codigo_3")
    assert (f.fecha, f.anio_nacimiento, f.variante_fecha) == (date(1999, 7, 3), 1999, "plantilla_edad_dma")
    assert f.completa and f.claves_usadas == "name+nat+num"


def test_variante_nac_nombre_pais_con_nombre_y_numeros_con_cero(lectura):
    f = por_nombre(lectura, "Luis Duque")
    assert (f.nacionalidad, f.variante_nacionalidad) == ("Perú", "nombre")
    assert f.fecha == date(2002, 9, 4)
    assert f.nombre_enlace == "Luis Alejandro Duque"          # el destino del enlace trae el nombre completo, útil para el cruce
    assert f.claves_de_nombre == sorted({"duque luis", "alejandro duque luis"})


def test_fecha_con_el_anio_primero_y_formas_de_texto(lectura):
    assert (por_nombre(lectura, "Mateo Rivas").fecha, por_nombre(lectura, "Mateo Rivas").variante_fecha) == (date(2001, 11, 23), "plantilla_edad_amd")
    assert (por_nombre(lectura, "Bruno Salas").fecha, por_nombre(lectura, "Bruno Salas").variante_fecha) == (date(2000, 11, 23), "texto_dd/mm/aaaa")
    assert (por_nombre(lectura, "Cesar Vera").fecha, por_nombre(lectura, "Cesar Vera").variante_fecha) == (date(1998, 3, 7), "texto_largo")


def test_nacionalidad_con_plantilla_bandera(lectura):
    f = por_nombre(lectura, "Bruno Salas")
    assert (f.nacionalidad, f.variante_nacionalidad) == ("ARG", "bandera_plantilla")


def test_solo_anio_cuenta_como_completo_pero_la_edad_en_anios_no(lectura):
    solo_anio = por_nombre(lectura, "Diego Mora")
    assert (solo_anio.fecha, solo_anio.anio_nacimiento, solo_anio.variante_fecha) == (None, 2003, "solo_anio") and solo_anio.completa
    edad = por_nombre(lectura, "Gino Paz")
    assert (edad.anio_nacimiento, edad.variante_fecha) == (None, "edad_en_anios") and not edad.completa   # una edad deja dos años de nacimiento posibles


def test_sin_dato_marcado_vacio_y_sin_nacionalidad_no_son_completos_y_no_se_inventan(lectura):
    for nombre, variante in [("Ever Gil", "sin_dato_marcado"), ("Fabio Ruiz", "vacia")]:
        f = por_nombre(lectura, nombre)
        assert f.variante_fecha == variante and f.anio_nacimiento is None and not f.completa
    sin_nat = por_nombre(lectura, "Hugo Lara")
    assert sin_nat.variante_nacionalidad == "vacia" and sin_nat.nacionalidad is None and not sin_nat.completa


def test_variantes_de_nombre_de_plantilla_cedido_y_minusculas(lectura):
    cedido = por_nombre(lectura, "Ivan Solis")
    assert cedido.plantilla == "Jugador de fútbol cedido" and cedido.completa
    minusculas = por_nombre(lectura, "Juan Toro")
    assert minusculas.plantilla == "jugador de fútbol" and minusculas.nombre == "Juan Toro" and minusculas.claves_usadas == "jugador+n+nat"


def test_las_variantes_quedan_contadas(lectura):
    assert lectura.variantes["fecha:plantilla_edad_dma"] == 5
    assert lectura.variantes["fecha:plantilla_edad_amd"] == 1
    assert lectura.variantes["nacionalidad:codigo_3"] + lectura.variantes["nacionalidad:nombre"] + lectura.variantes["nacionalidad:bandera_plantilla"] == 11
    assert lectura.variantes["plantilla:Jugador de fútbol[name+nat+num]"] == 1
    assert lectura.variantes["plantilla:Jugador de fútbol[nac+no+nombre]"] == 1


# --- lector: secciones, años y comentarios ------------------------------------------------------------------------------------------------------------------------------


def test_el_ano_sale_del_encabezado_y_lo_comentado_no_cuenta(med):
    texto = """
== Jugadores ==
=== Plantilla y cuerpo técnico 2025 ===
{{Jugador de fútbol|num=1|nat=PER|name=[[Uno Prueba]]|edad={{edad|1|1|1990}}}}
=== Plantilla: 2026 ===
{{Jugador de fútbol|num=2|nat=PER|name=[[Dos Prueba]]|edad={{edad|2|2|1991}}}}
=== Plantilla y cuerpo técnico ===
{{Jugador de fútbol|num=3|nat=PER|name=[[Tres Prueba]]|edad={{edad|3|3|1992}}}}
<!--
=== Plantilla 2027 ===
{{Jugador de fútbol|num=4|nat=PER|name=[[Cuatro Prueba]]|edad={{edad|4|4|1993}}}}
-->
"""
    lec = med.leer_plantilla(texto)
    assert {f.nombre: f.anio_seccion for f in lec.filas} == {"Uno Prueba": 2025, "Dos Prueba": 2026, "Tres Prueba": None}
    assert [f.nombre for f in lec.filas_de(2026)] == ["Dos Prueba"]


def test_articulo_sin_tabla_no_inventa_filas(med):
    lec = med.leer_plantilla("== Jugadores ==\n{{AP|Categoría:Futbolistas del Club Inventado}}\n== Palmarés ==\n* algo\n")
    assert lec.filas == [] and lec.no_reconocidas == []


# --- lector: lo que no reconoce falla fuerte ------------------------------------------------------------------------------------------------------------------------------


PLANTILLA_AJENA = "== Plantilla 2026 ==\n{{Fila de plantel|nat=PER|nombre=[[Ana Pérez]]|edad={{edad|1|1|2000}}}}\n"


def test_plantilla_de_fila_desconocida_se_cuenta_y_en_modo_estricto_lanza(med):
    lec = med.leer_plantilla(PLANTILLA_AJENA)
    assert lec.filas == [] and len(lec.no_reconocidas) == 1 and "Fila de plantel" in lec.no_reconocidas[0]
    with pytest.raises(med.VarianteNoReconocida, match="Fila de plantel"):
        med.leer_plantilla(PLANTILLA_AJENA, estricto=True)


def test_fecha_y_nacionalidad_ilegibles_no_se_descartan_en_silencio(med):
    texto = "== Plantilla 2026 ==\n" + fila("num=1", "nat=PER", "nombre=Ana Prueba", "edad=hace unos años") + "\n" + fila("num=2", "nat={{rara|x}}", "nombre=Beto Prueba", "edad={{edad|1|1|2000}}") + "\n"
    lec = med.leer_plantilla(texto)
    assert len(lec.filas) == 2                          # las filas se conservan...
    assert [f.variante_fecha for f in lec.filas][0] == "no_reconocida" and not lec.filas[0].completa
    assert [f.variante_nacionalidad for f in lec.filas][1] == "no_reconocida" and not lec.filas[1].completa
    assert len(lec.no_reconocidas) == 2                 # ...y lo ilegible queda a la vista
    with pytest.raises(med.VarianteNoReconocida):
        med.leer_plantilla(texto, estricto=True)


def test_tabla_wiki_con_jugadores_en_la_plantilla_es_variante_nueva_pero_en_goleadores_historicos_no(med):
    tabla = "{| class=wikitable\n! Nº !! Nac !! Jugador\n|-\n| 1 || PER || Ana Pérez\n|}\n"
    assert len(med.leer_plantilla("== Plantilla 2026 ==\n" + tabla).no_reconocidas) == 1
    assert med.leer_plantilla("== Jugadores ==\n=== Goleadores históricos ===\n" + tabla).no_reconocidas == []


def test_dividir_argumentos_respeta_plantillas_y_enlaces_anidados(med):
    assert med.dividir_argumentos("a|b={{x|y}}|c=[[p|q]]|d") == ["a", "b={{x|y}}", "c=[[p|q]]", "d"]
    plantillas = med.encontrar_plantillas("{{Jugador de fútbol|nombre=[[A|B]]|edad={{edad|1|2|2000}}}}")
    assert [p.nombre for p in plantillas] == ["Jugador de fútbol", "edad"]
    assert plantillas[0].claves == {"nombre": "[[A|B]]", "edad": "{{edad|1|2|2000}}"}


# --- cruce con nuestros jugadores ----------------------------------------------------------------------------------------------------------------------------------------------


def nuestro(med, nombre, minutos=900, club="club-x"):
    return med.JugadorNuestro(club, med.person_key(nombre), nombre, minutos)


def fila_wiki(med, nombre, enlace=None, anio=2000, nat="PER", plantilla_anio=2026):
    return med.Fila("Plantilla 2026", plantilla_anio, "Jugador de fútbol", "nat+nombre", nombre, enlace, nat, "codigo_3" if nat else "vacia", None, anio, "solo_anio" if anio else "vacia")


def test_cruce_exacto_difuso_y_contencion_con_el_criterio_del_proyecto(med):
    ours = [nuestro(med, "Pérez, Ana"), nuestro(med, "Mateo Riivas"), nuestro(med, "Luis David Duque")]
    rows = [fila_wiki(med, "Ana Pérez"), fila_wiki(med, "Mateo Rivas"), fila_wiki(med, "Luis Duque", "Luis David Duque Gómez")]
    cruces = med.cruzar(ours, rows)
    assert [(c.estado, c.nivel) for c in cruces] == [("cruzado", 1), ("cruzado", 2), ("cruzado", 3)]
    assert med.FUZZY_MIN_RATIO == 0.88
    assert difflib.SequenceMatcher(None, ours[1].player_key, med.person_key("Mateo Rivas")).ratio() >= med.FUZZY_MIN_RATIO


def test_el_cruce_estricto_deja_fuera_la_contencion(med):
    cruces = med.cruzar([nuestro(med, "Luis David Duque")], [fila_wiki(med, "Luis Duque", "Luis David Duque Gómez")], nivel_maximo=med.NIVEL_DIFUSO)
    assert cruces[0].estado == "sin_candidato"          # ni siquiera la contención rescata un nombre al cruzar de forma estricta


def test_no_se_baja_el_umbral_nombres_parecidos_pero_distintos_no_cruzan(med):
    a, b = nuestro(med, "Carlos Ramirez"), fila_wiki(med, "Carlos Ramos")
    assert difflib.SequenceMatcher(None, a.player_key, med.person_key("Carlos Ramos")).ratio() < med.FUZZY_MIN_RATIO
    assert med.cruzar([a], [b])[0].estado == "sin_candidato"


def test_una_palabra_comun_no_basta_para_la_contencion(med):
    assert med.cruzar([nuestro(med, "Perez")], [fila_wiki(med, "Ana Perez Soto")])[0].estado == "sin_candidato"
    assert med.cruzar([nuestro(med, "Ana Torres")], [fila_wiki(med, "Ana Perez")])[0].estado == "sin_candidato"


def test_nunca_se_cruza_por_dorsal(med):
    assert not hasattr(med.JugadorNuestro, "shirt") and "dorsal" not in med.JugadorNuestro.__dataclass_fields__
    assert not hasattr(med.Fila, "numero") and "numero" not in med.Fila.__dataclass_fields__
    # mismo "dorsal" imaginario, nombres sin relación: no hay cruce
    assert med.cruzar([nuestro(med, "Oscar Quiroga")], [fila_wiki(med, "Pedro Juarez")])[0].estado == "sin_candidato"


def test_homonimos_dos_filas_del_mismo_nombre_dejan_al_jugador_sin_cruzar(med):
    cruces = med.cruzar([nuestro(med, "Luis Pérez")], [fila_wiki(med, "Luis Pérez", anio=1995), fila_wiki(med, "Pérez Luis", anio=2003)])
    assert cruces[0].estado == "ambiguo" and not cruces[0].cubierto


def test_homonimos_dos_jugadores_nuestros_reclaman_la_misma_fila_quedan_sin_cruzar(med):
    cruces = med.cruzar([nuestro(med, "Luis Pérez"), nuestro(med, "Pérez, Luis")], [fila_wiki(med, "Luis Pérez")])
    assert [c.estado for c in cruces] == ["ambiguo", "ambiguo"]


def test_si_uno_reclama_con_nivel_mas_fuerte_ese_se_queda_la_fila(med):
    cruces = med.cruzar([nuestro(med, "Luis Duque"), nuestro(med, "Luis David Duque")], [fila_wiki(med, "Luis Duque", "Luis David Duque Gómez")])
    # «Luis Duque» cruza exacto; «Luis David Duque» solo por contención con la misma fila: queda sin cruzar en vez de repetir la fila
    assert [(c.estado, c.nivel) for c in cruces] == [("cruzado", 1), ("ambiguo", None)]


def test_cubierto_exige_anio_y_nacionalidad(med):
    cruces = med.cruzar([nuestro(med, "Ana Pérez"), nuestro(med, "Beto Gómez"), nuestro(med, "Carla Ríos")], [fila_wiki(med, "Ana Pérez"), fila_wiki(med, "Beto Gómez", nat=None), fila_wiki(med, "Carla Ríos", anio=None)])
    assert [c.estado for c in cruces] == ["cruzado"] * 3
    assert [c.cubierto for c in cruces] == [True, False, False]


# --- cobertura por club y por liga ----------------------------------------------------------------------------------------------------------------------------------------


def hallazgo(med, wikitexto, club=None, estado="ok"):
    club = club or med.Club("liga-2", "club-x", "Club X")
    art = med.Articulo("Club X", 11, 222, "2026-12-01T10:00:00Z", "2026-12-22", wikitexto) if wikitexto is not None else None
    return med.Hallazgo(club, estado if art else "sin_articulo", art.titulo if art else None, art)


NUESTROS = ["Ana Pérez", "Luis Alejandro Duque Gil Ramos", "Mateo Rivas", "Bruno Salas", "Cesar Vera", "Diego Mora", "Zeta Inventado"]


def jugadores_del_club(med, minutos=None):
    minutos = minutos or [900, 900, 900, 900, 900, 900, 900]
    return [nuestro(med, n, m) for n, m in zip(NUESTROS, minutos)]


def test_cobertura_del_club_con_plantilla_2026(med):
    res = med.medir_club(med.Club("liga-2", "club-x", "Club X"), hallazgo(med, ARTICULO_2026), jugadores_del_club(med, [900, 900, 900, 900, 900, 900, 200]))
    assert res.plantilla == "plantilla_2026" and res.filas_usadas == 12
    assert res.n450 == 6 and res.n_jugadores == 7
    # Duque entra solo por contención; Diego Mora tiene solo el año y cuenta; los demás cruzan exacto
    assert (res.cubiertos_estricto, res.cubiertos_amplio) == (5, 6)
    assert res.coincidencias_club == 5


def test_un_jugador_con_menos_de_450_minutos_no_entra_en_el_denominador_ni_en_los_cubiertos(med):
    res = med.medir_club(med.Club("liga-2", "club-x", "Club X"), hallazgo(med, ARTICULO_2026), jugadores_del_club(med, [449, 450, 900, 900, 900, 900, 900]))
    assert res.n450 == 6 and res.cubiertos_amplio == 5


def test_articulo_de_otro_club_o_plantilla_ajena_no_suma_cobertura(med):
    ajenos = [nuestro(med, f"Persona{i} Apellido{i}") for i in range(10)]
    res = med.medir_club(med.Club("liga-2", "club-x", "Club X"), hallazgo(med, ARTICULO_2026), ajenos)
    assert res.plantilla == "plantilla_no_coincide" and res.cubiertos_estricto == res.cubiertos_amplio == 0


def test_dos_coincidencias_accidentales_no_bastan_para_aceptar_el_articulo(med):
    ours = [nuestro(med, "Ana Pérez"), nuestro(med, "Mateo Rivas")] + [nuestro(med, f"Persona{i} Apellido{i}") for i in range(10)]
    res = med.medir_club(med.Club("liga-2", "club-x", "Club X"), hallazgo(med, ARTICULO_2026), ours)
    assert res.coincidencias_club == 2 < med.COINCIDENCIAS_MINIMAS_CLUB and res.plantilla == "plantilla_no_coincide" and res.cubiertos_estricto == 0


def test_plantilla_de_otro_anio_sin_anio_y_sin_tabla(med):
    club = med.Club("liga-2", "club-x", "Club X")
    ours = jugadores_del_club(med)
    vieja = ARTICULO_2026.replace("Plantilla 2026", "Plantilla 2025")
    res = med.medir_club(club, hallazgo(med, vieja), ours)
    assert res.plantilla == "plantilla_de_otro_anio" and res.cubiertos_estricto == 0
    sin_anio = ARTICULO_2026.replace("Plantilla 2026", "Plantilla y cuerpo técnico")
    res = med.medir_club(club, hallazgo(med, sin_anio), ours)
    assert res.plantilla == "plantilla_sin_anio" and res.cubiertos_amplio == 0          # la cifra principal exige el rótulo con el año...
    assert res.cubiertos_amplio_con_sin_anio == 6 and res.cubiertos_estricto_con_sin_anio == 5   # ...y la sensibilidad lo cuenta aparte
    res = med.medir_club(club, hallazgo(med, "== Jugadores ==\n{{AP|Categoría:Futbolistas del Club X}}\n"), ours)
    assert res.plantilla == "sin_plantilla"
    res = med.medir_club(club, hallazgo(med, None), ours)
    assert res.plantilla == "sin_articulo" and res.n450 == 7


def test_resumen_por_liga_umbral_y_veredicto(med):
    c2 = med.Club("liga-2", "club-x", "Club X")
    c3 = med.Club("liga-3", "club-y", "Club Y")
    resultados = [
        med.medir_club(c2, hallazgo(med, ARTICULO_2026, c2), jugadores_del_club(med)),
        med.medir_club(c3, hallazgo(med, None, c3), [nuestro(med, "Persona Sola", 800, "club-y")]),
    ]
    liga2, liga3 = med.resumir(resultados)
    assert (liga2.jugadores_450, liga2.cubiertos_estricto, liga2.cubiertos_amplio) == (7, 5, 6)
    assert round(liga2.pct_estricto, 3) == round(5 / 7, 3) and liga2.clubes_sobre_umbral_estricto == 1
    assert liga2.revision_primera == liga2.revision_ultima == "2026-12-01" and liga2.fuera_de_rango == 0
    assert (liga3.jugadores_450, liga3.cubiertos_amplio, liga3.clubes_sin_articulo) == (1, 0, ["club-y"])
    assert "PASA el umbral" in med.veredicto(liga2)
    assert "NO PASA" in med.veredicto(liga3)


def test_el_resumen_de_consola_no_lleva_nombres_de_jugadores(med, tmp_path):
    c2 = med.Club("liga-2", "club-x", "Club X")
    resultados = [med.medir_club(c2, hallazgo(med, ARTICULO_2026, c2), jugadores_del_club(med))]
    resumenes = med.resumir(resultados)
    texto = "\n".join(med.lineas_resumen(resumenes, resultados, 12))
    assert "Zeta Inventado" not in texto and "Ana" not in texto
    md, csv_path = med.escribir_informe(resultados, resumenes, 12, tmp_path)
    assert md.exists() and csv_path.exists()
    assert "Zeta Inventado" in md.read_text(encoding="utf-8")            # el detalle privado sí lista a quien quedó sin cubrir


# --- paquete de competiciones (sintético) ---------------------------------------------------------------------------------------------------------------------------------


def test_cargar_paquete_suma_minutos_de_2026_y_distingue_ligas(med, tmp_path):
    pd.DataFrame({"club_key": ["club-a", "club-b", "club-c"], "name": ["Club A", "Club B", "Club C"]}).to_parquet(tmp_path / "teams.parquet")
    pd.DataFrame({"liga": ["liga-2", "liga-3", "liga-2"], "season": [2026, 2026, 2025], "club_key": ["club-a", "club-b", "club-c"]}).to_parquet(tmp_path / "group_teams.parquet")
    pd.DataFrame({"match_id": [1, 2, 3], "liga": ["liga-2", "liga-2", "liga-3"], "season": [2026, 2026, 2026]}).to_parquet(tmp_path / "matches.parquet")
    pd.DataFrame(
        {
            "match_id": [1, 2, 3, 1],
            "club_key": ["club-a", "club-a", "club-b", "club-a"],
            "player_key": ["ana perez", "ana perez", "luis duque", "beto gomez"],
            "player": ["Ana Pérez", "Ana Pérez", "Luis Duque", "Beto Gómez"],
            "minutes": pd.array([90, 360, 90, None], dtype="Int64"),
        }
    ).to_parquet(tmp_path / "lineups.parquet")
    clubes, jugadores = med.cargar_paquete(tmp_path)
    assert [(c.liga, c.club_key) for c in clubes] == [("liga-2", "club-a"), ("liga-3", "club-b")]       # club-c es de 2025
    assert {j.player_key: j.minutos for j in jugadores[("liga-2", "club-a")]} == {"ana perez": 450, "beto gomez": 0}
    assert jugadores[("liga-3", "club-b")][0].minutos == 90


@pytest.mark.skipif(not (ROOT / "gronestats" / "data" / "competiciones" / "web" / "current" / "group_teams.parquet").exists(), reason="el paquete de competiciones es local (ignorado por git)")
def test_todos_los_clubes_de_2026_tienen_titulos_candidatos(med):
    clubes, _ = med.cargar_paquete()
    assert len(clubes) == 55
    assert [c.club_key for c in clubes if c.club_key not in med.CANDIDATOS] == []


# --- cliente de la API ------------------------------------------------------------------------------------------------------------------------------------------------------------


class Reloj:
    """Tiempo falso: `dormir` lo avanza, y se anota cada espera."""

    def __init__(self):
        self.ahora = 1000.0
        self.esperas: list[float] = []

    def __call__(self):
        return self.ahora

    def dormir(self, segundos):
        self.esperas.append(round(segundos, 3))
        self.ahora += segundos


def http(med, status=200, cuerpo=None, headers=None, comprimido=False):
    datos = json.dumps(cuerpo if cuerpo is not None else {"query": {"pages": []}}).encode("utf-8")
    if comprimido:
        datos = gzip.compress(datos)
        headers = {**(headers or {}), "content-encoding": "gzip"}
    return med.RespuestaHTTP(status, headers or {}, datos)


class Servidor:
    """Un `abrir` de mentira: devuelve las respuestas en orden y recuerda las URL y cabeceras."""

    def __init__(self, respuestas):
        self.respuestas = list(respuestas)
        self.llamadas: list[tuple[str, dict]] = []

    def __call__(self, url, headers):
        self.llamadas.append((url, headers))
        resp = self.respuestas.pop(0)
        if isinstance(resp, Exception):
            raise resp
        return resp


def cliente(med, tmp_path, respuestas, **kwargs):
    reloj = Reloj()
    servidor = Servidor(respuestas)
    return med.Cliente(tmp_path, abrir=servidor, dormir=reloj.dormir, reloj=reloj, **kwargs), servidor, reloj


def test_cabeceras_y_url_de_la_peticion(med, tmp_path):
    c, srv, _ = cliente(med, tmp_path, [http(med)])
    c.consultar({"action": "query", "titles": "Club X"})
    url, headers = srv.llamadas[0]
    assert url.startswith("https://es.wikipedia.org/w/api.php?") and "format=json" in url and "maxlag=5" in url
    assert headers["User-Agent"].startswith("GroneStatz-research/0.1") and "@" not in headers["User-Agent"]
    assert med.USER_AGENT == "GroneStatz-research/0.1 (analítica de fútbol peruano, uso personal)"


def test_pausa_minima_de_4_segundos_entre_peticiones_y_la_cache_no_repite(med, tmp_path):
    c, srv, reloj = cliente(med, tmp_path, [http(med), http(med)])
    c.consultar({"titles": "A"})
    c.consultar({"titles": "B"})
    assert reloj.esperas == [4.0]                      # la primera sale sin espera; la segunda espera la pausa completa
    c.consultar({"titles": "A"})                       # de la caché: ni espera ni petición
    assert len(srv.llamadas) == 2 and c.previas() == 2
    nuevo = med.Cliente(tmp_path, abrir=Servidor([]), dormir=reloj.dormir, reloj=reloj)
    assert nuevo.consultar({"titles": "B"}) == {"query": {"pages": []}}


def test_la_pausa_no_baja_de_4_segundos_en_la_linea_de_comandos(med):
    with pytest.raises(SystemExit):
        med.main(["--pausa", "1"])


def test_retry_after_se_espera_y_se_reintenta_una_vez(med, tmp_path):
    c, srv, reloj = cliente(med, tmp_path, [http(med, 429, headers={"retry-after": "30"}), http(med, 200, {"ok": 1})])
    assert c.consultar({"titles": "A"}) == {"ok": 1}
    assert 30.0 in reloj.esperas and len(srv.llamadas) == 2 and c.previas() == 2 and c.fallos_seguidos == 0


def test_dos_429_seguidos_es_un_fallo_y_tres_fallos_seguidos_detienen_todo(med, tmp_path):
    c, srv, _ = cliente(med, tmp_path, [http(med, 429, headers={"retry-after": "1"}), http(med, 429, headers={"retry-after": "1"})] + [http(med, 500)] * 4)
    with pytest.raises(med.PeticionFallida):
        c.consultar({"titles": "A"})
    assert c.fallos_seguidos == 1 and len(srv.llamadas) == 2          # un reintento y no más
    with pytest.raises(med.PeticionFallida):
        c.consultar({"titles": "B"})
    with pytest.raises(med.DetenerPorFallos, match="3 fallos seguidos"):
        c.consultar({"titles": "C"})
    assert len(srv.llamadas) == 4                                       # 429+429 (un reintento), 500, 500: los 5xx no se reintentan


def test_un_exito_reinicia_la_cuenta_de_fallos_seguidos(med, tmp_path):
    c, _, _ = cliente(med, tmp_path, [http(med, 500), http(med, 200, {"ok": 1}), http(med, 500), http(med, 500)])
    with pytest.raises(med.PeticionFallida):
        c.consultar({"titles": "A"})
    c.consultar({"titles": "B"})
    assert c.fallos_seguidos == 0
    with pytest.raises(med.PeticionFallida):
        c.consultar({"titles": "C"})
    with pytest.raises(med.PeticionFallida):
        c.consultar({"titles": "D"})                                   # dos seguidos tras el éxito: todavía no es la parada


def test_error_de_la_api_con_estado_200_busqueda_ocupada_se_reintenta_y_otro_error_no(med, tmp_path):
    ocupado = {"error": {"code": "cirrussearch-too-busy-error", "info": "busy"}}
    c, srv, reloj = cliente(med, tmp_path, [http(med, 200, ocupado), http(med, 200, {"ok": 2}), http(med, 200, {"error": {"code": "badvalue"}})])
    assert c.consultar({"list": "search"}) == {"ok": 2} and 10.0 in reloj.esperas
    with pytest.raises(med.PeticionFallida):
        c.consultar({"list": "otra"})
    assert len(srv.llamadas) == 3


def test_error_de_red_cuenta_como_fallo(med, tmp_path):
    c, _, _ = cliente(med, tmp_path, [OSError("sin conexión")])
    with pytest.raises(med.PeticionFallida, match="red"):
        c.consultar({"titles": "A"})


def test_tope_de_peticiones_cuenta_las_de_todas_las_ejecuciones(med, tmp_path):
    c, srv, reloj = cliente(med, tmp_path, [http(med), http(med)], tope=2)
    c.consultar({"titles": "A"})
    c.consultar({"titles": "B"})
    otra = med.Cliente(tmp_path, tope=2, abrir=Servidor([http(med)]), dormir=reloj.dormir, reloj=reloj)
    with pytest.raises(med.TopeAlcanzado):
        otra.consultar({"titles": "C"})
    assert len(srv.llamadas) == 2


def test_sin_red_falla_si_falta_en_la_cache_y_lee_lo_que_hay(med, tmp_path):
    c, _, _ = cliente(med, tmp_path, [http(med, 200, {"ok": 3})])
    c.consultar({"titles": "A"})
    offline = med.Cliente(tmp_path, sin_red=True, abrir=Servidor([]))
    assert offline.consultar({"titles": "A"}) == {"ok": 3}
    with pytest.raises(med.FaltaEnCache):
        offline.consultar({"titles": "B"})


def test_respuesta_comprimida_con_gzip(med, tmp_path):
    c, _, _ = cliente(med, tmp_path, [http(med, 200, {"ok": 4}, comprimido=True)])
    assert c.consultar({"titles": "A"}) == {"ok": 4}


# --- descubrir el artículo ---------------------------------------------------------------------------------------------------------------------------------------------------------


def api_falsa(med, paginas: dict[str, dict], redirecciones: dict[str, str] | None = None):
    """Servidor que responde a `prop=pageprops` (existencia, desambiguación) y a `prop=revisions` (wikitexto) según un diccionario título -> datos."""
    redirecciones = redirecciones or {}

    def abrir(url, headers):
        params = dict(urllib.parse.parse_qsl(urllib.parse.urlparse(url).query))
        titulos = params["titles"].split("|")
        redirects, pages = [], []
        for pedido in titulos:
            final = redirecciones.get(pedido, pedido)
            if final != pedido:
                redirects.append({"from": pedido, "to": final})
            datos = paginas.get(final)
            if datos is None:
                pages.append({"title": final, "missing": True})
            elif params["prop"] == "pageprops":
                pages.append({"pageid": datos["id"], "title": final, **({"pageprops": {"disambiguation": ""}} if datos.get("desambiguacion") else {})})
            else:
                pages.append({"pageid": datos["id"], "title": final, "revisions": [{"revid": datos["id"] * 10, "timestamp": "2026-12-01T00:00:00Z", "slots": {"main": {"content": datos["texto"]}}}]})
        return med.RespuestaHTTP(200, {}, json.dumps({"query": {"redirects": redirects, "pages": pages}}).encode("utf-8"))

    return abrir


def test_descubrir_resuelve_redirecciones_rechaza_filiales_que_redirigen_homonimos_y_desambiguaciones(med, tmp_path, monkeypatch):
    monkeypatch.setitem(med.CANDIDATOS, "club-uno", ["Club Uno FC", "Club Uno"])
    monkeypatch.setitem(med.CANDIDATOS, "club-uno-b", ["Club Uno B"])
    monkeypatch.setitem(med.CANDIDATOS, "club-dos", ["Club Dos"])
    monkeypatch.setitem(med.CANDIDATOS, "club-tres", ["Club Tres"])
    monkeypatch.setitem(med.CANDIDATOS, "club-cuatro", ["Club Cuatro"])
    paginas = {
        "Club Uno": {"id": 1, "texto": "El club de Perú, fundado en 1950.\n== Plantilla 2026 ==\n"},
        "Club Dos": {"id": 2, "texto": "A football club in Brazil."},                       # homónimo extranjero
        "Club Tres": {"id": 3, "texto": "", "desambiguacion": True},
        "Club Cuatro": {"id": 4, "texto": "Club de Perú."},
    }
    reloj = Reloj()
    cli = med.Cliente(tmp_path, abrir=api_falsa(med, paginas, {"Club Uno FC": "Club Uno", "Club Uno B": "Club Uno"}), dormir=reloj.dormir, reloj=reloj)
    clubes = [
        med.Club("liga-2", "club-uno", "Club Uno"),
        med.Club("liga-2", "club-uno-b", "Club Uno B"),
        med.Club("liga-2", "club-dos", "Club Dos"),
        med.Club("liga-3", "club-tres", "Club Tres"),
        med.Club("liga-3", "club-cuatro", "Club Cuatro"),
        med.Club("liga-3", "club-cinco", "Club Cinco"),
    ]
    h = {x.club.club_key: x for x in med.descubrir(cli, clubes)}
    assert (h["club-uno"].estado, h["club-uno"].titulo, h["club-uno"].articulo.revid) == ("ok", "Club Uno", 10)
    assert h["club-uno-b"].estado == "filial_sin_articulo_propio"         # redirige al primer equipo: no se le atribuye su plantilla
    assert h["club-dos"].estado == "no_es_club_peruano"
    assert h["club-tres"].estado == "desambiguacion"
    assert h["club-cuatro"].estado == "ok"
    assert h["club-cinco"].estado == "sin_articulo" and "probados: Club Cinco" in h["club-cinco"].detalle
    med.guardar_hallazgos(list(h.values()), tmp_path / "hallazgos")
    de_nuevo = {x.club.club_key: x for x in med.cargar_hallazgos(clubes, tmp_path / "hallazgos")}
    assert de_nuevo["club-uno"].articulo.wikitexto == h["club-uno"].articulo.wikitexto and de_nuevo["club-cinco"].articulo is None
    assert "oldid=10" in med.url_permanente(h["club-uno"].articulo)


def test_titulo_de_filial_y_filtro_de_busqueda(med):
    assert med.es_titulo_de_filial("Alianza Lima B") and med.es_titulo_de_filial("Club Reserva Inventado") and not med.es_titulo_de_filial("Alianza Lima")
    assert med.titulo_se_parece("Juventud Cautivo", "Club Deportivo Juventud Cautivo") and not med.titulo_se_parece("Comerciantes FC", "Mundial de Clubes")
    assert med.es_club_peruano("'''Club X''' es un club de [[Perú]].") and not med.es_club_peruano("A football club from Chile.")


# --- el repositorio ----------------------------------------------------------------------------------------------------------------------------------------------------------------


def test_la_cache_de_wikipedia_esta_ignorada_por_git_y_no_se_versiona_nada_de_wikipedia():
    lineas = [linea.strip() for linea in (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()]
    assert "gronestats/data/wikipedia/" in lineas
