"""D4b-AC06: la marca naranja y la forma de las páginas. Cada regla se ve en rojo con su ejemplo roto."""

import json
import os
import re
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

from ingol_kits import marcas

RAIZ = Path(__file__).resolve().parents[1]

OPCIONES = [
    {"id": "o1", "nombre": "Seguir con la planilla", "negocio": "Todo queda en un archivo que ya conocen.",
     "detalle": "Un libro de planilla compartido en la nube, editado a mano por varias personas: sin servidor propio, sin esquema "
                "que valide los datos y con el historial de versiones del servicio de archivos como único respaldo. Las fórmulas "
                "son la lógica; un cambio de columnas rompe a quien las lee. Riesgo de operación: dos ediciones a la vez pisan celdas.",
     "si_se_cambia": "Se puede pasar a una base de datos después sin perder nada."},
    {"id": "o2", "nombre": "Una base de datos en la nube", "negocio": "Los datos viven en un servicio con copias.",
     "detalle": "Una base relacional administrada (PostgreSQL) en una región, con un esquema versionado por migraciones, acceso por "
                "una API propia con autenticación por token y respaldo diario con restauración a un punto en el tiempo. Los datos se "
                "cargan desde las planillas con un importador. Riesgo de operación: costo fijo mensual y credenciales a rotar.",
     "si_se_cambia": "Volver a la planilla cuesta exportar y reordenar los datos."},
    {"id": "o3", "nombre": "Archivos de datos locales", "negocio": "Los datos viven en la computadora de la oficina.",
     "detalle": "Archivos JSON, uno por entidad, en una carpeta junto a la aplicación y escritos de forma atómica (archivo temporal "
                "y renombrado) para que un corte no deje un archivo a medias. Sin índices: las búsquedas recorren todo. Copia de "
                "seguridad con una tarea programada. Límite: un solo equipo escribe a la vez; no hay acceso remoto ni control de acceso.",
     "si_se_cambia": "Pasar a otra opción pide un día de trabajo."},
]

CAPITULOS = [("Plazos", [("el plazo de entrega", "fecha de entrega")])]


def pagina(capitulos=CAPITULOS, opciones=OPCIONES[:2], recomendada="o2", porque="porque no depende de una computadora"):
    """Una página como la arma quien usa la API: capítulos con sus marcas, y `documento` hace el resto."""
    cuerpo = "<h1>Propuesta</h1>"
    for capitulo, marcados in capitulos:
        cuerpo += f"<h2>{capitulo}</h2>" + "".join(f"<p>Dato {marcas.marca(t, tema=tema)}</p>" for t, tema in marcados)
    if opciones is not None:
        cuerpo += marcas.decision("¿Dónde viven los datos?", list(opciones), recomendada, porque)
    return marcas.documento("Propuesta", cuerpo)


def dos_capitulos():
    return pagina(capitulos=[("Plazos", [("a", "tema a"), ("b", "tema b")]), ("Costos", [("c", "tema c")])])


def resumen_de(p):
    return re.search(r'<section class="confirmar-resumen".*?</section>', p, re.S)[0]


class Generar(unittest.TestCase):
    def test_la_marca_trae_simbolo_aria_label_title_y_tema_pero_no_la_etiqueta_visible(self):
        m = marcas.marca("el plazo", 1, "fecha de entrega")
        self.assertIn(marcas.SIMBOLO, m)
        self.assertIn('aria-label="elemento a confirmar"', m)
        self.assertIn('title="elemento a confirmar"', m)
        self.assertIn('data-marca="confirmar"', m)
        self.assertIn('data-tema="fecha de entrega"', m)
        self.assertNotIn("elemento a confirmar", marcas.arbol(m).texto())

    def test_el_texto_y_el_tema_de_una_marca_se_escapan(self):
        self.assertNotIn("<script>", marcas.marca("<script>alert(1)</script>", tema="x"))
        self.assertNotIn("<script>", pagina(capitulos=[("Plazos", [("<script>x</script>", "t")])]))
        self.assertNotIn('"><script>', marcas.marca("x", tema='"><script>x</script>'))
        self.assertNotIn("<script>", pagina(capitulos=[("Plazos", [("x", "<script>t</script>")])]))

    def test_una_pagina_bien_armada_pasa(self):
        self.assertEqual(marcas.revisar(pagina()), [])
        self.assertEqual(marcas.revisar(pagina(capitulos=[], opciones=None)), [])
        self.assertEqual(marcas.revisar(dos_capitulos()), [])
        self.assertEqual(marcas.revisar(pagina(capitulos=[("Plazos", [("a", "ta"), ("b", "tb"), ("c", "tc")])],
                                               opciones=OPCIONES, recomendada="o3")), [])

    def test_la_pagina_es_de_un_solo_archivo_sin_script_claro_oscuro_y_movil(self):
        p = pagina()
        self.assertNotIn("<script", p)
        self.assertIn("prefers-color-scheme:dark", p)
        self.assertIn('name="viewport"', p)

    def test_documento_numera_las_marcas_en_orden_aunque_vengan_numeradas_de_otra_manera(self):
        cuerpo = ("<h2>Uno</h2>" + marcas.marca("a", 7, "ta") + marcas.marca("b", tema="tb")
                  + "<h2>Dos</h2>" + marcas.marca("c", 1, "tc"))
        p = marcas.documento("x", cuerpo)
        self.assertEqual(re.findall(r'<mark class="confirmar" id="(m\d)"', p), ["m1", "m2", "m3"])
        self.assertEqual(marcas.revisar(p), [])

    def test_documento_arma_la_leyenda_una_vez_y_la_lista_agrupada_por_capitulo(self):
        p = dos_capitulos()
        self.assertEqual(p.count('class="confirmar-leyenda"'), 1)
        r = resumen_de(p)
        self.assertEqual(re.findall(r"<h3>(.*?)</h3>", r), ["Plazos", "Costos"])
        self.assertEqual(re.findall(r'<li><a href="#(m\d)">(.*?)</a></li>', r),
                         [("m1", "tema a"), ("m2", "tema b"), ("m3", "tema c")])

    def test_el_resumen_va_despues_del_h1_y_antes_de_todo_lo_demas(self):
        p = pagina()
        self.assertLess(p.index("<h1>"), p.index('class="confirmar-resumen"'))
        self.assertLess(p.index('class="confirmar-resumen"'), p.index("<h2>Plazos</h2>"))

    def test_lo_anterior_al_primer_capitulo_va_en_al_comienzo(self):
        p = marcas.documento("x", "<h1>T</h1><p>" + marcas.marca("a", tema="ta") + "</p><h2>Uno</h2>")
        self.assertEqual(re.findall(r"<h3>(.*?)</h3>", resumen_de(p)), [marcas.INICIO])
        self.assertEqual(marcas.revisar(p), [])

    def test_documento_sin_marcas_no_trae_leyenda_y_pasa(self):
        p = marcas.documento("x", "<h1>T</h1><h2>Uno</h2><p>nada</p>")
        self.assertNotIn('class="confirmar-leyenda"', p)
        self.assertIn("Ninguno por ahora", p)
        self.assertEqual(marcas.revisar(p), [])

    def test_documento_se_niega_a_armar_una_marca_sin_tema(self):
        for sin in (marcas.marca("a"), marcas.marca("a", tema=""), marcas.marca("a", tema="   ")):
            with self.subTest(sin=sin), self.assertRaisesRegex(ValueError, "no tiene tema"):
                marcas.documento("x", f"<h2>Uno</h2>{sin}")

    def test_documento_se_niega_si_hay_marcas_que_no_son_de_marca(self):
        with self.assertRaisesRegex(ValueError, "hechas con marca"):
            marcas.documento("x", '<h2>Uno</h2><mark data-marca="confirmar" data-tema="t">a</mark>')


INICIO_INTERNO = ("<h2>Qué proponemos</h2><div><p>Se propone cambiar la planilla por una base de datos.</p></div>"
                  "<p>Se le pide elegir una de las dos opciones.</p>")
INICIO_HTML = f'<div class="inicio">{INICIO_INTERNO}</div>'


def posiciones(p):
    return {k: p.index(k) for k in ('class="inicio"', 'class="confirmar-leyenda"', 'class="confirmar-resumen"', "<h2>Plazos</h2>")}


class Inicio(unittest.TestCase):
    """D4b: lo primero que se ve es el bloque de inicio; la leyenda y la lista van después."""

    def cuerpo(self, h1=True):
        return ("<h1>Propuesta</h1>" if h1 else "") + "<h2>Plazos</h2><p>Dato " + marcas.marca("a", tema="ta") + "</p>"

    def assertInicioPrimero(self, p):
        pos = posiciones(p)
        self.assertLess(pos['class="inicio"'], pos['class="confirmar-leyenda"'])
        self.assertLess(pos['class="inicio"'], pos['class="confirmar-resumen"'])
        self.assertLess(pos['class="confirmar-resumen"'], pos["<h2>Plazos</h2>"])
        self.assertEqual(p.count('class="confirmar-leyenda"'), 1)
        self.assertEqual(marcas.revisar(p), [])

    def test_el_ejemplo_roto_la_lista_antes_del_bloque_de_inicio_falla(self):
        # Lo que hacía documento() antes: la lista arriba y el bloque de inicio debajo, porque el cuerpo no empieza con h1.
        sano = marcas.documento("x", INICIO_HTML + self.cuerpo(h1=False))
        roto = sano.replace(INICIO_HTML, "").replace("<h2>Plazos</h2>", INICIO_HTML + "<h2>Plazos</h2>", 1)
        self.assertLess(roto.index('class="confirmar-resumen"'), roto.index('class="inicio"'))
        problemas = marcas.revisar(roto)
        self.assertTrue(any("la lista de elementos a confirmar está antes del bloque de inicio" in p for p in problemas), problemas)
        self.assertTrue(any("la leyenda está antes del bloque de inicio" in p for p in problemas), problemas)

    def test_la_leyenda_suelta_antes_del_bloque_de_inicio_falla(self):
        p = marcas.documento("x", INICIO_HTML + self.cuerpo())
        # Una sola leyenda, pero arriba de todo; la lista queda después del bloque de inicio.
        roto = p.replace(marcas.LEYENDA, "").replace("<main>", "<main>" + marcas.LEYENDA, 1)
        self.assertEqual(roto.count('class="confirmar-leyenda"'), 1)
        problemas = marcas.revisar(roto)
        self.assertTrue(any("la leyenda está antes del bloque de inicio" in x for x in problemas), problemas)
        self.assertFalse(any("la lista" in x for x in problemas), problemas)

    def test_el_bloque_de_inicio_pasado_por_parametro_va_primero(self):
        p = marcas.documento("x", self.cuerpo(), inicio=INICIO_INTERNO)
        self.assertInicioPrimero(p)
        self.assertEqual(p.count('class="inicio"'), 1)

    def test_el_parametro_inicio_se_envuelve_en_un_elemento_con_la_clase(self):
        p = marcas.documento("x", self.cuerpo(), inicio="<p>Se propone X.</p>")
        self.assertIn('<div class="inicio"><p>Se propone X.</p></div>', p)
        self.assertInicioPrimero(p)

    def test_el_parametro_inicio_va_despues_del_h1(self):
        p = marcas.documento("x", self.cuerpo(), inicio=INICIO_INTERNO)
        self.assertLess(p.index("<h1>"), p.index('class="inicio"'))

    def test_un_bloque_de_inicio_al_comienzo_del_cuerpo_sin_h1_va_primero(self):
        self.assertInicioPrimero(marcas.documento("x", INICIO_HTML + self.cuerpo(h1=False)))

    def test_un_bloque_de_inicio_al_comienzo_del_cuerpo_despues_del_h1_va_primero(self):
        p = marcas.documento("x", "<h1>Propuesta</h1>\n  " + INICIO_HTML + "<h2>Plazos</h2><p>" + marcas.marca("a", tema="ta") + "</p>")
        self.assertInicioPrimero(p)
        self.assertLess(p.index("<h1>"), p.index('class="inicio"'))

    def test_el_bloque_de_inicio_puede_ser_una_seccion_con_otras_clases_y_comillas_simples(self):
        for inicio in ('<section id="a" class="x inicio y"><div>uno</div><section>dos</section></section>',
                       "<section class='inicio'><p>uno</p></section>"):
            with self.subTest(inicio=inicio):
                p = marcas.documento("x", inicio + self.cuerpo(h1=False))
                self.assertLess(p.index(inicio), p.index('class="confirmar-resumen"'))
                self.assertEqual(marcas.revisar(p), [])

    def test_un_div_anidado_dentro_del_bloque_de_inicio_no_corta_el_bloque(self):
        p = marcas.documento("x", '<div class="inicio"><div><div>a</div></div><p>pide</p></div>' + self.cuerpo(h1=False))
        self.assertLess(p.index("<p>pide</p>"), p.index('class="confirmar-resumen"'))

    def test_una_marca_dentro_del_bloque_de_inicio_se_lista_en_al_comienzo_y_la_pagina_pasa(self):
        inicio = f'<div class="inicio"><p>Se propone {marcas.marca("un plazo", tema="plazo propuesto")}.</p></div>'
        p = marcas.documento("x", inicio + self.cuerpo(h1=False))
        self.assertEqual(re.findall(r"<h3>(.*?)</h3>", resumen_de(p)), [marcas.INICIO, "Plazos"])
        self.assertLess(p.index('class="inicio"'), p.index('class="confirmar-resumen"'))
        self.assertEqual(marcas.revisar(p), [])

    def test_una_marca_fuera_del_bloque_de_inicio_antes_que_la_leyenda_sigue_fallando(self):
        p = marcas.documento("x", INICIO_HTML + self.cuerpo(h1=False))
        roto = p.replace(resumen_de(p), "").replace("</main>", resumen_de(p) + "</main>")
        problemas = marcas.revisar(roto)
        self.assertTrue(any("arriba de la primera marca" in x for x in problemas))

    def test_sin_marcas_el_resumen_tambien_va_despues_del_bloque_de_inicio(self):
        p = marcas.documento("x", "<h1>T</h1>", inicio=INICIO_INTERNO)
        self.assertLess(p.index('class="inicio"'), p.index('class="confirmar-resumen"'))
        self.assertEqual(marcas.revisar(p), [])

    def test_sin_bloque_de_inicio_todo_sigue_igual(self):
        p = marcas.documento("x", self.cuerpo())
        self.assertLess(p.index("<h1>"), p.index('class="confirmar-resumen"'))
        self.assertNotIn('class="inicio"', p)

    def test_documento_se_niega_si_el_bloque_de_inicio_viene_de_las_dos_maneras(self):
        with self.assertRaisesRegex(ValueError, "de una sola manera"):
            marcas.documento("x", INICIO_HTML + self.cuerpo(h1=False), inicio="<p>otro</p>")

    def test_documento_se_niega_si_el_bloque_de_inicio_no_es_lo_primero_del_cuerpo(self):
        with self.assertRaisesRegex(ValueError, "lo primero del cuerpo"):
            marcas.documento("x", "<p>antes</p>" + INICIO_HTML + self.cuerpo(h1=False))
        with self.assertRaisesRegex(ValueError, "lo primero del cuerpo"):
            marcas.documento("x", INICIO_HTML + INICIO_HTML + self.cuerpo(h1=False))

    def test_documento_se_niega_si_el_bloque_de_inicio_no_se_cierra(self):
        with self.assertRaisesRegex(ValueError, "no se cierra"):
            marcas.documento("x", '<div class="inicio"><div>a</div>' + self.cuerpo(h1=False))


class Contador(unittest.TestCase):
    def test_un_contador_que_dice_menos_marcas_de_las_que_hay_falla(self):
        roto = dos_capitulos().replace('data-cantidad="3"', 'data-cantidad="1"').replace("Elementos a confirmar: 3", "Elementos a confirmar: 1")
        self.assertTrue(any("dice 1 elementos a confirmar y la página tiene 3" in p for p in marcas.revisar(roto)))

    def test_un_contador_que_dice_mas_marcas_de_las_que_hay_falla(self):
        roto = pagina().replace('data-cantidad="1"', 'data-cantidad="4"').replace("Elementos a confirmar: 1", "Elementos a confirmar: 4")
        self.assertTrue(any("dice 4" in p and "tiene 1 marcas" in p for p in marcas.revisar(roto)))

    def test_una_marca_de_mas_sin_actualizar_el_contador_falla(self):
        roto = pagina().replace("</main>", marcas.marca("otra cosa", 9, "otro tema") + "</main>")
        self.assertTrue(any("dice 1" in p and "tiene 2" in p for p in marcas.revisar(roto)))

    def test_sin_contador_falla(self):
        sin = pagina().replace("confirmar-resumen", "otra-cosa")
        self.assertTrue(any("falta el contador" in p for p in marcas.revisar(sin)))

    def test_dos_contadores_fallan(self):
        doble = pagina().replace("</main>", resumen_de(pagina()) + "</main>")
        self.assertTrue(any("2 contadores" in p for p in marcas.revisar(doble)))

    def test_el_contador_a_la_vista_tiene_que_coincidir_con_su_cantidad(self):
        roto = pagina().replace("Elementos a confirmar: 1", "Elementos a confirmar: 5")
        self.assertTrue(any("5 a la vista y 1" in p for p in marcas.revisar(roto)))

    def test_el_contador_lista_las_marcas(self):
        roto = dos_capitulos().replace('<li><a href="#m2">tema b</a></li>', "")
        problemas = marcas.revisar(roto)
        self.assertTrue(any("lista 2 elementos y dice 3" in p for p in problemas))
        self.assertTrue(any("la marca 2 no aparece en la lista" in p for p in problemas))

    def test_el_contador_va_arriba_de_la_primera_marca(self):
        p = pagina()
        abajo = p.replace(resumen_de(p), "").replace("</main>", resumen_de(p) + "</main>")
        self.assertTrue(any("arriba de la primera marca" in x for x in marcas.revisar(abajo)))


class Leyenda(unittest.TestCase):
    def test_una_pagina_con_marcas_sin_leyenda_falla(self):
        roto = pagina().replace("confirmar-leyenda", "otra-cosa")
        self.assertTrue(any("falta la leyenda" in p for p in marcas.revisar(roto)))

    def test_una_leyenda_repetida_falla(self):
        roto = pagina().replace("</main>", marcas.LEYENDA + "</main>")
        self.assertTrue(any("está 2 veces" in p for p in marcas.revisar(roto)))

    def test_una_leyenda_repetida_en_cada_capitulo_falla(self):
        roto = dos_capitulos().replace("<h2>Costos</h2>", "<h2>Costos</h2>" + marcas.LEYENDA)
        self.assertTrue(any("está 2 veces" in p for p in marcas.revisar(roto)))

    def test_una_leyenda_que_no_explica_la_marca_falla(self):
        roto = pagina().replace(marcas.LEYENDA, '<p class="confirmar-leyenda">Leé con atención.</p>')
        self.assertTrue(any("no explica el símbolo" in p for p in marcas.revisar(roto)))

    def test_una_leyenda_debajo_de_la_primera_marca_falla(self):
        abajo = pagina().replace(marcas.LEYENDA, "").replace('<section class="decision"', marcas.LEYENDA + '<section class="decision"')
        self.assertTrue(any("leyenda tiene que estar arriba" in x for x in marcas.revisar(abajo)))

    def test_la_leyenda_en_una_pagina_sin_marcas_no_se_exige(self):
        self.assertEqual(marcas.revisar(pagina(capitulos=[], opciones=None)), [])


class Marcas(unittest.TestCase):
    def test_una_marca_sin_simbolo_falla(self):
        roto = pagina().replace(f'aria-label="elemento a confirmar">{marcas.SIMBOLO}<', 'aria-label="elemento a confirmar"><')
        self.assertTrue(any("la marca 1 no trae el símbolo" in p for p in marcas.revisar(roto)))

    def test_una_marca_sin_aria_label_falla(self):
        roto = pagina().replace(' role="img" aria-label="elemento a confirmar"', "")
        self.assertTrue(any("la marca 1 no trae el aria-label" in p for p in marcas.revisar(roto)))

    def test_una_marca_con_otro_aria_label_falla(self):
        roto = pagina().replace('aria-label="elemento a confirmar"', 'aria-label="dudoso"')
        self.assertTrue(any("no trae el aria-label" in p for p in marcas.revisar(roto)))

    def test_una_marca_sin_title_falla(self):
        roto = pagina().replace(' title="elemento a confirmar"', "")
        self.assertTrue(any("la marca 1 no trae su title" in p for p in marcas.revisar(roto)))

    def test_una_marca_que_repite_la_etiqueta_a_la_vista_falla(self):
        roto = pagina().replace('<span class="confirmar-texto">',
                                '<span class="confirmar-etiqueta">elemento a confirmar</span><span class="confirmar-texto">')
        self.assertTrue(any("la marca 1 repite a la vista la etiqueta" in p for p in marcas.revisar(roto)))

    def test_la_etiqueta_repetida_se_ve_aunque_cambie_la_forma_de_escribirla(self):
        for forma in ("Elemento A Confirmar", "ELEMENTO  A\nCONFIRMAR", "elemento a confirmár"):
            roto = pagina().replace(">el plazo de entrega<", f">{forma}<")
            with self.subTest(forma=forma):
                self.assertTrue(any("repite a la vista" in p for p in marcas.revisar(roto)), forma)

    def test_una_marca_sin_tema_falla(self):
        roto = pagina().replace(' data-tema="fecha de entrega"', "")
        self.assertTrue(any("la marca 1 no trae su tema" in p for p in marcas.revisar(roto)))
        vacio = pagina().replace('data-tema="fecha de entrega"', 'data-tema=" "')
        self.assertTrue(any("no trae su tema" in p for p in marcas.revisar(vacio)))

    def test_un_color_solo_no_es_una_marca(self):
        solo_color = pagina().replace('data-marca="confirmar"', 'data-marca="confirmar" style="color:orange"').replace(
            marcas.SIMBOLO, "")
        self.assertTrue(any("símbolo" in p for p in marcas.revisar(solo_color)))


class Lista(unittest.TestCase):
    def test_una_lista_sin_agrupar_por_capitulo_falla(self):
        roto = dos_capitulos().replace("confirmar-capitulo", "otra-cosa")
        self.assertTrue(any("no está agrupada por capítulo" in p for p in marcas.revisar(roto)))

    def test_una_lista_plana_no_dice_el_capitulo_de_cada_marca(self):
        plana = dos_capitulos().replace('</ul></div><div class="confirmar-capitulo"><h3>Costos</h3><ul>', "")
        self.assertTrue(any("capítulo «Plazos» y su marca en «Costos»" in x for x in marcas.revisar(plana)))

    def test_un_elemento_en_el_capitulo_equivocado_falla(self):
        roto = dos_capitulos().replace("<h3>Costos</h3>", "<h3>Otro</h3>")
        self.assertTrue(any("capítulo «Otro» y su marca en «Costos»" in p for p in marcas.revisar(roto)))

    def test_un_elemento_que_enlaza_a_una_marca_que_no_existe_falla(self):
        roto = pagina().replace('href="#m1"', 'href="#m9"')
        problemas = marcas.revisar(roto)
        self.assertTrue(any("el elemento 1 de la lista no enlaza a una marca existente" in p for p in problemas))
        self.assertTrue(any("la marca 1 no aparece en la lista" in p for p in problemas))

    def test_un_elemento_sin_enlace_falla(self):
        roto = pagina().replace('<a href="#m1">fecha de entrega</a>', "fecha de entrega")
        self.assertTrue(any("no enlaza a una marca existente" in p for p in marcas.revisar(roto)))

    def test_un_elemento_que_enlaza_afuera_de_la_pagina_falla(self):
        roto = pagina().replace('href="#m1"', 'href="https://example.com/#m1"')
        self.assertTrue(any("no enlaza a una marca existente" in p for p in marcas.revisar(roto)))

    def test_una_marca_que_no_esta_en_la_lista_falla(self):
        roto = dos_capitulos().replace('href="#m3"', 'href="#m1"')
        problemas = marcas.revisar(roto)
        self.assertTrue(any("la marca 3 no aparece en la lista" in p for p in problemas))
        self.assertTrue(any("la marca 1 aparece 2 veces" in p for p in problemas))

    def test_la_lista_dice_el_tema_y_no_el_texto_de_la_marca(self):
        roto = pagina().replace(">fecha de entrega</a>", ">el plazo de entrega</a>")
        self.assertTrue(any("no dice el tema de su marca" in p for p in marcas.revisar(roto)))

    def test_una_marca_sin_id_no_se_puede_enlazar(self):
        roto = pagina().replace(' id="m1"', "")
        self.assertTrue(any("la marca 1 no tiene id" in p for p in marcas.revisar(roto)))

    def test_dos_marcas_con_el_mismo_id_fallan(self):
        roto = dos_capitulos().replace('id="m2"', 'id="m1"')
        self.assertTrue(any("la marca 2 repite el id «m1»" in p for p in marcas.revisar(roto)))


class Decisiones(unittest.TestCase):
    def test_una_sola_opcion_falla(self):
        self.assertTrue(any("tiene 1 opciones, tiene que tener 2 o 3" in p
                            for p in marcas.revisar(pagina(opciones=OPCIONES[:1], recomendada="o1"))))

    def test_cuatro_opciones_fallan(self):
        cuatro = OPCIONES + [dict(OPCIONES[0], id="o4", nombre="Otra")]
        self.assertTrue(any("tiene 4 opciones" in p for p in marcas.revisar(pagina(opciones=cuatro, recomendada="o1"))))

    def test_una_opcion_sin_detalle_plegado_falla(self):
        roto = pagina().replace("<details>", "<div>").replace("</details>", "</div>")
        self.assertTrue(any("no tiene su detalle técnico plegado" in p for p in marcas.revisar(roto)))

    def test_un_detalle_abierto_falla(self):
        roto = pagina().replace("<details>", "<details open>")
        self.assertTrue(any("vacío o abierto" in p for p in marcas.revisar(roto)))

    def test_un_detalle_vacio_falla(self):
        roto = pagina(opciones=[dict(o, detalle="") for o in OPCIONES[:2]])
        self.assertTrue(any("vacío o abierto" in p for p in marcas.revisar(roto)))

    def test_un_detalle_tecnico_demasiado_corto_falla(self):
        corto = pagina(opciones=[dict(OPCIONES[0], detalle="Un archivo de planilla compartido, sin servidor."), OPCIONES[1]])
        self.assertTrue(any("la opción 1" in p and "caracteres, de 200 para arriba" in p for p in marcas.revisar(corto)))

    def test_el_largo_minimo_se_cuenta_sin_los_espacios_de_relleno(self):
        relleno = pagina(opciones=[dict(OPCIONES[0], detalle="Sin servidor." + " " * 400 + "ni esquema."), OPCIONES[1]])
        self.assertTrue(any("caracteres, de 200 para arriba" in p for p in marcas.revisar(relleno)))

    def test_un_detalle_de_justo_el_minimo_pasa_y_uno_menos_falla(self):
        justo = "a" * marcas.DETALLE_MINIMO
        self.assertEqual(marcas.revisar(pagina(opciones=[dict(OPCIONES[0], detalle=justo), OPCIONES[1]])), [])
        uno_menos = pagina(opciones=[dict(OPCIONES[0], detalle=justo[:-1]), OPCIONES[1]])
        self.assertTrue(any("caracteres, de 200 para arriba" in p for p in marcas.revisar(uno_menos)))

    def test_un_detalle_igual_al_texto_de_negocio_falla(self):
        largo = "Todo queda en un archivo que ya conocen y que cualquiera de la oficina puede abrir sin instalar nada. " * 3
        igual = pagina(opciones=[dict(OPCIONES[0], negocio=largo, detalle=largo), OPCIONES[1]])
        problemas = marcas.revisar(igual)
        self.assertTrue(any("la opción 1" in p and "repite en el detalle técnico su texto de negocio" in p for p in problemas))
        self.assertFalse(any("caracteres, de 200" in p for p in problemas))

    def test_un_detalle_que_empieza_copiando_el_texto_de_negocio_falla(self):
        copia = pagina(opciones=[dict(OPCIONES[0], detalle=OPCIONES[0]["negocio"] + " " + OPCIONES[0]["detalle"]), OPCIONES[1]])
        self.assertTrue(any("repite en el detalle técnico su texto de negocio" in p for p in marcas.revisar(copia)))

    def test_una_opcion_sin_su_texto_de_negocio_en_el_cuerpo_falla(self):
        roto = pagina().replace('class="negocio"', 'class="otra-cosa"')
        self.assertTrue(any("no tiene su texto de negocio en el cuerpo" in p for p in marcas.revisar(roto)))

    def test_sin_recomendacion_falla(self):
        roto = pagina().replace('class="recomendacion"', 'class="otra-cosa"')
        self.assertTrue(any("tiene 0 recomendaciones" in p for p in marcas.revisar(roto)))

    def test_una_recomendacion_sin_porque_falla(self):
        self.assertTrue(any("no dice su porqué" in p for p in marcas.revisar(pagina(porque=""))))
        roto = pagina().replace('class="porque"', 'class="otra-cosa"')
        self.assertTrue(any("no dice su porqué" in p for p in marcas.revisar(roto)))

    def test_una_recomendacion_que_no_senala_una_opcion_falla(self):
        roto = pagina().replace('data-opcion="o2"', 'data-opcion="o9"')
        self.assertNotEqual(roto, pagina())
        self.assertTrue(any("no señala ninguna de sus opciones" in p for p in marcas.revisar(roto)))

    def test_una_opcion_sin_la_nota_de_que_pasa_si_se_cambia_falla(self):
        roto = pagina().replace('class="si-se-cambia"', 'class="otra-cosa"')
        self.assertTrue(any("no dice qué pasa si después se cambia" in p for p in marcas.revisar(roto)))
        vacia = pagina(opciones=[dict(o, si_se_cambia="") for o in OPCIONES[:2]])
        self.assertTrue(any("no dice qué pasa si después se cambia" in p for p in marcas.revisar(vacia)))


TITULO_DECISION = "¿Dónde viven los datos?"


def con_negocio(negocio, **resto):
    """La página de siempre con otro texto de negocio en la opción 1 (y lo demás de la opción que se pase)."""
    return pagina(opciones=[dict(OPCIONES[0], negocio=negocio, **resto), OPCIONES[1]])


class Enriquecido(unittest.TestCase):
    """Marcas y enlaces de fuente dentro de las tarjetas de `decision`, sin marcadores de posición."""

    def test_una_marca_dentro_de_una_tarjeta_se_numera_cuenta_y_se_lista_por_capitulo(self):
        negocio = marcas.rico("Cuesta ", marcas.marca("unos 300 por mes", tema="costo mensual"), " y se paga por uso.")
        p = con_negocio(negocio)
        self.assertEqual(marcas.revisar(p), [])
        self.assertIn('data-cantidad="2"', p)
        self.assertEqual(re.findall(r'<mark class="confirmar" id="(m\d)"', p), ["m1", "m2"])
        r = resumen_de(p)
        self.assertEqual(re.findall(r"<h3>(.*?)</h3>", r), ["Plazos", TITULO_DECISION])
        self.assertEqual(re.findall(r'<li><a href="#(m\d)">(.*?)</a></li>', r),
                         [("m1", "fecha de entrega"), ("m2", "costo mensual")])
        tarjeta = re.search(r'<p class="negocio">.*?</p>', p, re.S)[0]
        self.assertIn('id="m2"', tarjeta)
        self.assertIn("▲", tarjeta)

    def test_el_ejemplo_roto_la_marca_puesta_a_mano_despues_no_entra_en_el_contador(self):
        # Lo que había que hacer antes: un marcador de posición y reemplazarlo sobre la página ya armada.
        p = con_negocio("Cuesta @@F1@@ por mes.")
        roto = p.replace("@@F1@@", marcas.marca("unos 300", tema="costo mensual"))
        problemas = marcas.revisar(roto)
        self.assertTrue(any("dice 1 elementos a confirmar y la página tiene 2 marcas" in x for x in problemas), problemas)
        self.assertTrue(any("la marca 2 no tiene id" in x for x in problemas), problemas)

    def test_las_marcas_de_todas_las_partes_de_la_decision_se_numeran_en_orden(self):
        def m(n):
            return marcas.marca(f"dato {n}", tema=f"tema {n}")
        opciones = [dict(OPCIONES[0], negocio=m("a"), detalle=marcas.rico(OPCIONES[0]["detalle"], m("b")),
                         si_se_cambia=m("c")), dict(OPCIONES[1])]
        p = pagina(opciones=opciones, porque=marcas.rico("porque ", m("d")))
        self.assertEqual(marcas.revisar(p), [])
        self.assertEqual(re.findall(r'<li><a href="#(m\d)">(.*?)</a></li>', resumen_de(p)),
                         [("m1", "fecha de entrega"), ("m2", "tema a"), ("m3", "tema c"), ("m4", "tema b"), ("m5", "tema d")])

    def test_una_nota_de_fuente_dentro_de_la_tarjeta_es_un_enlace(self):
        p = con_negocio(marcas.rico("Los datos viven en un servicio con copias ", marcas.enlace("[1]", "#f1"), "."))
        self.assertIn('<a href="#f1" rel="noopener noreferrer">[1]</a>', p)
        self.assertEqual(marcas.revisar(p), [])

    def test_el_texto_comun_sigue_escapado_en_todos_los_campos(self):
        malo = '<script>alert(1)</script><img src=x onerror="y()">'
        p = pagina(opciones=[dict(OPCIONES[0], negocio=malo, detalle=malo + OPCIONES[0]["detalle"], si_se_cambia=malo),
                             OPCIONES[1]], porque=malo)
        self.assertNotIn("<script>", p)
        self.assertNotIn("<img", p)
        self.assertEqual(p.count("&lt;script&gt;alert(1)&lt;/script&gt;"), 4)

    def test_un_str_con_html_no_se_vuelve_html_aunque_venga_de_una_marca(self):
        # Una marca metida en un f-string deja de ser Html: se escapa y no puede colarse sin querer.
        m = marcas.marca("unos 300", tema="costo")
        self.assertIsInstance(m, marcas.Html)
        self.assertNotIsInstance(f"Cuesta {m}", marcas.Html)
        self.assertNotIsInstance("Cuesta " + m, marcas.Html)
        p = con_negocio(f"Cuesta {m} por mes.")
        self.assertNotIn('<mark class="confirmar" id="m2"', p)
        self.assertIn("&lt;mark", p)

    def test_una_marca_escapada_a_la_vista_hace_fallar_revisar(self):
        problemas = marcas.revisar(con_negocio(f"Cuesta {marcas.marca('unos 300', tema='costo')} por mes."))
        self.assertTrue(any("muestra escrita una etiqueta HTML" in x for x in problemas), problemas)

    def test_un_enlace_escapado_a_la_vista_hace_fallar_revisar(self):
        problemas = marcas.revisar(con_negocio(f'Datos {marcas.enlace("[1]", "#f1")}.'))
        self.assertTrue(any("muestra escrita una etiqueta HTML" in x for x in problemas), problemas)

    def test_una_pagina_que_nombra_etiquetas_en_su_detalle_tecnico_no_falla(self):
        detalle = OPCIONES[0]["detalle"] + " La plantilla usa etiquetas <div> y <details>."
        self.assertEqual(marcas.revisar(pagina(opciones=[dict(OPCIONES[0], detalle=detalle), OPCIONES[1]])), [])

    def test_las_partes_se_escapan_o_entran_segun_su_tipo(self):
        negrita = marcas.Html("<b>fuerte</b>")
        self.assertEqual(marcas.rico("a<", negrita, ["&", (negrita, "<i>")]), "a&lt;<b>fuerte</b>&amp;<b>fuerte</b>&lt;i&gt;")
        self.assertEqual(marcas.rico(), "")
        for malo in (1, None, {"x": 1}, b"x"):
            with self.subTest(malo=malo), self.assertRaises(TypeError):
                marcas.rico("x", malo)
            with self.subTest(malo=malo, campo="negocio"), self.assertRaises(TypeError):
                con_negocio(malo)

    def test_el_nombre_el_titulo_y_el_id_no_aceptan_html(self):
        h = marcas.Html("<b>x</b>")
        p = marcas.decision(h, [dict(OPCIONES[0], nombre=h), OPCIONES[1]], "o1", "porque", id_decision=h)
        self.assertNotIn("<b>", p)

    def test_enlace_escapa_el_texto_y_solo_admite_destinos_seguros(self):
        self.assertEqual(marcas.enlace("a<b", 'https://example.com/?x="1"&y=2'),
                         '<a href="https://example.com/?x=&quot;1&quot;&amp;y=2" rel="noopener noreferrer">a&lt;b</a>')
        for malo in ("javascript:alert(1)", " #f1", "#a b", "//example.com", "data:text/html,x", "", "mailto:a@b.c"):
            with self.subTest(malo=malo), self.assertRaisesRegex(ValueError, "tiene que empezar"):
                marcas.enlace("x", malo)

    def test_el_marcador_sin_reemplazar_a_la_vista_hace_fallar_revisar(self):
        for donde, p in (
                ("negocio", con_negocio("Cuesta @@F1@@ por mes.")),
                ("detalle", con_negocio("Cuesta poco.", detalle=OPCIONES[0]["detalle"] + " Ver @@F2@@.")),
                ("si_se_cambia", con_negocio("Cuesta poco.", si_se_cambia="Ver @@F3@@.")),
                ("porque", pagina(porque="porque sí @@F4@@")),
                ("cuerpo", marcas.documento("x", "<h1>T</h1><p>Dato @@F5@@</p>")),
                ("titulo", marcas.documento("Propuesta @@F6@@", "<h1>T</h1>"))):
            with self.subTest(donde=donde):
                problemas = marcas.revisar(p)
                self.assertTrue(any("texto de marcador sin reemplazar" in x and "@@F" in x for x in problemas), problemas)

    def test_el_marcador_sin_reemplazar_en_un_atributo_tambien_falla(self):
        p = con_negocio(marcas.rico("Datos ", marcas.enlace("[1]", "#@@F1@@"), "."))
        problemas = marcas.revisar(p)
        self.assertTrue(any("en un atributo" in x and "@@F1@@" in x for x in problemas), problemas)

    def test_cada_marcador_se_informa_una_vez_y_reemplazado_la_pagina_pasa(self):
        roto = con_negocio("Cuesta @@F1@@ y @@F1@@ y @@F2@@.")
        self.assertEqual(sorted(x[-8:] for x in marcas.revisar(roto)), ["«@@F1@@»", "«@@F2@@»"])
        bien = roto.replace("@@F1@@", "poco").replace("@@F2@@", "mucho")
        self.assertEqual(marcas.revisar(bien), [])

    def test_arrobas_normales_no_son_un_marcador(self):
        p = con_negocio("Escriba @@ solo, o a@@ y listo @@ c.")
        self.assertEqual(marcas.revisar(p), [])

    def test_el_marcador_oculto_no_se_ve_y_no_cuenta_como_visible(self):
        p = con_negocio("Cuesta poco.").replace("<main>", "<main><style>.x::after{content:'@@F1@@'}</style>", 1)
        self.assertEqual(marcas.revisar(p), [])

    def test_el_detalle_corto_por_texto_visible_falla_aunque_el_html_sea_largo(self):
        etiquetas = marcas.Html("".join('<span class="x" data-y="relleno largo">a</span>' for _ in range(60)))
        corto = con_negocio("Cuesta poco.", detalle=marcas.rico("Un archivo de planilla compartido. ", etiquetas))
        problemas = marcas.revisar(corto)
        self.assertTrue(any("la opción 1" in x and "caracteres, de 200 para arriba" in x for x in problemas), problemas)

    def test_el_texto_oculto_no_cuenta_para_el_largo_del_detalle(self):
        for oculto in ('<span hidden>{}</span>', '<span style="display: none">{}</span>', "<style>{}</style>"):
            relleno = marcas.Html(oculto.format("x" * 400))
            p = con_negocio("Cuesta poco.", detalle=marcas.rico("Un archivo de planilla compartido. ", relleno))
            with self.subTest(oculto=oculto):
                self.assertTrue(any("caracteres, de 200 para arriba" in x for x in marcas.revisar(p)))

    def test_las_etiquetas_en_linea_no_inflan_el_largo_del_detalle(self):
        # 199 letras, cada una en su propia etiqueta: a la vista son 199 caracteres, no 400.
        detalle = marcas.rico(*[marcas.Html("<b>a</b>") for _ in range(marcas.DETALLE_MINIMO - 1)])
        self.assertTrue(any("tiene un detalle técnico de 199 caracteres" in x for x in marcas.revisar(con_negocio("Poco.", detalle=detalle))))
        justo = marcas.rico(*[marcas.Html("<b>a</b>") for _ in range(marcas.DETALLE_MINIMO)])
        self.assertEqual(marcas.revisar(con_negocio("Poco.", detalle=justo)), [])

    def test_el_detalle_con_una_marca_suficiente_pasa_y_cuenta_su_texto_visible(self):
        detalle = marcas.rico(OPCIONES[0]["detalle"][:120], " ", marcas.marca("el costo exacto", tema="costo exacto"),
                              " ", OPCIONES[0]["detalle"][120:])
        p = con_negocio("Cuesta poco.", detalle=detalle)
        self.assertEqual(marcas.revisar(p), [])
        corto = con_negocio("Cuesta poco.", detalle=marcas.rico("Un archivo.", marcas.marca("el costo", tema="costo")))
        self.assertTrue(any("caracteres, de 200 para arriba" in x for x in marcas.revisar(corto)))

    def test_un_detalle_que_repite_el_negocio_con_otras_etiquetas_falla(self):
        negocio = "Todo queda en un archivo que ya conocen."
        detalle = marcas.rico("Todo queda en un ", marcas.Html("<b>archivo</b>"), " que ya conocen. ", OPCIONES[0]["detalle"])
        problemas = marcas.revisar(con_negocio(negocio, detalle=detalle))
        self.assertTrue(any("repite en el detalle técnico su texto de negocio" in x for x in problemas), problemas)

    def test_un_negocio_con_marca_que_se_repite_en_el_detalle_falla(self):
        m = marcas.marca("unos 300", tema="costo")
        detalle = marcas.rico("Cuesta ", m, " por mes. ", OPCIONES[0]["detalle"])
        problemas = marcas.revisar(con_negocio(marcas.rico("Cuesta ", m, " por mes."), detalle=detalle))
        self.assertTrue(any("repite en el detalle técnico su texto de negocio" in x for x in problemas), problemas)

    def test_el_uso_correcto_completo_pasa(self):
        nota = marcas.enlace("[1]", "#f1")
        opciones = [
            dict(OPCIONES[0], negocio=marcas.rico("Cuesta ", marcas.marca("unos 300 por mes", tema="costo mensual"), " ", nota)),
            dict(OPCIONES[1], si_se_cambia=marcas.rico("Volver cuesta ", marcas.marca("un día", tema="costo de volver"))),
        ]
        cuerpo = ("<h1>Propuesta</h1><h2>Plazos</h2><p>Dato " + marcas.marca("el plazo", tema="fecha de entrega") + "</p>"
                  + marcas.decision("¿Dónde viven los datos?", opciones, "o2", marcas.rico("porque ", nota))
                  + '<h2>Fuentes</h2><ol><li id="f1">Informe de costos.</li></ol>')
        p = marcas.documento("Propuesta", cuerpo)
        self.assertEqual(marcas.revisar(p), [])
        self.assertIn('data-cantidad="3"', p)
        self.assertEqual(re.findall(r"<h3>(.*?)</h3>", resumen_de(p)), ["Plazos", TITULO_DECISION])


HOSTILES = {
    "script": "<script>alert(1)</script>",
    "script externo": '<script src="https://x.example/a.js"></script>',
    "iframe": '<iframe src="https://x.example"></iframe>',
    "object": '<object data="https://x.example/a.swf"></object>',
    "embed": '<embed src="https://x.example/a.swf">',
    "form": '<form action="https://x.example"><input name="a"></form>',
    "meta refresh": '<meta http-equiv="refresh" content="0;url=https://x.example">',
    "meta de seguridad distinta": '<meta http-equiv="Content-Security-Policy" content="default-src *">',
    "link": '<link rel="stylesheet" href="https://x.example/a.css">',
    "base": '<base href="https://x.example/">',
    "svg foreignObject": "<svg><foreignObject><p>x</p></foreignObject></svg>",
    "svg script": "<svg><script>alert(1)</script></svg>",
    "svg animate": '<svg><a><animate attributeName="href" values="javascript:alert(1)"/></a></svg>',
    "onclick": '<p onclick="alert(1)">x</p>',
    "onerror": '<img src="data:image/png;base64,AA==" onerror="alert(1)">',
    "onload": '<svg onload="alert(1)"></svg>',
    "href javascript": '<a href="javascript:alert(1)">x</a>',
    "href con espacio": '<a href=" javascript:alert(1)">x</a>',
    "href con entidad": '<a href="jav&#x61;script:alert(1)">x</a>',
    "href data": '<a href="data:text/html;base64,AAAA">x</a>',
    "href relativo": '<a href="/otra">x</a>',
    "href vacio": '<a href="">x</a>',
    "href sin valor": "<a href>x</a>",
    "src externo": '<img src="https://x.example/a.png">',
    "src relativo": '<img src="a.png">',
    "src javascript": '<img src="javascript:alert(1)">',
    "srcset externo": '<img srcset="https://x.example/a.png 2x">',
    "formaction": '<button formaction="javascript:alert(1)">x</button>',
    "action": '<div action="/otra">x</div>',
    "xlink": '<svg><a xlink:href="javascript:alert(1)"><text>x</text></a></svg>',
    "svg image externa": '<svg><image href="https://x.example/a.png"/></svg>',
    "svg use externo": '<svg><use href="https://x.example/a.svg#a"/></svg>',
    "style con import": '<style>@import url("https://x.example/a.css");</style>',
    "style con url externa": "<style>p{background:url(https://x.example/a.png)}</style>",
    "style con url protocolo relativo": "<style>p{background:url( //x.example/a.png )}</style>",
    "style con escape": "<style>p{background:u\\72l(https://x.example)}</style>",
    "style con comentario": "<style>@/**/import 'x';p{background:url(/**/https://x.example)}</style>",
    "atributo style con url": '<p style="background:url(//x.example/a.png)">x</p>',
    "atributo style con import": '<p style="@import \'x\'">x</p>',
}

LIMPIOS = {
    "enlace a la misma pagina": '<a href="#m1">x</a>',
    "enlace http": '<a href="http://example.com/a?b=1">x</a>',
    "enlace https": '<a href="https://example.com/a?b=1#c">x</a>',
    "imagen incrustada": '<img src="data:image/png;base64,iVBORw0KGgo=" alt="x">',
    "svg con enlace interno": '<svg><use href="#a"/><a href="#b"><text>x</text></a></svg>',
    "estilo en linea sin url": '<p style="color:red;background:#fff">x</p>',
    "estilo con url incrustada": '<style>p{background:url(data:image/png;base64,AA==)}.g{fill:url(#grad)}</style>',
    "meta de viewport": '<meta name="viewport" content="width=device-width">',
    "texto con nombres": "<p>La etiqueta script, el atributo onclick y la palabra javascript: no son contenido activo.</p>",
}


def con_fragmento(fragmento):
    return pagina().replace("</main>", fragmento + "</main>")


class ContenidoActivo(unittest.TestCase):
    """D4b: la página es un archivo sin JavaScript y sin nada que cargue o mande algo a otro lado; revisar lo hace cumplir."""

    def test_la_pagina_que_arma_documento_pasa_y_trae_su_politica_de_seguridad(self):
        p = pagina()
        self.assertEqual(marcas.revisar(p), [])
        self.assertIn('<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; '
                      'style-src \'unsafe-inline\'; img-src data:">', p)
        self.assertEqual(p.count("http-equiv"), 1)

    def test_una_pagina_hostil_de_cada_tipo_falla_en_revisar(self):
        for nombre, fragmento in HOSTILES.items():
            with self.subTest(nombre):
                problemas = marcas.revisar(con_fragmento(fragmento))
                self.assertTrue(any("contenido activo" in x for x in problemas), problemas)

    def test_documento_se_niega_a_armar_una_pagina_hostil_de_cada_tipo(self):
        for nombre, fragmento in HOSTILES.items():
            with self.subTest(nombre), self.assertRaisesRegex(ValueError, "contenido activo"):
                marcas.documento("x", "<h1>T</h1>" + fragmento)
            with self.subTest(nombre + " en el inicio"), self.assertRaisesRegex(ValueError, "contenido activo"):
                marcas.documento("x", "<h1>T</h1>", inicio=fragmento)

    def test_lo_que_es_pasivo_pasa(self):
        for nombre, fragmento in LIMPIOS.items():
            with self.subTest(nombre):
                self.assertEqual(marcas.revisar(con_fragmento(fragmento)), [])
                self.assertIn("<", marcas.documento("x", "<h1>T</h1>" + fragmento))

    def test_otra_meta_de_seguridad_se_rechaza_aunque_se_parezca(self):
        csp = "default-src 'none'; style-src 'unsafe-inline'; img-src data:"
        for contenido in (csp + "; script-src 'self'", csp.replace("'none'", "*"), ""):
            roto = pagina().replace(csp, contenido)
            with self.subTest(contenido=contenido):
                self.assertTrue(any("contenido activo" in x for x in marcas.revisar(roto)))

    def test_los_problemas_repetidos_se_cuentan_una_vez(self):
        problemas = marcas.revisar(con_fragmento("<script>x</script>" * 500))
        self.assertEqual(len([x for x in problemas if "script" in x]), 1)
        self.assertIn("500 veces", " ".join(problemas))

    def test_css_extra_no_puede_cerrar_el_estilo_ni_cargar_nada_de_afuera(self):
        malos = ["</style><script>x</script>", "p{}</style>", "a<b", "@import url(https://x.example/a.css);",
                 "@IMPORT 'x';", "p{background:url(https://x.example/a.png)}", "p{background:url( //x.example )}",
                 "p{background:URL('/otra.png')}", "p{background:u\\72l(x)}", "p{width:expression(alert(1))}"]
        for css in malos:
            with self.subTest(css=css), self.assertRaisesRegex(ValueError, "css_extra"):
                marcas.documento("x", "<h1>T</h1>", css_extra=css)
        for css in ("p{color:red}", "p{background:url(data:image/png;base64,AA==)}", ".g{fill:url(#grad)}", "a>b{color:red}"):
            with self.subTest(css=css):
                p = marcas.documento("x", "<h1>T</h1>", css_extra=css)
                self.assertIn(css, p)
                self.assertEqual(marcas.revisar(p), [])


def tarda_menos_de_5_segundos(prueba, f, *args):
    t0 = time.monotonic()
    try:
        return f(*args)
    finally:
        prueba.assertLess(time.monotonic() - t0, 5, "tardó demasiado con una entrada hostil")


def decision_con_texto(texto):
    opciones = [dict(OPCIONES[0], negocio=texto), OPCIONES[1]]
    return marcas.documento("x", "<h1>T</h1>" + marcas.decision("¿D?", opciones, "o2", "porque"))


class EntradasHostiles(unittest.TestCase):
    """D4b: una página hostil no cuelga ni rompe la revisión: termina pronto y dice qué pasa."""

    ENTRADAS = {
        "divs abiertos y cierres de otra etiqueta": "<div>" * 20000 + "</b>" * 20000,
        "etiquetas sin cerrar": "<a " * 10000,
        "comentarios sin cerrar": "<!--" * 40000,
        "anidado de mil niveles": "<div>" * 1000 + "</div>" * 1000,
        "anidado de cinco mil niveles en línea": "<b>" * 5000,
        "anidado de párrafos": "<p>" * 150000,
        "más de 500 KB": "<p>x</p>" * 100000,
        "un solo menor": "<" * 100000,
        "etiquetas con atributos sin cerrar": '<a href="x" ' * 30000,
    }

    def test_revisar_termina_pronto_y_da_un_problema_legible(self):
        for nombre, entrada in self.ENTRADAS.items():
            with self.subTest(nombre):
                problemas = tarda_menos_de_5_segundos(self, marcas.revisar, entrada)
                self.assertTrue(problemas)
                self.assertTrue(all(isinstance(x, str) and x for x in problemas))

    def test_arbol_y_documento_terminan_pronto_con_un_error_legible(self):
        for nombre, entrada in self.ENTRADAS.items():
            with self.subTest(nombre):
                with self.assertRaises(ValueError):
                    tarda_menos_de_5_segundos(self, marcas.arbol, entrada)
                with self.assertRaises(ValueError):
                    tarda_menos_de_5_segundos(self, marcas.documento, "x", entrada)
                with self.assertRaises(ValueError):
                    tarda_menos_de_5_segundos(self, marcas.documento, "x", "<h1>T</h1>", "", entrada)

    def test_los_motivos_se_dicen(self):
        casos = {"<div>" * 1000: "anidada", "<a " * 10: "sin cerrar", "<!--" + "x" * 10: "comentario", "x" * 600000: "KB"}
        for entrada, frase in casos.items():
            with self.subTest(frase):
                self.assertTrue(any(frase in x for x in marcas.revisar(entrada)))

    def test_texto_visible_con_miles_de_etiquetas_escritas_no_cuelga(self):
        for texto in ("<a " * 40000, "<mark " * 20000, "<span " * 20000, "<" + " " * 100000):
            with self.subTest(texto[:8]):
                pagina_hostil = tarda_menos_de_5_segundos(self, decision_con_texto, texto)
                problemas = tarda_menos_de_5_segundos(self, marcas.revisar, pagina_hostil)
                self.assertIsInstance(problemas, list)

    def test_el_limite_no_molesta_a_una_pagina_grande_y_bien_hecha(self):
        capitulos = [(f"Cap {i}", [(f"dato {i}-{j}", f"tema {i}-{j}") for j in range(5)]) for i in range(200)]
        p = pagina(capitulos=capitulos)
        self.assertLess(len(p), marcas.LIMITE_TEXTO)
        self.assertEqual(tarda_menos_de_5_segundos(self, marcas.revisar, p), [])
        hondo = "".join(f"<div>" for _ in range(marcas.LIMITE_PROFUNDIDAD - 5)) + "x" + "</div>" * (marcas.LIMITE_PROFUNDIDAD - 5)
        self.assertEqual(marcas.revisar(marcas.documento("x", "<h1>T</h1>" + hondo)), [])

    def test_revisar_por_la_linea_de_comandos_con_una_pagina_hostil_sale_con_1_y_sin_traceback(self):
        with tempfile.TemporaryDirectory() as carpeta:
            hostil = Path(carpeta, "hostil.html")
            hostil.write_text("<div>" * 20000 + "</b>" * 20000, encoding="utf-8")
            r = LineaDeComandos.correr(self, "revisar", str(hostil))
            self.assertEqual(r.returncode, 1, r.stderr)
            self.assertNotIn("Traceback", r.stderr)
            self.assertIn("anidada", r.stdout)


class Escape(unittest.TestCase):
    def test_el_capitulo_se_escapa_en_la_lista(self):
        p = pagina(capitulos=[("Costos &lt;script&gt;x", [("a", "ta")]), ("Q&A", [("b", "tb")])], opciones=None)
        self.assertNotIn("<script>", p)
        r = resumen_de(p)
        self.assertEqual(re.findall(r"<h3>(.*?)</h3>", r), ["Costos &lt;script&gt;x", "Q&amp;A"])
        self.assertIsNone(re.search(r"&(?!amp;|lt;|gt;|quot;|#x27;)", r))
        self.assertEqual(marcas.revisar(p), [])

    def test_el_titulo_de_la_pagina_se_escapa(self):
        p = marcas.documento("a</title><script>x", "<h1>T</h1>")
        self.assertNotIn("<script>", p)
        self.assertIn("<title>a&lt;/title&gt;&lt;script&gt;x</title>", p)
        self.assertEqual(marcas.revisar(p), [])

    def test_un_id_con_comillas_no_agrega_atributos_ni_a_la_opcion_ni_a_la_recomendacion(self):
        raro = 'o1" onclick="x'
        p = pagina(opciones=[dict(OPCIONES[0], id=raro), OPCIONES[1]], recomendada=raro)
        self.assertNotIn('" onclick="', p)
        self.assertIn('data-opcion="o1&quot; onclick=&quot;x"', p)
        self.assertEqual([n for n in marcas.arbol(p).descendientes() if "onclick" in n.attrs], [])
        self.assertEqual(marcas.revisar(p), [])

    def test_el_titulo_el_nombre_y_el_id_de_la_decision_no_agregan_atributos(self):
        p = marcas.documento("x", marcas.decision('"><b onmouseover=x>', [dict(OPCIONES[0], nombre="<i>"), OPCIONES[1]],
                                                 "o1", "porque", id_decision='" onclick="x'))
        self.assertNotIn("<b ", p)
        self.assertNotIn('" onclick="', p)
        self.assertEqual(marcas.revisar(p), [])


class RecomendadaYMarcas(unittest.TestCase):
    def test_una_recomendada_que_no_es_una_opcion_es_un_error_y_no_se_oculta(self):
        with self.assertRaisesRegex(ValueError, "recomendada"):
            pagina(recomendada="o9")
        with self.assertRaisesRegex(ValueError, "recomendada"):
            marcas.decision("t", OPCIONES[:2], "", "porque")

    def test_una_marca_dentro_de_un_comentario_o_de_un_estilo_es_el_error_de_marca_y_no_un_stopiteration(self):
        m = marcas.marca("a", tema="t")
        for cuerpo in (f"<h1>T</h1><!-- {m} -->", f"<h1>T</h1><p>{m}</p><!-- {m} -->", f"<h1>T</h1><style>/* {m} */</style>"):
            with self.subTest(cuerpo=cuerpo[:30]), self.assertRaisesRegex(ValueError, "hechas con marca"):
                marcas.documento("x", cuerpo)

    def test_enlace_solo_admite_ascii_visible_y_lleva_rel(self):
        self.assertEqual(marcas.enlace("a", "https://example.com/x"),
                         '<a href="https://example.com/x" rel="noopener noreferrer">a</a>')
        for malo in ("https://ejemplo.com/ñ", "https://a b", "https://a\tb", "https://a\x7f", "#a\u2028b", "https://a\nb"):
            with self.subTest(malo=malo), self.assertRaisesRegex(ValueError, "tiene que empezar"):
                marcas.enlace("x", malo)


class Afirmaciones(unittest.TestCase):
    LISTA = [
        {"item": "El plazo es de 3 semanas", "clase": "sin_fuente_ni_marca", "motivo": "no cita fuente"},
        {"item": "El cliente usa planillas", "clase": "con_fuente", "motivo": "[P2]"},
        {"item": "El costo mensual es bajo", "clase": "sin fuente ni marca", "motivo": "ni fuente ni naranja"},
        {"item": "Hay 40 usuarios", "clase": "con_marca", "motivo": "marcado"},
        {"item": "Es seguro", "clase": "Sin-Fuente", "motivo": "sin fuente"},
    ]

    def test_cuenta_las_que_no_tienen_fuente_ni_marca(self):
        self.assertEqual([a["item"] for a in marcas.afirmaciones_sin_fuente(self.LISTA)],
                         ["El plazo es de 3 semanas", "El costo mensual es bajo", "Es seguro"])

    def test_una_lista_limpia_da_cero(self):
        self.assertEqual(marcas.afirmaciones_sin_fuente(self.LISTA[1:2] + self.LISTA[3:4]), [])
        self.assertEqual(marcas.afirmaciones_sin_fuente([]), [])

    def test_una_lista_que_no_entiende_es_un_error_no_un_cero(self):
        for rota in ({"no": "es lista"}, ["texto"], [{"item": "x", "clase": "rara", "motivo": "m"}],
                     [{"item": "x", "clase": "con_fuente"}], [{"item": "", "clase": "con_fuente", "motivo": "m"}]):
            with self.subTest(rota=rota), self.assertRaises(ValueError):
                marcas.afirmaciones_sin_fuente(rota)


class LineaDeComandos(unittest.TestCase):
    def correr(self, *args):
        return subprocess.run([sys.executable, "-B", "-m", "ingol_kits.marcas", *args], cwd=RAIZ,
                              capture_output=True, text=True, encoding="utf-8",
                              env={**os.environ, "PYTHONIOENCODING": "utf-8"})

    def test_revisar_sale_con_0_si_cumple_y_con_1_si_no(self):
        with tempfile.TemporaryDirectory() as carpeta:
            buena, mala = Path(carpeta, "buena.html"), Path(carpeta, "mala.html")
            buena.write_text(pagina(), encoding="utf-8")
            mala.write_text(pagina().replace('data-cantidad="1"', 'data-cantidad="3"'), encoding="utf-8")
            self.assertEqual(self.correr("revisar", str(buena)).returncode, 0)
            r = self.correr("revisar", str(mala))
            self.assertEqual(r.returncode, 1)
            self.assertIn("dice 3 elementos a confirmar", r.stdout)

    def test_afirmaciones_sale_con_error_si_no_es_cero(self):
        with tempfile.TemporaryDirectory() as carpeta:
            lista = Path(carpeta, "lista.json")
            lista.write_text(json.dumps(Afirmaciones.LISTA), encoding="utf-8")
            r = self.correr("afirmaciones", str(lista))
            self.assertEqual(r.returncode, 1)
            self.assertIn("afirmaciones sin fuente ni marca: 3", r.stdout)
            lista.write_text(json.dumps(Afirmaciones.LISTA[1:2]), encoding="utf-8")
            self.assertEqual(self.correr("afirmaciones", str(lista)).returncode, 0)
            lista.write_text("no es json", encoding="utf-8")
            self.assertEqual(self.correr("afirmaciones", str(lista)).returncode, 2)

    def test_marca_imprime_el_fragmento(self):
        r = self.correr("marca", "el plazo", "--n", "2", "--tema", "fecha de entrega")
        self.assertEqual(r.returncode, 0)
        self.assertEqual(r.stdout.strip(), marcas.marca("el plazo", 2, "fecha de entrega"))


if __name__ == "__main__":
    unittest.main()
