"""D4b-AC05, AC06 (la página de vuelta) y AC12 (firmable): la regla de vueltas, el registro y lo que muestra.

Cada caso malo se arma a propósito (entregar la última versión, ignorar el tope de costo, aceptar una fila
incompleta...) y se comprueba que `verificar` lo rechaza: una prueba que no puede fallar no protege nada.
"""

import contextlib
import copy
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from ingol_kits import marcas, vueltas

RAIZ = Path(__file__).resolve().parents[1]


def objetivo(imp=6, des=2, **extra):
    puntos = [{"id": f"p{i:02d}", "clase": "imprescindible"} for i in range(1, imp + 1)]
    puntos += [{"id": f"p{imp + i:02d}", "clase": "deseable"} for i in range(1, des + 1)]
    return vueltas.nuevo_objetivo(puntos, **extra)


class Registro:
    """Un registro en memoria: cada fila trae la decisión que da la regla, salvo que se diga otra cosa."""

    def __init__(self, obj):
        self.obj = obj
        self.filas = [obj]

    @property
    def vueltas(self):
        return [f for f in self.filas[1:] if f["tipo"] == "vuelta"]

    def agregar(self, k, minutos=5, tokens=None, necesita_owner=None, costo_proxima=None,
                respuesta_owner=None, decision=None, motivo=None):
        """Una medida con los primeros `k` puntos cumplidos (los imprescindibles van primero), o con los ids de `k`."""
        antes = self.vueltas
        numero = 0 if sum(f["vuelta"] == 0 for f in antes) < 2 else antes[-1]["vuelta"] + 1
        if isinstance(k, int):
            puntos = {p["id"]: int(n < k) for n, p in enumerate(self.obj["puntos"])}
        else:
            puntos = {p["id"]: int(p["id"] in k) for p in self.obj["puntos"]}
        fila = {"tipo": "vuelta", "vuelta": numero, "puntos": puntos, "puntaje": vueltas.puntaje(self.obj, puntos),
                "minutos": minutos, "uso_modelo": {"tokens": tokens} if tokens is not None else None,
                "decision": "seguir", "motivo": "x", "necesita_owner": necesita_owner,
                "costo_proxima": costo_proxima, "respuesta_owner": respuesta_owner, "aceptado": None}
        regla = vueltas.decidir(self.obj, antes + [fila], necesita_owner, costo_proxima)
        fila["decision"], fila["motivo"] = decision or regla.decision, motivo or regla.motivo
        self.filas.append(fila)
        return fila

    def partida(self, a, b, **kw):
        self.agregar(a, **kw)
        self.agregar(b, **kw)
        return self

    def cerrar(self, entregada, aceptado=True, aprobable=False, dudas=(), palabras=None):
        """Cierra con la herramienta de verdad (no con una copia de lo que hace), así lo que verifica es lo que escribe ella."""
        with tempfile.TemporaryDirectory() as carpeta:
            ruta = Path(carpeta) / "registro.jsonl"
            vueltas._escribir(ruta, self.filas, "w")
            vueltas.cerrar(ruta, entregada=entregada, aceptado=aceptado, aprobable_para_iniciar=aprobable,
                           dudas_abiertas=list(dudas), palabras_owner=palabras)
            self.filas = vueltas.leer_registro(ruta)
        self.filas = list(self.filas)
        return self

    def copia(self):
        return copy.deepcopy(self.filas)

    def decision(self):
        f = self.vueltas[-1]
        return vueltas.decidir(self.obj, self.vueltas, f["necesita_owner"], f["costo_proxima"])


def problemas(filas):
    return " | ".join(vueltas.verificar(filas))


class Decidir(unittest.TestCase):
    def test_con_una_sola_medida_de_partida_se_pide_la_segunda(self):
        r = Registro(objetivo())
        r.agregar(1)
        d = r.decision()
        self.assertEqual(d.decision, "seguir")
        self.assertIn("segunda medida", d.motivo)

    def test_sin_ninguna_medida_de_partida_es_un_error(self):
        with self.assertRaises(vueltas.RegistroInvalido):
            vueltas.decidir(objetivo(), [])

    def test_un_cambio_antes_de_la_segunda_medida_de_partida_es_un_error(self):
        r = Registro(objetivo())
        r.agregar(1)
        fila = copy.deepcopy(r.vueltas[0])
        fila["vuelta"] = 1
        with self.assertRaises(vueltas.RegistroInvalido):
            vueltas.decidir(r.obj, r.vueltas + [fila])

    def test_el_margen_de_ruido_es_la_diferencia_entre_las_dos_medidas_con_minimo_uno(self):
        self.assertEqual(Registro(objetivo()).partida(2, 4).decision().margen, 2)
        self.assertEqual(Registro(objetivo()).partida(3, 3).decision().margen, 1)
        self.assertEqual(Registro(objetivo()).partida(3, 4).decision().margen, 1)

    def test_sigue_si_falta_un_imprescindible_y_mejoro_mas_que_el_ruido(self):
        r = Registro(objetivo()).partida(1, 1)
        r.agregar(3)
        d = r.decision()
        self.assertEqual(d.decision, "seguir")
        self.assertIn("más que el ruido", d.motivo)

    def test_una_suba_dentro_del_margen_no_cuenta_como_mejora(self):
        r = Registro(objetivo()).partida(2, 4)  # ruido 2, partida 3
        r.agregar(5)  # sube 2: dentro del margen
        d = r.decision()
        self.assertEqual(d.decision, "preguntar")
        self.assertIn("no mejoró más que el ruido", d.motivo)
        r2 = Registro(objetivo()).partida(2, 4)
        r2.agregar(6)  # sube 3: más que el ruido, y es la meta... con un imprescindible más
        self.assertEqual(r2.decision().decision, "parar")
        r3 = Registro(objetivo(imp=8)).partida(2, 4)
        r3.agregar(6)  # sube 3 y todavía faltan imprescindibles
        self.assertEqual(r3.decision().decision, "seguir")

    def test_pregunta_si_solo_faltan_deseables_y_cada_vuelta_rinde_menos(self):
        r = Registro(objetivo(imp=2, des=4, meta="todos")).partida(1, 1)
        r.agregar(4)  # sube 3
        r.agregar(5)  # sube 1: rinde menos y ya están los imprescindibles
        d = r.decision()
        self.assertEqual(d.decision, "preguntar")
        self.assertIn("sólo faltan deseables", d.motivo)
        self.assertIn("cada vuelta rinde menos que la anterior", d.motivo)

    def test_con_la_meta_en_los_imprescindibles_se_para_aunque_falten_deseables(self):
        r = Registro(objetivo(imp=2, des=4)).partida(1, 1)
        r.agregar(2)
        d = r.decision()
        self.assertEqual(d.decision, "parar")
        self.assertIn("deseables sin cumplir", d.motivo)

    def test_pregunta_si_la_proxima_vuelta_pasaria_el_tope_de_costo(self):
        tope = {"unidad": "tokens", "cantidad": 1000}
        r = Registro(objetivo(imp=4, des=0, tope_costo=tope)).partida(0, 0, tokens=100)
        r.agregar(2, tokens=300)  # usado 500; la próxima, estimada en 300: 800, entra
        self.assertEqual(r.decision().decision, "seguir")
        r.agregar(3, tokens=450)  # usado 950; la próxima, estimada en 450: 1400
        d = r.decision()
        self.assertEqual(d.decision, "preguntar")
        self.assertIn("pasaría el tope de costo", d.motivo)

    def test_la_estimacion_de_la_proxima_vuelta_la_puede_dar_quien_llama(self):
        tope = {"unidad": "dolares", "cantidad": 2}
        r = Registro(objetivo(imp=4, des=0, tope_costo=tope))
        for k in (0, 0):
            r.agregar(k).update(uso_modelo={"dolares": 0.5})
        r.agregar(2).update(uso_modelo={"dolares": 0.5})
        self.assertEqual(vueltas.decidir(r.obj, r.vueltas, None, 0.4).decision, "seguir")
        self.assertEqual(vueltas.decidir(r.obj, r.vueltas, None, 0.6).decision, "preguntar")

    def test_si_hay_un_tope_y_falta_el_uso_de_modelo_no_se_puede_comprobar_y_se_pregunta(self):
        r = Registro(objetivo(imp=4, des=0, tope_costo={"unidad": "tokens", "cantidad": 1000})).partida(0, 0, tokens=10)
        r.agregar(2)  # sin uso de modelo
        d = r.decision()
        self.assertEqual(d.decision, "preguntar")
        self.assertIn("no se puede comprobar el tope de costo", d.motivo)

    def test_pregunta_si_quien_llama_dice_que_hace_falta_el_owner(self):
        r = Registro(objetivo()).partida(1, 1)
        r.agregar(3, necesita_owner="¿la planilla se queda?")
        d = r.decision()
        self.assertEqual(d.decision, "preguntar")
        self.assertIn("¿la planilla se queda?", d.motivo)

    def test_para_en_la_meta(self):
        r = Registro(objetivo()).partida(1, 1)
        r.agregar(6)
        d = r.decision()
        self.assertEqual((d.decision, d.mejor), ("parar", 1))
        self.assertIn("se llegó a la meta", d.motivo)

    def test_la_version_de_partida_que_ya_cumple_para_sin_cambios(self):
        d = Registro(objetivo()).partida(6, 6).decision()
        self.assertEqual((d.decision, d.mejor), ("parar", 0))

    def test_una_vuelta_sin_mejora_pregunta_y_dos_paran_entregando_la_mejor_no_la_ultima(self):
        r = Registro(objetivo()).partida(1, 1)
        r.agregar(3)
        self.assertEqual(r.decision().decision, "seguir")
        r.agregar(2)  # baja
        self.assertEqual(r.decision().decision, "preguntar")
        r.agregar(2, respuesta_owner=None)  # no sube
        d = r.decision()
        self.assertEqual(d.decision, "parar")
        self.assertIn("dos vueltas seguidas sin mejora", d.motivo)
        self.assertEqual(d.mejor, 1)  # la mejor medida, no la última (la 3)
        self.assertIn("no la última", d.motivo)

    def test_dos_subas_dentro_del_margen_paran_igual_que_dos_bajas(self):
        r = Registro(objetivo()).partida(2, 4)  # ruido 2, partida 3
        r.agregar(5)
        r.agregar(5)
        self.assertEqual(r.decision().decision, "parar")

    def test_para_en_el_freno_de_cinco_vueltas(self):
        r = Registro(objetivo(imp=12, des=0)).partida(0, 0)
        for k in (2, 4, 6, 8):
            r.agregar(k)
            self.assertEqual(r.decision().decision, "seguir")
        r.agregar(10)
        d = r.decision()
        self.assertEqual((d.decision, d.mejor), ("parar", 5))
        self.assertIn("freno de seguridad de 5 vueltas", d.motivo)

    def test_el_freno_no_se_puede_subir_de_cinco(self):
        with self.assertRaises(vueltas.RegistroInvalido):
            objetivo(freno=6)
        r = Registro(objetivo(imp=12, des=0, freno=2)).partida(0, 0)
        r.agregar(2)
        r.agregar(4)
        self.assertIn("freno de seguridad de 2", r.decision().motivo)

    def test_la_mejor_version_gana_por_puntaje_y_ante_un_empate_la_mas_temprana(self):
        r = Registro(objetivo(imp=8)).partida(1, 1)
        r.agregar(4)
        r.agregar(3)
        r.agregar(4)
        vs = vueltas.versiones(r.obj, r.vueltas)
        self.assertEqual(vueltas.mejor_version(vs).vuelta, 1)

    def test_una_version_que_cumple_la_meta_le_gana_a_una_de_mas_puntos(self):
        r = Registro(objetivo(imp=2, des=4)).partida(0, 0)
        mas_puntos = {"p03": 1, "p04": 1, "p05": 1, "p06": 1, "p01": 1}  # un imprescindible pendiente, 5 puntos
        f = r.agregar(0)
        f["puntos"] = {i: int(i in mas_puntos) for i in f["puntos"]}
        f["puntaje"] = vueltas.puntaje(r.obj, f["puntos"])
        r.agregar(2)  # los dos imprescindibles, 2 puntos
        vs = vueltas.versiones(r.obj, r.vueltas)
        self.assertEqual(vueltas.mejor_version(vs).vuelta, 2)


class Registrar(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.ruta = Path(self._tmp.name) / "afuera" / "registro.jsonl"
        self.obj = objetivo()

    def reg(self, cumplidos, **kw):
        base = dict(cumplidos=cumplidos, minutos=3, decision="seguir", motivo="m")
        base.update(kw)
        return vueltas.registrar(self.ruta, **base)

    def test_escribe_una_fila_completa_por_vuelta_en_json_lines_con_lf(self):
        self.reg(["p01"], objetivo=self.obj, uso_modelo={"tokens": 1200})
        self.reg(["p01", "p02"], uso_modelo={"dolares": 0.25})
        datos = self.ruta.read_bytes()
        self.assertNotIn(b"\r\n", datos)
        filas = [json.loads(l) for l in datos.decode("utf-8").splitlines()]
        self.assertEqual([f["tipo"] for f in filas], ["objetivo", "vuelta", "vuelta"])
        for f in filas[1:]:
            self.assertEqual(vueltas.problemas_fila(self.obj, f), [])
            self.assertEqual(set(f), set(vueltas.CAMPOS_FILA))
        self.assertEqual(filas[2]["puntaje"], {"total": 2, "imprescindibles": 2, "deseables": 0})
        self.assertIsNone(filas[2]["aceptado"])

    def test_numera_dos_medidas_de_partida_y_despues_las_vueltas(self):
        self.reg(["p01"], objetivo=self.obj)
        for _ in range(2):
            self.reg(["p01"])
        self.assertEqual([f["vuelta"] for f in vueltas.leer_registro(self.ruta)[1:]], [0, 0, 1])

    def test_un_registro_nuevo_exige_su_objetivo_y_uno_que_existe_no_lo_acepta(self):
        with self.assertRaises(vueltas.RegistroInvalido):
            self.reg(["p01"])
        self.assertFalse(self.ruta.exists())
        self.reg(["p01"], objetivo=self.obj)
        with self.assertRaises(vueltas.RegistroInvalido):
            self.reg(["p01"], objetivo=self.obj)

    def test_rechaza_lo_que_no_es_una_fila_valida(self):
        self.reg(["p01"], objetivo=self.obj)
        for malo in (dict(cumplidos=["p99"]), dict(minutos=-1), dict(decision="tal vez"), dict(motivo=" "),
                     dict(uso_modelo={"tokens": 1, "dolares": 1}), dict(uso_modelo={"tokens": -5}),
                     dict(costo_proxima=-1)):
            with self.subTest(malo=malo), self.assertRaises(vueltas.RegistroInvalido):
                self.reg(**{**dict(cumplidos=["p01"]), **malo})
        self.assertEqual(len(vueltas.leer_registro(self.ruta)), 2)

    def test_un_objetivo_sin_imprescindibles_o_con_ids_repetidos_se_rechaza(self):
        for puntos in ([{"id": "a", "clase": "deseable"}], [{"id": "a", "clase": "imprescindible"}] * 2,
                       [{"id": "a", "clase": "importante"}], []):
            with self.subTest(puntos=puntos), self.assertRaises(vueltas.RegistroInvalido):
                vueltas.nuevo_objetivo(puntos)
        with self.assertRaises(vueltas.RegistroInvalido):
            vueltas.nuevo_objetivo([{"id": "a", "clase": "imprescindible"}], tope_costo={"unidad": "euros", "cantidad": 1})

    def test_responder_anota_la_respuesta_en_la_pregunta_abierta(self):
        self.reg(["p01"], objetivo=self.obj)
        with self.assertRaises(vueltas.RegistroInvalido):
            vueltas.responder(self.ruta, "no hay pregunta")
        self.reg(["p01"], decision="preguntar", motivo="¿seguimos?")
        vueltas.responder(self.ruta, "sí, seguí")
        self.assertEqual(vueltas.leer_registro(self.ruta)[-1]["respuesta_owner"], "sí, seguí")

    def test_cerrar_completa_aceptado_y_no_deja_agregar_mas(self):
        self.reg(["p01"], objetivo=self.obj)
        self.reg(["p01"])
        self.reg(["p01", "p02"])
        vueltas.cerrar(self.ruta, entregada=1, aceptado=True, aprobable_para_iniciar=False)
        filas = vueltas.leer_registro(self.ruta)
        self.assertIs(filas[3]["aceptado"], True)
        self.assertEqual(filas[-1]["tipo"], "cierre")
        self.assertNotIn(b"\r\n", self.ruta.read_bytes())
        with self.assertRaises(vueltas.RegistroInvalido):
            self.reg(["p01"])
        with self.assertRaises(vueltas.RegistroInvalido):
            vueltas.cerrar(self.ruta, entregada=1, aceptado=True)

    def test_cerrar_una_version_que_no_existe_se_rechaza(self):
        self.reg(["p01"], objetivo=self.obj)
        with self.assertRaises(vueltas.RegistroInvalido):
            vueltas.cerrar(self.ruta, entregada=7, aceptado=True)


def registro_sano():
    """Partida (1, 1), una vuelta que sube (4) y otra que llega a la meta (6): se entrega la 2."""
    r = Registro(objetivo(imp=6, des=2)).partida(1, 1)
    r.agregar(4)
    r.agregar(6)
    return r.cerrar(2, aceptado=True)


class Verificar(unittest.TestCase):
    def test_un_registro_bien_llevado_se_verifica(self):
        self.assertEqual(vueltas.verificar(registro_sano().filas), [])

    def test_un_registro_abierto_se_verifica_hasta_donde_llega(self):
        r = Registro(objetivo()).partida(1, 1)
        r.agregar(3)
        self.assertEqual(vueltas.verificar(r.filas), [])

    def test_falla_con_una_fila_incompleta(self):
        for campo in vueltas.CAMPOS_FILA:
            if campo == "tipo":
                continue
            with self.subTest(campo=campo):
                filas = registro_sano().copia()
                del filas[2][campo]
                self.assertIn(f"incompleta, le falta: {campo}", problemas(filas))

    def test_falla_con_un_motivo_vacio_o_un_punto_de_menos(self):
        filas = registro_sano().copia()
        filas[3]["motivo"] = " "
        self.assertIn("falta el motivo", problemas(filas))
        filas = registro_sano().copia()
        del filas[3]["puntos"]["p02"]
        self.assertIn("los puntos no son los del objetivo", problemas(filas))

    def test_falla_con_un_puntaje_que_no_es_el_de_sus_puntos(self):
        filas = registro_sano().copia()
        filas[3]["puntaje"] = {"total": 8, "imprescindibles": 6, "deseables": 2}
        self.assertIn("no es el de sus puntos", problemas(filas))

    def test_falla_con_una_decision_distinta_de_la_recalculada(self):
        for dicha, regla in (("parar", "seguir"), ("seguir", "parar")):
            with self.subTest(dicha=dicha):
                filas = registro_sano().copia()
                fila = filas[3] if dicha == "parar" else filas[4]  # la vuelta 1 (debía seguir) o la 2 (debía parar)
                fila["decision"] = dicha
                self.assertIn(f"el agente dijo «{dicha}» y la regla da «{regla}»", problemas(filas))

    def test_falla_si_se_entrego_la_ultima_y_no_la_mejor(self):
        r = Registro(objetivo()).partida(1, 1)
        r.agregar(3)
        r.agregar(2)
        r.vueltas[-1]["respuesta_owner"] = "un intento más"  # la vuelta sin mejora preguntó
        r.agregar(2)  # parar por dos sin mejora; la mejor es la 1
        self.assertEqual(r.decision().decision, "parar")
        self.assertEqual(vueltas.verificar(copy.deepcopy(r).cerrar(1).filas), [])
        self.assertIn("se entregó la versión 3 y la mejor medida era la 1", problemas(r.cerrar(3).filas))

    def test_falla_si_se_siguio_de_mas(self):
        r = Registro(objetivo(imp=2, des=0)).partida(0, 0)
        r.agregar(2)  # la meta: parar
        r.agregar(2, decision="parar")  # y se hizo otra vuelta igual
        self.assertIn("se siguió de más", problemas(r.filas))

    def test_falla_si_se_paro_antes(self):
        r = Registro(objetivo()).partida(1, 1)
        r.agregar(3)  # la regla dice seguir
        self.assertIn("se paró antes", problemas(r.cerrar(1).filas))

    def test_falla_si_se_ignora_el_tope_de_costo(self):
        tope = {"unidad": "tokens", "cantidad": 1000}
        r = Registro(objetivo(imp=4, des=0, tope_costo=tope)).partida(0, 0, tokens=100)
        r.agregar(2, tokens=450)  # usado 650 y la próxima costaría 450: la regla pregunta
        self.assertEqual(r.decision().decision, "preguntar")
        r.vueltas[-1]["decision"] = "seguir"  # el agente siguió de largo
        self.assertIn("el agente dijo «seguir» y la regla da «preguntar»", problemas(r.filas))
        self.assertIn("tope de costo", problemas(r.filas))

    def test_falla_si_se_sigue_despues_de_una_pregunta_sin_respuesta(self):
        r = Registro(objetivo()).partida(1, 1)
        r.agregar(3)
        r.agregar(3)  # no mejoró: pregunta
        self.assertEqual(r.decision().decision, "preguntar")
        r.agregar(5)
        self.assertIn("pregunta al owner que no tiene su respuesta", problemas(r.filas))
        r.vueltas[-2]["respuesta_owner"] = "seguí un intento más"
        self.assertNotIn("pregunta al owner que no tiene su respuesta", problemas(r.filas))

    def test_falla_si_se_cierra_con_una_pregunta_sin_respuesta(self):
        r = Registro(objetivo()).partida(1, 1)
        r.agregar(3)
        r.agregar(3)
        self.assertIn("se cerró con una pregunta al owner sin su respuesta", problemas(r.cerrar(1).filas))

    def test_falla_con_aprobable_para_iniciar_y_dudas_abiertas(self):
        filas = registro_sano().copia()
        filas[-1].update(aprobable_para_iniciar=True, dudas_abiertas=["¿quién carga los datos?"],
                         palabras_owner="aprobable para iniciar")
        self.assertIn("«aprobable para iniciar» con 1 dudas abiertas", problemas(filas))

    def test_falla_con_aprobable_para_iniciar_sin_las_palabras_del_owner(self):
        for palabras in (None, "", "   "):
            with self.subTest(palabras=palabras):
                filas = registro_sano().copia()
                filas[-1].update(aprobable_para_iniciar=True, dudas_abiertas=[], palabras_owner=palabras)
                self.assertIn("sin las palabras del owner anotadas", problemas(filas))

    def test_aprobable_para_iniciar_sin_dudas_y_con_sus_palabras_pasa(self):
        filas = registro_sano().copia()
        filas[-1].update(aprobable_para_iniciar=True, dudas_abiertas=[], palabras_owner="aprobable para iniciar")
        self.assertEqual(vueltas.verificar(filas), [])

    def test_falla_si_el_cierre_no_dice_si_se_acepto(self):
        filas = registro_sano().copia()
        filas[4]["aceptado"] = None
        self.assertIn("no dice si el resultado se aceptó", problemas(filas))

    def test_falla_si_faltan_las_medidas_de_partida_o_las_vueltas_van_desordenadas(self):
        filas = registro_sano().copia()
        del filas[2]
        self.assertIn("no van en orden", problemas(filas))
        filas = registro_sano().copia()
        filas[3], filas[4] = filas[4], filas[3]
        self.assertIn("no van en orden", problemas(filas))

    def test_falla_sin_objetivo(self):
        self.assertIn("la primera fila del registro tiene que ser el objetivo", problemas(registro_sano().filas[1:]))


class Pagina(unittest.TestCase):
    def registro(self):
        r = Registro(objetivo(imp=16, des=2)).partida(13, 13, minutos=4)
        r.agregar(14, minutos=7)
        r.agregar(16, minutos=7)
        return r

    def test_la_linea_en_llano(self):
        r = self.registro()
        self.assertEqual(vueltas.linea_en_llano(r.obj, r.vueltas),
                         "Subió de 14 a 16 de 18 en 7 minutos; la vuelta anterior había subido 1 en lo mismo; "
                         "faltan 2 puntos, ambos deseables")

    def test_la_linea_de_la_primera_vuelta_cuenta_la_partida_y_el_ruido(self):
        r = Registro(objetivo(imp=16, des=2)).partida(13, 14, minutos=4)
        r.agregar(15, minutos=5)
        self.assertEqual(vueltas.linea_en_llano(r.obj, r.vueltas),
                         "Subió de 13,5 a 15 de 18 en 5 minutos; la versión de partida había medido 13 y 14, "
                         "con un ruido de 1 punto; faltan 3 puntos: 1 imprescindible y 2 deseables")

    def test_la_linea_de_la_partida_y_los_otros_casos(self):
        r = Registro(objetivo(imp=16, des=2)).partida(13, 14)
        self.assertEqual(vueltas.linea_en_llano(r.obj, r.vueltas),
                         "La versión de partida midió 13 y 14 de 18, así que el ruido es de 1 punto; "
                         "faltan 5 puntos: 3 imprescindibles y 2 deseables")
        r.agregar(11, minutos=1)  # baja, y con otros minutos que la anterior
        r.agregar(11, minutos=2)
        linea = vueltas.linea_en_llano(r.obj, r.vueltas)
        self.assertTrue(linea.startswith("Se quedó en 11 de 18 en 2 minutos; la vuelta anterior había bajado 2,5 en 1 minuto;"), linea)
        self.assertIn("falta", linea)

    def test_la_pagina_trae_la_linea_un_punto_por_vuelta_y_el_esfuerzo_acumulado(self):
        r = self.registro()
        r.agregar(16, minutos=2, decision="seguir")  # una vuelta más: cuatro versiones medidas
        pagina = vueltas.pagina_html(r.obj, r.vueltas)
        self.assertEqual(pagina.count('class="punto-puntaje"'), 4)
        self.assertEqual(pagina.count('class="esfuerzo-acumulado"'), 4)
        for acumulado in ("8 min", "15 min", "22 min", "24 min"):
            self.assertIn(acumulado, pagina)
        self.assertIn("Se quedó en 16 de 18 en 2 minutos; la vuelta anterior había subido 2 en 7 minutos", pagina)
        self.assertEqual(vueltas.revisar_pagina(pagina, 4), [])

    def test_la_proyeccion_lleva_la_marca_naranja_y_cuenta_en_el_contador(self):
        r = Registro(objetivo(imp=8, des=0)).partida(1, 1)
        r.agregar(3, minutos=6)
        pagina = vueltas.pagina_html(r.obj, r.vueltas)
        self.assertIn('class="proyeccion"', pagina)
        self.assertIn("Si la próxima vuelta rindiera lo mismo que la última, subiría 2 puntos en unos 6 minutos", pagina)
        self.assertIn('data-cantidad="1"', pagina)
        self.assertEqual(vueltas.revisar_pagina(pagina, 2), [])
        self.assertEqual(marcas.revisar(pagina), [])

    def test_sin_proyeccion_cuando_se_para(self):
        r = Registro(objetivo(imp=2, des=0)).partida(0, 0)
        r.agregar(2)
        pagina = vueltas.pagina_html(r.obj, r.vueltas)
        self.assertNotIn('class="proyeccion"', pagina)
        self.assertIn('data-cantidad="0"', pagina)
        self.assertEqual(vueltas.revisar_pagina(pagina, 2), [])

    def test_una_pagina_sin_la_linea_falla(self):
        r = self.registro()
        roto = vueltas.pagina_html(r.obj, r.vueltas).replace('class="linea"', 'class="otra-cosa"')
        self.assertIn("falta la línea en llano", " | ".join(vueltas.revisar_pagina(roto, 3)))

    def test_una_pagina_con_un_punto_de_menos_en_el_grafico_falla(self):
        r = self.registro()
        roto = re.sub(r'<circle class="punto-puntaje".*?</circle>', "", vueltas.pagina_html(r.obj, r.vueltas), count=1, flags=re.S)
        self.assertIn("el gráfico tiene 2 puntos de puntaje y hay 3", " | ".join(vueltas.revisar_pagina(roto, 3)))

    def test_una_pagina_sin_el_esfuerzo_acumulado_falla(self):
        r = self.registro()
        roto = re.sub(r'<rect class="esfuerzo-acumulado".*?</rect>', "", vueltas.pagina_html(r.obj, r.vueltas), flags=re.S)
        self.assertIn("marcas de esfuerzo acumulado", " | ".join(vueltas.revisar_pagina(roto, 3)))

    def test_una_proyeccion_sin_la_marca_naranja_falla(self):
        r = Registro(objetivo(imp=8, des=0)).partida(1, 1)
        r.agregar(3)
        pagina = vueltas.pagina_html(r.obj, r.vueltas)
        roto = pagina.replace('<mark class="confirmar" id="m1" data-marca="confirmar"',
                              '<mark class="confirmar" id="m1"')
        self.assertNotEqual(roto, pagina)
        self.assertIn("la proyección no lleva la marca naranja", " | ".join(vueltas.revisar_pagina(roto, 2)))

    def test_la_proyeccion_se_lista_por_su_tema_y_sin_la_etiqueta_escrita(self):
        r = Registro(objetivo(imp=8, des=0)).partida(1, 1)
        r.agregar(3, minutos=6)
        pagina = vueltas.pagina_html(r.obj, r.vueltas)
        self.assertIn('<li><a href="#m1">cuánto mejoraría la próxima vuelta</a></li>', pagina)
        self.assertEqual(pagina.count('class="confirmar-leyenda"'), 1)
        self.assertNotIn("elemento a confirmar</span>", pagina)

    def test_la_pagina_es_un_archivo_sin_script_claro_oscuro_y_movil(self):
        r = self.registro()
        pagina = vueltas.pagina_html(r.obj, r.vueltas)
        self.assertNotIn("<script", pagina)
        self.assertIn("prefers-color-scheme:dark", pagina)
        self.assertIn('name="viewport"', pagina)
        self.assertIn("<svg", pagina)

    def test_el_texto_del_objetivo_se_escapa(self):
        puntos = [{"id": "y", "clase": "imprescindible"}, {"id": "<b>x</b>", "clase": "imprescindible"}]
        r = Registro(vueltas.nuevo_objetivo(puntos)).partida(0, 0)
        r.agregar(1)
        pagina = vueltas.pagina_html(r.obj, r.vueltas)
        self.assertNotIn("<b>x</b>", pagina)
        self.assertIn("&lt;b&gt;x&lt;/b&gt;", pagina)

    def test_una_pagina_hasta_una_vuelta_anterior_no_muestra_las_siguientes(self):
        r = self.registro()
        pagina = vueltas.pagina_html(r.obj, r.vueltas, hasta=1)
        self.assertEqual(pagina.count('class="punto-puntaje"'), 2)


AUSENTE = object()

COMPLETO = {"regla_de_mejora": {"cumplida": True, "imprescindibles_pendientes": 0},
            "alineado_con_objetivo": True,
            "pruebas_automaticas": {"seguridad": True, "usabilidad": True, "objetivo": True},
            "prueba_humana": True, "costo": {"usado": 300, "tope": 500, "unidad": "tokens"}}

# Cada condición de «firmable»: el cambio que la baja y la frase con que tiene que decirlo.
CONDICIONES = [
    ("regla_de_mejora__cumplida", [False, AUSENTE, "sí", 1], "regla de mejora: no consta"),
    ("regla_de_mejora__imprescindibles_pendientes", [2], "2 imprescindibles pendientes"),
    ("regla_de_mejora__imprescindibles_pendientes", [AUSENTE, False, None, "0"], "regla de mejora: no consta"),
    ("alineado_con_objetivo", [False, AUSENTE, "sí", 1], "alineado con el objetivo: no consta"),
    ("pruebas_automaticas__seguridad", [False, AUSENTE, "sí", 1], "revisión de seguridad: no consta (hoy se hace a mano)"),
    ("pruebas_automaticas__usabilidad", [False, AUSENTE, "sí", 1], "revisión de usabilidad (ux-ui): no consta; la prueba con un agente que use la aplicación no existe en D4b"),
    ("pruebas_automaticas__objetivo", [False, AUSENTE, "sí", 1], "prueba automática del objetivo (validador): no consta"),
    ("prueba_humana", [False, AUSENTE, "sí", 1], "prueba de una persona: no consta"),
    ("costo__usado", [900], "costo: pasa el tope, 900 de 500 tokens"),
    ("costo__usado", [AUSENTE, None, "mucho", -1], "no consta cuánto se usó"),
    ("costo__tope", [AUSENTE, None, -1], "no hay un tope declarado"),
]


def _con_cambios(base, **cambios):
    estado = copy.deepcopy(base)
    for ruta, valor in cambios.items():
        *camino, hoja = ruta.split("__")
        destino = estado
        for c in camino:
            destino = destino[c]
        if valor is AUSENTE:
            destino.pop(hoja, None)
        else:
            destino[hoja] = valor
    return estado


def comprobar_firmable(firmable):
    """Lo que `firmable` tiene que cumplir, condición por condición; devuelve lo que no cumple una implementación."""
    fallas = []
    salida, ok = firmable(copy.deepcopy(COMPLETO))
    if not (ok and salida[-1] == "firmable: sí"):
        fallas.append("con todo presente tiene que decir «firmable: sí»")
    for ruta, valores, frase in CONDICIONES:
        for valor in valores:
            salida, ok = firmable(_con_cambios(COMPLETO, **{ruta: valor}))
            if ok or frase not in " ".join(salida) or not salida[-1].startswith("firmable: no. Falta: "):
                fallas.append(f"con {ruta} = {valor if valor is not AUSENTE else 'ausente'} tiene que decir «{frase}» y no ser firmable")
    return fallas


def sin_mirar(firmable, ruta):
    """Un `firmable` que no mira una de las condiciones: la deja siempre como está en el estado completo."""
    def ignora(estado):
        estado = copy.deepcopy(estado)
        *camino, hoja = ruta.split("__")
        destino, bueno = estado, COMPLETO
        for c in camino:
            destino = destino.setdefault(c, {})
            bueno = bueno[c]
        destino[hoja] = bueno[hoja]
        return firmable(estado)
    return ignora


class Firmable(unittest.TestCase):
    def test_con_todo_presente_dice_firmable_si(self):
        salida, ok = vueltas.firmable(COMPLETO)
        self.assertTrue(ok)
        self.assertEqual(salida[-1], "firmable: sí")
        self.assertNotIn("no consta", " ".join(salida))
        self.assertIn("costo: 300 de 500 tokens, dentro del tope (declarado, no verificado)", salida)

    def test_sin_revision_de_seguridad_lo_dice(self):
        estado = copy.deepcopy(COMPLETO)
        estado["pruebas_automaticas"]["seguridad"] = False
        salida, ok = vueltas.firmable(estado)
        self.assertFalse(ok)
        self.assertIn("revisión de seguridad: no consta (hoy se hace a mano)", salida)
        self.assertIn("revisión de seguridad", salida[-1])

    def test_en_usabilidad_dice_si_se_hizo_ux_ui_y_que_el_agente_que_usa_la_aplicacion_no_existe(self):
        estado = copy.deepcopy(COMPLETO)
        hecha = next(l for l in vueltas.firmable(estado)[0] if "usabilidad" in l)
        self.assertEqual(hecha, "revisión de usabilidad (ux-ui): hecha; la prueba con un agente que use la aplicación no existe en D4b "
                         "(declarado, no verificado)")
        estado["pruebas_automaticas"]["usabilidad"] = False
        salida, ok = vueltas.firmable(estado)
        self.assertFalse(ok)
        self.assertIn("revisión de usabilidad (ux-ui): no consta; la prueba con un agente que use la aplicación no existe en D4b", salida)

    def test_sin_prueba_humana_la_nombra(self):
        estado = copy.deepcopy(COMPLETO)
        estado["prueba_humana"] = False
        salida, ok = vueltas.firmable(estado)
        self.assertFalse(ok)
        self.assertTrue(any(l.startswith("prueba de una persona: no consta") for l in salida))

    def test_con_el_costo_sobre_el_tope_lo_dice(self):
        estado = copy.deepcopy(COMPLETO)
        estado["costo"]["usado"] = 650
        salida, ok = vueltas.firmable(estado)
        self.assertFalse(ok)
        self.assertIn("costo: pasa el tope, 650 de 500 tokens", salida)

    def test_sin_tope_declarado_o_sin_uso_no_se_puede_comparar(self):
        for costo, frase in (({}, "no hay un tope declarado"), ({"tope": 500}, "no consta cuánto se usó")):
            with self.subTest(costo=costo):
                estado = {**COMPLETO, "costo": costo}
                salida, ok = vueltas.firmable(estado)
                self.assertFalse(ok)
                self.assertIn(frase, " ".join(salida))

    def test_sin_nada_muestra_todo_lo_que_falta_y_no_falla(self):
        for estado in ({}, None, "roto", {"regla_de_mejora": 7, "pruebas_automaticas": [], "costo": "mucho"}):
            with self.subTest(estado=estado):
                salida, ok = vueltas.firmable(estado)
                self.assertFalse(ok)
                self.assertTrue(salida[-1].startswith("firmable: no. Falta: "))
                self.assertGreaterEqual(sum("no consta" in l or "no hay un tope" in l for l in salida), 6)

    def test_la_regla_de_mejora_con_imprescindibles_pendientes_no_cumple(self):
        estado = {**COMPLETO, "regla_de_mejora": {"cumplida": True, "imprescindibles_pendientes": 2}}
        salida, ok = vueltas.firmable(estado)
        self.assertFalse(ok)
        self.assertIn("2 imprescindibles pendientes", " ".join(salida))

    def test_firmable_real_cumple_la_comprobacion(self):
        self.assertEqual(comprobar_firmable(vueltas.firmable), [])

    def test_un_firmable_que_no_mira_una_condicion_se_ve_en_rojo(self):
        rutas = {ruta for ruta, _, _ in CONDICIONES}
        for ruta in sorted(rutas):
            with self.subTest(condicion=ruta):
                self.assertTrue(comprobar_firmable(sin_mirar(vueltas.firmable, ruta)),
                                f"la prueba no nota que firmable ignora {ruta}")

    def test_la_comprobacion_cubre_todas_las_condiciones_de_firmable(self):
        def hojas(d, camino=()):
            for k, v in d.items():
                yield from hojas(v, camino + (k,)) if isinstance(v, dict) else [camino + (k,)]
        esperadas = {"__".join(h) for h in hojas(COMPLETO)}
        self.assertEqual({ruta for ruta, _, _ in CONDICIONES}, esperadas - {"costo__unidad"})

    def test_cumplida_y_el_alineamiento_tienen_que_ser_verdaderos_de_verdad(self):
        for ruta in ("regla_de_mejora__cumplida", "alineado_con_objetivo", "pruebas_automaticas__objetivo"):
            for valor in (False, None, 0, 1, "true", AUSENTE):
                with self.subTest(ruta=ruta, valor=valor):
                    self.assertFalse(vueltas.firmable(_con_cambios(COMPLETO, **{ruta: valor}))[1])

    def test_cero_imprescindibles_pendientes_es_un_cero_y_no_un_falso(self):
        for malo in (False, 0.5, "0", None, -1):
            with self.subTest(malo=malo):
                self.assertFalse(vueltas.firmable(_con_cambios(COMPLETO, regla_de_mejora__imprescindibles_pendientes=malo))[1])

    def test_un_firmable_que_frena_o_dice_si_de_mas_se_ve_en_rojo(self):
        def dice_siempre_si(estado):
            return ["firmable: sí"], True
        self.assertGreaterEqual(len(comprobar_firmable(dice_siempre_si)), 4)

    def test_el_estado_sale_del_registro_cerrado_y_verificado(self):
        tope = {"unidad": "tokens", "cantidad": 1000}
        r = Registro(objetivo(imp=6, des=2, tope_costo=tope)).partida(1, 1, tokens=100)
        r.agregar(4, tokens=200)
        r.agregar(6, tokens=300)
        abierto = vueltas.estado_del_registro(r.filas)
        self.assertIs(abierto["regla_de_mejora"]["cumplida"], False)
        self.assertIn("no está cerrado", abierto["regla_de_mejora"]["detalle"])
        r.cerrar(2)
        cerrado = vueltas.estado_del_registro(r.filas)
        self.assertEqual(cerrado["regla_de_mejora"], {"cumplida": True, "imprescindibles_pendientes": 0, "detalle": ""})
        self.assertEqual(cerrado["costo"], {"tope": 1000, "unidad": "tokens", "usado": 700})

    def test_el_estado_de_un_registro_que_se_entrego_mal_no_cumple(self):
        r = Registro(objetivo()).partida(1, 1)
        r.agregar(3)
        r.agregar(2)
        r.agregar(2)
        r.cerrar(3)
        estado = vueltas.estado_del_registro(r.filas)
        self.assertIs(estado["regla_de_mejora"]["cumplida"], False)
        self.assertIn("no pasa la verificación", estado["regla_de_mejora"]["detalle"])


class BaseCLI(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dir = Path(self._tmp.name)
        self.registro = self.dir / "registro.jsonl"
        self.objetivo = self.dir / "objetivo.json"
        self.objetivo.write_text(json.dumps({"puntos": [
            {"id": "a", "clase": "imprescindible"}, {"id": "b", "clase": "imprescindible"},
            {"id": "c", "clase": "imprescindible"}, {"id": "d", "clase": "deseable"}],
            "tope_costo": {"unidad": "tokens", "cantidad": 100000}}), encoding="utf-8")

    def correr(self, *args):
        return subprocess.run([sys.executable, "-B", "-m", "ingol_kits.vueltas", *args], cwd=RAIZ,
                              capture_output=True, text=True, encoding="utf-8",
                              env={**os.environ, "PYTHONIOENCODING": "utf-8"})

    def registrar(self, cumplidos, decision, *extra, objetivo=False):
        args = ["registrar", "--registro", str(self.registro), "--cumplidos", cumplidos, "--minutos", "3",
                "--tokens", "1000", "--decision", decision, "--motivo", "porque sí", *extra]
        if objetivo:
            args += ["--objetivo", str(self.objetivo)]
        return self.correr(*args)


class CerrarLaPartida(unittest.TestCase):
    def test_cerrar_la_version_de_partida_la_marca_entera_y_el_registro_se_verifica(self):
        for aceptado in (True, False):
            with self.subTest(aceptado=aceptado), tempfile.TemporaryDirectory() as carpeta:
                ruta = Path(carpeta) / "r.jsonl"
                obj = objetivo()
                todos = [p["id"] for p in obj["puntos"] if p["clase"] == "imprescindible"]
                vueltas.registrar(ruta, cumplidos=todos, minutos=1, decision="seguir", motivo="m", objetivo=obj)
                vueltas.registrar(ruta, cumplidos=todos, minutos=1, decision="parar", motivo="m")
                vueltas.cerrar(ruta, entregada=0, aceptado=aceptado)
                filas = vueltas.leer_registro(ruta)
                self.assertEqual([f["aceptado"] for f in filas[1:3]], [aceptado, aceptado])
                self.assertEqual(vueltas.verificar(filas), [])

    def test_el_ayudante_de_las_pruebas_cierra_como_la_herramienta(self):
        r = Registro(objetivo()).partida(6, 6).cerrar(0, aceptado=False)
        self.assertEqual([f["aceptado"] for f in r.vueltas], [False, False])
        self.assertEqual(vueltas.verificar(r.filas), [])


class DecidirBordes(unittest.TestCase):
    TOPE = {"unidad": "tokens", "cantidad": 1000}

    def test_el_tope_de_costo_se_pasa_con_mas_que_el_tope_no_con_igual(self):
        r = Registro(objetivo(imp=4, des=0, tope_costo=self.TOPE)).partida(0, 0, tokens=100)
        r.agregar(2, tokens=300)  # usado 500
        self.assertEqual(vueltas.decidir(r.obj, r.vueltas, None, 500).decision, "seguir")  # 500 + 500 == tope
        d = vueltas.decidir(r.obj, r.vueltas, None, 501)
        self.assertEqual(d.decision, "preguntar")
        self.assertIn("pasaría el tope de costo", d.motivo)

    def test_sin_cambios_previos_la_proxima_se_estima_con_el_promedio_de_la_partida(self):
        caro = Registro(objetivo(imp=4, des=0, tope_costo=self.TOPE)).partida(0, 0, tokens=400)  # usado 800
        d = caro.decision()
        self.assertEqual(d.decision, "preguntar")
        self.assertIn("se usaron 800 de 1000 tokens y la próxima costaría cerca de 400", d.motivo)
        barato = Registro(objetivo(imp=4, des=0, tope_costo=self.TOPE)).partida(0, 0, tokens=300)  # usado 600
        self.assertEqual(barato.decision().decision, "seguir")  # 600 + 300 entra; sumando en vez de promediar no

    def test_el_desempate_entre_versiones_iguales_es_por_imprescindibles_cumplidos(self):
        r = Registro(objetivo(imp=4, des=2)).partida(0, 0)
        r.agregar({"p01", "p05", "p06"})  # 3 puntos, 1 imprescindible
        r.agregar({"p01", "p02", "p03"})  # 3 puntos, 3 imprescindibles: gana aunque llegue después
        vs = vueltas.versiones(r.obj, r.vueltas)
        self.assertEqual([v.total for v in vs[1:]], [3, 3])
        self.assertTrue(vs[1].imprescindibles_pendientes and vs[2].imprescindibles_pendientes)
        self.assertEqual(vueltas.mejor_version(vs).vuelta, 2)
        self.assertEqual(r.decision().mejor, 2)

    def test_si_una_version_intermedia_llega_a_la_meta_se_entrega_esa_aunque_una_vuelta_posterior_baje(self):
        r = Registro(objetivo(imp=2, des=0)).partida(0, 0)
        r.agregar(2)  # llega a la meta
        r.agregar(1, decision="seguir")  # una vuelta de más, que baja
        d = r.decision()
        self.assertEqual((d.decision, d.mejor), ("parar", 1))
        self.assertIn("se llegó a la meta en la vuelta 1", d.motivo)

    def test_los_motivos_de_solo_deseables_se_distinguen(self):
        rinde_menos = Registro(objetivo(imp=2, des=4, meta="todos")).partida(1, 1)
        rinde_menos.agregar(4)
        rinde_menos.agregar(5)
        motivo = rinde_menos.decision().motivo
        self.assertIn("cada vuelta rinde menos que la anterior (3, 1)", motivo)
        self.assertNotIn("sigue habiendo ganancia", motivo)
        sigue = Registro(objetivo(imp=2, des=4, meta="todos")).partida(1, 1)
        sigue.agregar(4)  # una sola vuelta: todavía no hay con qué compararla
        sube = Registro(objetivo(imp=2, des=6, meta="todos")).partida(0, 0)
        sube.agregar(2)
        sube.agregar(5)  # ganancias de 2 y 3: cada vuelta rinde más
        for caso in (sigue, sube):
            motivo = caso.decision().motivo
            self.assertIn("sólo faltan deseables", motivo)
            self.assertIn("sigue habiendo ganancia o todavía no hay con qué compararla", motivo)
            self.assertNotIn("rinde menos", motivo)

    def test_la_estimacion_de_quien_llama_tiene_que_ser_un_numero_desde_cero(self):
        r = Registro(objetivo(imp=4, des=0, tope_costo=self.TOPE)).partida(0, 0, tokens=100)
        for malo in (float("nan"), float("inf"), -1, True, "10"):
            with self.subTest(malo=malo), self.assertRaises(vueltas.RegistroInvalido):
                vueltas.decidir(r.obj, r.vueltas, None, malo)


class CostoDesconocido(unittest.TestCase):
    TOPE = {"unidad": "tokens", "cantidad": 1000}

    def test_una_vuelta_sin_uso_de_modelo_deja_lo_usado_en_none_y_firmable_lo_dice(self):
        r = Registro(objetivo(imp=4, des=0, tope_costo=self.TOPE)).partida(0, 0, tokens=100)
        r.agregar(2)  # sin uso de modelo
        estado = vueltas.estado_del_registro(r.filas)
        self.assertIsNone(estado["costo"]["usado"])
        salida, ok = vueltas.firmable(estado)
        self.assertFalse(ok)
        self.assertTrue(any("costo: no consta cuánto se usó" in linea for linea in salida), salida)

    def test_el_uso_en_otra_unidad_tampoco_cuenta_como_cero(self):
        r = Registro(objetivo(imp=4, des=0, tope_costo=self.TOPE)).partida(0, 0, tokens=100)
        r.agregar(2, tokens=100)
        r.vueltas[-1]["uso_modelo"] = {"dolares": 0.5}
        self.assertIsNone(vueltas.estado_del_registro(r.filas)["costo"]["usado"])

    def test_con_todo_el_uso_se_suma(self):
        r = Registro(objetivo(imp=4, des=0, tope_costo=self.TOPE)).partida(0, 0, tokens=100)
        r.agregar(2, tokens=50)
        self.assertEqual(vueltas.estado_del_registro(r.filas)["costo"]["usado"], 250)


class PaginaDecision(unittest.TestCase):
    def secciones(self, pagina):
        return {titulo: cuerpo for titulo, cuerpo in re.findall(r"<h2>([^<]*)</h2><p>(.*?)</p>", pagina, re.S)}

    def test_si_el_agente_dijo_otra_cosa_que_la_regla_se_muestran_las_dos_con_rotulos_distintos(self):
        r = Registro(objetivo(imp=2, des=0)).partida(0, 0)
        r.agregar(2, decision="seguir", motivo="una más y listo")
        s = self.secciones(vueltas.pagina_html(r.obj, r.vueltas))
        self.assertIn("Seguir.", s["Qué decidió el agente"])
        self.assertIn("una más y listo", s["Qué decidió el agente"])
        self.assertNotIn("Parar", s["Qué decidió el agente"])
        self.assertIn("Parar.", s["Qué da la regla recalculada"])
        self.assertIn("se llegó a la meta", s["Qué da la regla recalculada"])

    def test_si_coinciden_se_muestra_una_sola_vez(self):
        r = Registro(objetivo(imp=2, des=0)).partida(0, 0)
        r.agregar(2)
        pagina = vueltas.pagina_html(r.obj, r.vueltas)
        s = self.secciones(pagina)
        self.assertIn("Parar.", s["Qué decidió el agente"])
        self.assertNotIn("Qué da la regla recalculada", pagina)

    def test_que_falta_lista_solo_los_pendientes_de_la_ultima_version(self):
        r = Registro(objetivo(imp=4, des=2)).partida(0, 0)
        r.agregar({"p01", "p02", "p05"})
        r.agregar({"p01", "p02", "p03", "p05"})
        pagina = vueltas.pagina_html(r.obj, r.vueltas)
        detalle = re.search(r"<details><summary>Qué falta, punto por punto</summary>(.*?)</details>", pagina, re.S)[1]
        self.assertEqual(re.findall(r"<li>(.*?)</li>", detalle), ["p04 (imprescindible)", "p06 (deseable)"])
        completo = Registro(objetivo(imp=2, des=0)).partida(0, 0)
        completo.agregar(2)
        detalle = re.search(r"<details><summary>Qué falta, punto por punto</summary>(.*?)</details>",
                            vueltas.pagina_html(completo.obj, completo.vueltas), re.S)[1]
        self.assertEqual(detalle, "<p>No falta ninguno.</p>")


def escribir_filas(ruta, filas):
    vueltas._escribir(Path(ruta), filas, "w")


class LecturasValidan(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dir = Path(self._tmp.name)
        self.ruta = self.dir / "registro.jsonl"
        self.r = Registro(objetivo()).partida(1, 1)
        self.r.agregar(3)

    def rota(self, **cambios):
        filas = copy.deepcopy(self.r.filas)
        filas[3].update(cambios)
        escribir_filas(self.ruta, filas)

    def test_cada_lectura_rechaza_una_fila_mal_tipada_con_su_linea_y_sin_traceback(self):
        casos = [dict(puntos="no"), dict(puntos={"p01": "1"}), dict(minutos="3"), dict(vuelta="1"),
                 dict(puntaje=[]), dict(uso_modelo=5), dict(decision=["seguir"])]
        for cambios in casos:
            self.rota(**cambios)
            with self.subTest(cambios=cambios):
                for lectura in (lambda: vueltas.pagina(self.ruta, self.dir / "p.html"),
                                lambda: vueltas.cargar(self.ruta),
                                lambda: vueltas.responder(self.ruta, "x"),
                                lambda: vueltas.cerrar(self.ruta, entregada=0, aceptado=True),
                                lambda: vueltas.registrar(self.ruta, cumplidos=[], minutos=1, decision="seguir", motivo="m")):
                    with self.assertRaisesRegex(vueltas.RegistroInvalido, "línea 4"):
                        lectura()
                self.assertFalse((self.dir / "p.html").exists())

    def test_la_linea_cuenta_las_lineas_en_blanco(self):
        texto = self.ruta
        escribir_filas(texto, self.r.filas)
        lineas = texto.read_bytes().split(b"\n")
        lineas.insert(2, b"")
        texto.write_bytes(b"\n".join(lineas))
        filas = vueltas.leer_registro(texto)
        self.assertEqual(filas.lineas, [1, 2, 4, 5])

    def test_decidir_y_versiones_tambien_validan_las_filas(self):
        filas = copy.deepcopy(self.r.vueltas)
        filas[2]["puntos"] = "no"
        with self.assertRaises(vueltas.RegistroInvalido):
            vueltas.decidir(self.r.obj, filas)
        with self.assertRaises(vueltas.RegistroInvalido):
            vueltas.versiones(self.r.obj, filas)

    def test_un_numero_enorme_es_un_problema_y_no_un_desborde(self):
        filas = copy.deepcopy(self.r.filas)
        filas[2]["minutos"] = 10 ** 400
        self.assertFalse(vueltas._numero(10 ** 400))
        self.assertIn("los minutos son un número", problemas(filas))
        self.assertTrue(vueltas.problemas_objetivo({**self.r.obj, "tope_costo": {"unidad": "tokens", "cantidad": 10 ** 400}}))

    def test_un_cierre_sin_vueltas_es_un_problema_legible(self):
        cierre = {"tipo": "cierre", "entregada": 0, "aprobable_para_iniciar": False, "dudas_abiertas": [], "palabras_owner": None}
        texto = problemas([self.r.obj, cierre])
        self.assertIn("sin vueltas", texto)
        r = Registro(objetivo()).partida(1, 1)
        un_solo = [r.obj, r.vueltas[0], cierre | {"entregada": 0}]
        self.assertIsInstance(vueltas.verificar(un_solo), list)

    def test_json_anidado_hasta_el_fondo_es_un_registro_invalido_y_no_una_recursion(self):
        self.ruta.write_text("[" * 200000 + "\n", encoding="utf-8")
        with self.assertRaises(vueltas.RegistroInvalido):
            vueltas.leer_registro(self.ruta)

    def test_el_registro_con_bom_y_crlf_se_lee_igual(self):
        escribir_filas(self.ruta, self.r.filas)
        datos = self.ruta.read_bytes()
        self.ruta.write_bytes(b"\xef\xbb\xbf" + datos.replace(b"\n", b"\r\n"))
        self.assertEqual(vueltas.leer_registro(self.ruta), self.r.filas)
        self.assertEqual(vueltas.verificar(vueltas.leer_registro(self.ruta)), [])
        vueltas.registrar(self.ruta, cumplidos=["p01", "p02", "p03", "p04"], minutos=1, decision="seguir", motivo="m")
        self.assertEqual(len(vueltas.leer_registro(self.ruta)), 5)

    def test_el_objetivo_con_bom_y_crlf_se_lee(self):
        archivo = self.dir / "objetivo.json"
        archivo.write_bytes(b"\xef\xbb\xbf" + b'{\r\n "puntos": [\r\n {"id": "a", "clase": "imprescindible"}\r\n ]\r\n}\r\n')
        self.assertEqual(vueltas.leer_objetivo(archivo)["puntos"], [{"id": "a", "clase": "imprescindible"}])

    def test_un_objetivo_mal_formado_es_un_error_claro(self):
        archivo = self.dir / "objetivo.json"
        for contenido in ('{"puntos": 5}', "[1]", '{"puntos": [1, 2]}', "{}", "no es json", "[" * 200000,
                          '{"puntos": [{"id": "a", "clase": "imprescindible"}], "freno": "x"}'):
            archivo.write_text(contenido, encoding="utf-8")
            with self.subTest(contenido=contenido[:30]), self.assertRaises(vueltas.RegistroInvalido):
                vueltas.leer_objetivo(archivo)


class Texto(unittest.TestCase):
    def test_los_caracteres_de_control_se_reemplazan_y_el_salto_de_linea_se_queda(self):
        self.assertEqual(vueltas._limpio("a\x1b[31mb\x07c\rd\u2028e\x85f\ng"), "a?[31mb?c?d?e?f\ng")


class Escritura(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dir = Path(self._tmp.name)
        self.ruta = self.dir / "registro.jsonl"
        self.obj = objetivo()

    def reg(self, cumplidos=("p01",), **kw):
        base = dict(cumplidos=list(cumplidos), minutos=3, decision="seguir", motivo="m")
        base.update(kw)
        return vueltas.registrar(self.ruta, **base)

    def test_los_separadores_de_linea_de_unicode_en_un_texto_no_parten_una_fila(self):
        raro = "a\u2028b\u2029c\x85d\x0be\x0cf\x1cg"
        self.reg(objetivo=self.obj, motivo=raro)
        self.reg(motivo=raro)
        datos = self.ruta.read_bytes()
        self.assertEqual(datos.count(b"\n"), 3)
        for sep in ("\u2028", "\u2029", "\x85"):
            self.assertNotIn(sep.encode("utf-8"), datos)
        filas = vueltas.leer_registro(self.ruta)
        self.assertEqual(len(filas), 3)
        self.assertEqual(filas[1]["motivo"], raro)
        self.assertEqual(vueltas.verificar(filas), [])
        self.reg(motivo=raro)
        self.assertEqual(len(vueltas.leer_registro(self.ruta)), 4)

    def test_un_registro_viejo_con_los_separadores_sin_escapar_se_lee_bien(self):
        self.reg(objetivo=self.obj, motivo="x")
        fila = json.loads(self.ruta.read_text(encoding="utf-8").splitlines()[-1])
        fila["motivo"] = "a\u2028b\x85c"
        with open(self.ruta, "ab") as f:
            f.write(json.dumps(fila, ensure_ascii=False).encode("utf-8") + b"\n")
        self.assertEqual(vueltas.leer_registro(self.ruta)[-1]["motivo"], "a\u2028b\x85c")

    def test_registrar_sobre_un_registro_sin_salto_final_no_pega_dos_objetos_en_una_linea(self):
        self.reg(objetivo=self.obj)
        self.ruta.write_bytes(self.ruta.read_bytes().rstrip(b"\n"))
        self.reg()
        datos = self.ruta.read_bytes()
        self.assertEqual(datos.count(b"\n"), 3)
        self.assertEqual(len(vueltas.leer_registro(self.ruta)), 3)

    def test_si_falla_el_reemplazo_el_registro_queda_igual_y_sin_archivos_sueltos(self):
        self.reg(objetivo=self.obj)
        self.reg(decision="preguntar", motivo="¿seguimos?")
        antes = self.ruta.read_bytes()
        for operacion in (lambda: vueltas.responder(self.ruta, "sí"),
                          lambda: vueltas.cerrar(self.ruta, entregada=0, aceptado=True)):
            with self.subTest(), mock.patch.object(vueltas.os, "replace", side_effect=OSError("disco lleno")), \
                    self.assertRaises(OSError):
                operacion()
            self.assertEqual(self.ruta.read_bytes(), antes)
            self.assertEqual(sorted(p.name for p in self.dir.iterdir()), ["registro.jsonl"])

    def test_una_salida_que_es_un_enlace_simbolico_se_rechaza(self):
        with mock.patch.object(Path, "is_symlink", return_value=True), self.assertRaisesRegex(vueltas.RegistroInvalido, "enlace simbólico"):
            vueltas._exigir_salida(self.dir / "p.html")

    def test_el_candado_se_suelta_aunque_la_operacion_falle(self):
        self.reg(objetivo=self.obj)
        with self.assertRaises(vueltas.RegistroInvalido):
            self.reg(decision="tal vez")
        self.assertEqual(sorted(p.name for p in self.dir.iterdir()), ["registro.jsonl"])

    def test_un_candado_ajeno_que_no_se_suelta_da_un_error_claro_y_no_se_borra(self):
        self.reg(objetivo=self.obj)
        candado = self.dir / "registro.jsonl.lock"
        candado.write_bytes(b"")
        antes = self.ruta.read_bytes()
        with mock.patch.object(vueltas, "ESPERA_CANDADO", 0.2), self.assertRaisesRegex(vueltas.RegistroInvalido, r"\.lock"):
            self.reg()
        self.assertTrue(candado.exists())
        self.assertEqual(self.ruta.read_bytes(), antes)

    def test_dos_registrar_a_la_vez_no_repiten_el_numero_de_vuelta_ni_pierden_filas(self):
        self.reg(objetivo=self.obj)
        self.reg()
        original = vueltas.leer_registro
        errores = []

        def lenta(ruta):  # da tiempo a que otro hilo lea el mismo estado
            filas = original(ruta)
            time.sleep(0.03)
            return filas

        def uno(n):
            try:
                self.reg(cumplidos=[f"p0{1 + n % 3}"], motivo=f"hilo {n}")
            except Exception as e:  # noqa: BLE001
                errores.append(e)

        with mock.patch.object(vueltas, "leer_registro", lenta):
            hilos = [threading.Thread(target=uno, args=(n,)) for n in range(6)]
            for h in hilos:
                h.start()
            for h in hilos:
                h.join(timeout=60)
        self.assertEqual(errores, [])
        filas = original(self.ruta)
        self.assertEqual([f["vuelta"] for f in filas[1:]], [0, 0, 1, 2, 3, 4, 5, 6])
        self.assertEqual(sorted(f["motivo"] for f in filas[3:]), sorted(f"hilo {n}" for n in range(6)))
        self.assertEqual(sorted(p.name for p in self.dir.iterdir()), ["registro.jsonl"])

    def test_registrar_y_responder_a_la_vez_no_se_pisan(self):
        self.reg(objetivo=self.obj)
        self.reg(decision="preguntar", motivo="¿seguimos?")
        original = vueltas.leer_registro

        def lenta(ruta):
            filas = original(ruta)
            time.sleep(0.05)
            return filas

        errores = []

        def correr(f):
            try:
                f()
            except Exception as e:  # noqa: BLE001
                errores.append(e)

        with mock.patch.object(vueltas, "leer_registro", lenta):
            hilos = [threading.Thread(target=correr, args=(lambda: vueltas.responder(self.ruta, "sí, seguí"),)),
                     threading.Thread(target=correr, args=(lambda: self.reg(),))]
            for h in hilos:
                h.start()
            for h in hilos:
                h.join(timeout=60)
        filas = original(self.ruta)
        self.assertEqual(len(filas), 4, "se perdió la fila que se registraba mientras se respondía")
        if filas[2]["respuesta_owner"] is None:  # registrar fue primero: ya no hay pregunta abierta que responder
            self.assertEqual([type(e) for e in errores], [vueltas.RegistroInvalido])
        else:
            self.assertEqual((errores, filas[2]["respuesta_owner"]), ([], "sí, seguí"))


class LineaDeComandos(BaseCLI):
    def test_de_punta_a_punta(self):
        self.assertEqual(self.registrar("a", "seguir", objetivo=True).returncode, 0)
        self.assertEqual(self.registrar("a", "seguir").returncode, 0)
        r = self.registrar("a,b,d", "seguir")
        self.assertEqual(r.returncode, 0, r.stderr)
        d = self.correr("decidir", "--registro", str(self.registro))
        self.assertEqual(d.returncode, 0, d.stderr)
        self.assertTrue(d.stdout.startswith("decisión: seguir"), d.stdout)
        j = self.correr("decidir", "--registro", str(self.registro), "--json", "--necesita-owner", "¿la planilla?")
        self.assertEqual(json.loads(j.stdout)["decision"], "preguntar")
        self.assertEqual(self.registrar("a,b,c,d", "parar").returncode, 0)
        self.assertEqual(self.correr("cerrar", "--registro", str(self.registro), "--entregada", "2", "--aceptado", "si").returncode, 0)
        v = self.correr("verificar", "--registro", str(self.registro))
        self.assertEqual(v.returncode, 0, v.stdout)
        self.assertIn("se respetó la regla", v.stdout)
        salida = self.dir / "vuelta.html"
        p = self.correr("pagina", "--registro", str(self.registro), "--salida", str(salida))
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(marcas.revisar(salida.read_text(encoding="utf-8")), [])
        self.assertNotIn(b"\r\n", salida.read_bytes())

    def test_verificar_sale_con_1_y_dice_que_fallo(self):
        self.registrar("a", "seguir", objetivo=True)
        self.registrar("a", "seguir")
        self.registrar("a,b,d", "seguir")
        lineas = self.registro.read_text(encoding="utf-8").splitlines()
        roto = json.loads(lineas[-1])
        roto["decision"] = "parar"
        lineas[-1] = json.dumps(roto, ensure_ascii=False)
        self.registro.write_text("\n".join(lineas) + "\n", encoding="utf-8")
        v = self.correr("verificar", "--registro", str(self.registro))
        self.assertEqual(v.returncode, 1)
        self.assertIn("el agente dijo «parar» y la regla da «seguir»", v.stdout)

    def test_verificar_sale_con_1_con_una_fila_que_no_es_json(self):
        self.registrar("a", "seguir", objetivo=True)
        with open(self.registro, "a", encoding="utf-8") as f:
            f.write("esto no es json\n")
        v = self.correr("verificar", "--registro", str(self.registro))
        self.assertEqual(v.returncode, 1)
        self.assertIn("no es JSON", v.stdout)

    def test_registrar_avisa_si_la_regla_da_otra_decision_y_registra_igual(self):
        self.registrar("a", "seguir", objetivo=True)
        r = self.registrar("a", "parar")
        self.assertEqual(r.returncode, 0)
        self.assertIn("aviso: la regla da «seguir», no «parar»", r.stderr)

    def test_un_error_de_uso_sale_con_2(self):
        r = self.correr("registrar", "--registro", str(self.registro), "--cumplidos", "a", "--minutos", "1",
                        "--decision", "seguir", "--motivo", "m")
        self.assertEqual(r.returncode, 2)
        self.assertIn("falta el objetivo", r.stderr)

    def test_firmable_siempre_sale_con_0_aunque_falte_todo_o_venga_roto(self):
        casos = [[], ["--estado", str(self.dir / "no-existe.json")]]
        roto = self.dir / "roto.json"
        roto.write_text("{no es json", encoding="utf-8")
        casos.append(["--estado", str(roto)])
        casos.append(["--registro", str(self.dir / "tampoco.jsonl")])
        for args in casos:
            with self.subTest(args=args):
                r = self.correr("firmable", *args)
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertIn("firmable: no. Falta:", r.stdout)

    def test_firmable_con_todo_presente_dice_si_y_con_el_registro_completa_lo_que_falta(self):
        estado = self.dir / "estado.json"
        estado.write_text(json.dumps(COMPLETO), encoding="utf-8")
        r = self.correr("firmable", "--estado", str(estado))
        self.assertEqual(r.returncode, 0)
        self.assertEqual(r.stdout.strip().splitlines()[-1], "firmable: sí")
        parcial = {k: v for k, v in COMPLETO.items() if k not in ("regla_de_mejora", "costo")}
        estado.write_text(json.dumps(parcial), encoding="utf-8")
        self.registrar("a", "seguir", objetivo=True)
        self.registrar("a", "seguir")
        self.registrar("a,b,c", "parar")
        self.correr("cerrar", "--registro", str(self.registro), "--entregada", "1", "--aceptado", "si")
        r = self.correr("firmable", "--estado", str(estado), "--registro", str(self.registro))
        self.assertEqual(r.returncode, 0)
        self.assertEqual(r.stdout.strip().splitlines()[-1], "firmable: sí", r.stdout)


class LineaDeComandosRobusta(BaseCLI):
    """Lo que la línea de comandos hace con archivos rotos, hostiles o con otro formato: nunca un traceback."""

    def sin_traceback(self, r):
        self.assertNotIn("Traceback", r.stderr + r.stdout)

    def test_cerrar_la_version_de_partida_de_punta_a_punta(self):
        for aceptado in ("si", "no"):
            with self.subTest(aceptado=aceptado):
                self.registro.unlink(missing_ok=True)
                self.assertEqual(self.registrar("a,b,c", "seguir", objetivo=True).returncode, 0)
                self.assertEqual(self.registrar("a,b,c", "parar").returncode, 0)
                c = self.correr("cerrar", "--registro", str(self.registro), "--entregada", "0", "--aceptado", aceptado)
                self.assertEqual(c.returncode, 0, c.stderr)
                v = self.correr("verificar", "--registro", str(self.registro))
                self.assertEqual(v.returncode, 0, v.stdout)

    def test_firmable_toma_lo_que_dice_el_registro_y_no_lo_que_dice_el_estado_a_mano(self):
        estado = self.dir / "estado.json"
        estado.write_text(json.dumps(COMPLETO), encoding="utf-8")
        self.registrar("a", "seguir", objetivo=True)
        self.registrar("a", "seguir")
        self.registrar("a,b,d", "seguir")  # sin cerrar
        r = self.correr("firmable", "--estado", str(estado), "--registro", str(self.registro))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.sin_traceback(r)
        lineas = r.stdout.splitlines()
        self.assertTrue(lineas[-1].startswith("firmable: no. Falta: regla de mejora"), r.stdout)
        self.assertTrue(any(l.startswith("regla de mejora: no consta") for l in lineas), r.stdout)
        self.assertTrue(any(l.startswith("aviso:") and "regla_de_mejora" in l for l in lineas), r.stdout)
        self.assertIn("costo: 3000 de 100000 tokens, dentro del tope", lineas)
        self.assertFalse(any(l.startswith("costo: 300 de 500") for l in lineas), r.stdout)
        self.assertTrue(any(l.startswith("aviso:") and "costo" in l for l in lineas), r.stdout)

    def test_firmable_con_el_registro_cerrado_mal_y_pendientes_no_es_firmable_aunque_el_estado_diga_que_si(self):
        estado = self.dir / "estado.json"
        estado.write_text(json.dumps(COMPLETO), encoding="utf-8")
        self.registrar("a", "seguir", objetivo=True)
        self.registrar("a", "seguir")
        self.registrar("a,b,d", "seguir")
        self.correr("cerrar", "--registro", str(self.registro), "--entregada", "1", "--aceptado", "si")
        r = self.correr("firmable", "--estado", str(estado), "--registro", str(self.registro))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("firmable: no. Falta: regla de mejora", r.stdout)
        self.assertIn("1 imprescindibles pendientes (el registro no pasa la verificación)", r.stdout)

    def test_lo_que_no_se_calcula_del_registro_se_muestra_como_declarado(self):
        estado = self.dir / "estado.json"
        estado.write_text(json.dumps(COMPLETO), encoding="utf-8")
        self.registrar("a", "seguir", objetivo=True)
        self.registrar("a", "seguir")
        self.registrar("a,b,c", "parar")
        self.correr("cerrar", "--registro", str(self.registro), "--entregada", "1", "--aceptado", "si")
        r = self.correr("firmable", "--estado", str(estado), "--registro", str(self.registro))
        lineas = r.stdout.splitlines()
        self.assertEqual(lineas[-1], "firmable: sí", r.stdout)
        self.assertIn("regla de mejora: cumplida, sin imprescindibles pendientes", lineas)
        for que in ("alineado con el objetivo: consta", "revisión de seguridad: consta",
                    "prueba automática del objetivo (validador): consta", "prueba de una persona: consta"):
            self.assertIn(f"{que} (declarado, no verificado)", lineas)

    def test_un_objetivo_mal_formado_es_un_error_claro_y_no_crea_el_registro(self):
        for contenido in ('{"puntos": 5}', "[1]", '{"puntos": [1, 2]}', "{}", "no es json", "[" * 200000):
            self.objetivo.write_text(contenido, encoding="utf-8")
            with self.subTest(contenido=contenido[:30]):
                r = self.registrar("a", "seguir", objetivo=True)
                self.assertEqual(r.returncode, 2, r.stderr)
                self.sin_traceback(r)
                self.assertTrue(r.stderr.startswith("vueltas:"), r.stderr)
                self.assertFalse(self.registro.exists())

    def test_objetivo_estado_y_registro_con_bom_y_crlf(self):
        contenido = self.objetivo.read_text(encoding="utf-8")
        self.objetivo.write_bytes(b"\xef\xbb\xbf" + json.dumps(json.loads(contenido), indent=1).replace("\n", "\r\n").encode("utf-8"))
        self.assertEqual(self.registrar("a", "seguir", objetivo=True).returncode, 0)
        self.assertEqual(self.registrar("a", "seguir").returncode, 0)
        self.registro.write_bytes(b"\xef\xbb\xbf" + self.registro.read_bytes().replace(b"\n", b"\r\n"))
        r = self.registrar("a,b,d", "seguir")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.correr("decidir", "--registro", str(self.registro)).returncode, 0)
        v = self.correr("verificar", "--registro", str(self.registro))
        self.assertEqual(v.returncode, 0, v.stdout)
        estado = self.dir / "estado.json"
        estado.write_bytes(b"\xef\xbb\xbf" + json.dumps(COMPLETO, indent=1).replace("\n", "\r\n").encode("utf-8"))
        f = self.correr("firmable", "--estado", str(estado))
        self.assertEqual(f.stdout.strip().splitlines()[-1], "firmable: sí", f.stdout)

    def test_un_json_anidado_hasta_el_fondo_no_da_traceback_en_ninguna_orden(self):
        self.registro.write_text("[" * 200000 + "\n", encoding="utf-8")
        profundo = self.dir / "profundo.json"
        profundo.write_text("[" * 200000, encoding="utf-8")
        casos = [(["decidir", "--registro", str(self.registro)], 2), (["verificar", "--registro", str(self.registro)], 1),
                 (["pagina", "--registro", str(self.registro), "--salida", str(self.dir / "p.html")], 2),
                 (["responder", "--registro", str(self.registro), "--texto", "x"], 2),
                 (["cerrar", "--registro", str(self.registro), "--entregada", "0", "--aceptado", "si"], 2),
                 (["firmable", "--registro", str(self.registro), "--estado", str(profundo)], 0)]
        for args, codigo in casos:
            with self.subTest(args=args[0]):
                r = self.correr(*args)
                self.sin_traceback(r)
                self.assertEqual(r.returncode, codigo, r.stdout + r.stderr)

    def test_un_cierre_sin_vueltas_se_informa_sin_traceback(self):
        obj = vueltas.nuevo_objetivo([{"id": "a", "clase": "imprescindible"}])
        cierre = {"tipo": "cierre", "entregada": 0, "aprobable_para_iniciar": False, "dudas_abiertas": [], "palabras_owner": None}
        escribir_filas(self.registro, [obj, cierre])
        v = self.correr("verificar", "--registro", str(self.registro))
        self.sin_traceback(v)
        self.assertEqual(v.returncode, 1)
        self.assertIn("sin vueltas", v.stdout)
        f = self.correr("firmable", "--registro", str(self.registro))
        self.sin_traceback(f)
        self.assertEqual(f.returncode, 0)
        self.assertIn("firmable: no. Falta:", f.stdout)

    def test_firmable_resiste_numeros_enormes_y_caracteres_de_control(self):
        estado = self.dir / "estado.json"
        estado.write_text(json.dumps({"costo": {"usado": 5, "tope": 10, "unidad": "tokens\x1b[31m\u2028"},
                                      "regla_de_mejora": {"cumplida": True, "imprescindibles_pendientes": 3,
                                                          "detalle": "\x1b]0;titulo\x07"}}), encoding="utf-8")
        enorme = self.dir / "enorme.json"
        enorme.write_text(json.dumps({"costo": {"usado": 10 ** 400, "tope": 10 ** 400, "unidad": "tokens"},
                                      "regla_de_mejora": {"cumplida": True, "imprescindibles_pendientes": 10 ** 400}}),
                          encoding="utf-8")
        for archivo in (estado, enorme):
            r = self.correr("firmable", "--estado", str(archivo))
            with self.subTest(archivo=archivo.name):
                self.assertEqual(r.returncode, 0, r.stderr)
                self.sin_traceback(r)
                self.assertNotIn("\x1b", r.stdout)
                self.assertNotIn("\u2028", r.stdout)
                self.assertIn("firmable: no. Falta:", r.stdout)
        self.assertIn("tokens?[31m?", self.correr("firmable", "--estado", str(estado)).stdout)

    def test_el_texto_que_viene_del_archivo_no_llega_con_caracteres_de_control(self):
        self.registrar("a", "seguir", objetivo=True)
        self.registrar("a", "seguir")
        d = self.correr("decidir", "--registro", str(self.registro), "--necesita-owner", "x\x1b[2Jy")
        self.assertEqual(d.returncode, 0, d.stderr)
        self.assertNotIn("\x1b", d.stdout)
        self.assertIn("x?[2Jy", d.stdout)

    def test_una_estimacion_que_no_es_un_numero_desde_cero_se_rechaza(self):
        self.registrar("a", "seguir", objetivo=True)
        self.registrar("a", "seguir")
        for valor in ("nan", "inf", "-1"):
            with self.subTest(valor=valor):
                r = self.correr("decidir", "--registro", str(self.registro), "--costo-proxima", valor)
                self.assertEqual(r.returncode, 2, r.stdout)
                self.sin_traceback(r)
                self.assertTrue(r.stderr.startswith("vueltas:"), r.stderr)
        r = self.registrar("a", "seguir", "--costo-proxima", "nan")
        self.assertEqual(r.returncode, 2)

    def test_un_texto_con_separadores_de_unicode_pasa_por_la_linea_de_comandos(self):
        raro = "a\u2028b\u2029c\x85d"
        r = self.correr("registrar", "--registro", str(self.registro), "--cumplidos", "a", "--minutos", "1",
                        "--tokens", "1000", "--decision", "seguir", "--motivo", raro, "--objetivo", str(self.objetivo))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.registrar("a", "seguir")
        for orden in ("decidir", "verificar"):
            self.assertEqual(self.correr(orden, "--registro", str(self.registro)).returncode, 0)

    def test_si_la_verificacion_posterior_falla_registrar_avisa_y_sale_con_error(self):
        args = ["registrar", "--registro", str(self.registro), "--cumplidos", "a", "--minutos", "1",
                "--decision", "seguir", "--motivo", "m", "--objetivo", str(self.objetivo)]
        salida, errores = io.StringIO(), io.StringIO()
        with mock.patch.object(vueltas, "decidir", side_effect=vueltas.RegistroInvalido("quedó mal")), \
                contextlib.redirect_stdout(salida), contextlib.redirect_stderr(errores):
            codigo = vueltas.main(args)
        self.assertNotEqual(codigo, 0)
        self.assertIn("verificación", errores.getvalue())
        self.assertIn("quedó mal", errores.getvalue())

    def test_main_nunca_termina_en_traceback_con_un_error_inesperado(self):
        args = ["decidir", "--registro", str(self.registro)]
        self.registrar("a", "seguir", objetivo=True)
        self.registrar("a", "seguir")
        for excepcion in (OverflowError("x"), RecursionError("x"), TypeError("x")):
            errores = io.StringIO()
            with self.subTest(excepcion=type(excepcion).__name__), \
                    mock.patch.object(vueltas, "decidir", side_effect=excepcion), \
                    contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(errores):
                self.assertEqual(vueltas.main(args), 1)
            self.assertTrue(errores.getvalue().startswith("vueltas:"), errores.getvalue())

    def test_firmable_sale_con_0_aunque_algo_falle_adentro(self):
        estado = self.dir / "estado.json"
        estado.write_text(json.dumps(COMPLETO), encoding="utf-8")
        for excepcion in (OverflowError("x"), RecursionError("x"), TypeError("x"), ValueError("x"), KeyError("x"), OSError("x")):
            salida = io.StringIO()
            with self.subTest(excepcion=type(excepcion).__name__), \
                    mock.patch.object(vueltas, "firmable", side_effect=excepcion), contextlib.redirect_stdout(salida):
                self.assertEqual(vueltas.main(["firmable", "--estado", str(estado)]), 0)
            self.assertIn("firmable: no", salida.getvalue())

    def test_pagina_exige_la_extension_html_y_no_pisa_lo_que_no_hizo_ella(self):
        self.registrar("a", "seguir", objetivo=True)
        self.registrar("a", "seguir")
        self.registrar("a,b,d", "seguir")
        for nombre in ("p.txt", "p", "p.js"):
            r = self.correr("pagina", "--registro", str(self.registro), "--salida", str(self.dir / nombre))
            self.assertEqual(r.returncode, 2, nombre)
            self.assertFalse((self.dir / nombre).exists())
        ajeno = self.dir / "importante.html"
        ajeno.write_text("<p>mi trabajo</p>", encoding="utf-8")
        r = self.correr("pagina", "--registro", str(self.registro), "--salida", str(ajeno))
        self.assertEqual(r.returncode, 2)
        self.assertEqual(ajeno.read_text(encoding="utf-8"), "<p>mi trabajo</p>")
        propia = self.dir / "vuelta.html"
        for _ in range(2):  # una página que ya hizo la herramienta sí se reemplaza
            self.assertEqual(self.correr("pagina", "--registro", str(self.registro), "--salida", str(propia)).returncode, 0)

    def test_pagina_rechaza_un_enlace_simbolico_de_salida(self):
        self.registrar("a", "seguir", objetivo=True)
        self.registrar("a", "seguir")
        destino = self.dir / "destino.html"
        destino.write_text("<p>no tocar</p>", encoding="utf-8")
        enlace = self.dir / "enlace.html"
        try:
            enlace.symlink_to(destino)
        except (OSError, NotImplementedError):
            self.skipTest("este sistema no deja crear enlaces simbólicos")
        r = self.correr("pagina", "--registro", str(self.registro), "--salida", str(enlace))
        self.assertEqual(r.returncode, 2)
        self.assertIn("enlace simbólico", r.stderr)
        self.assertEqual(destino.read_text(encoding="utf-8"), "<p>no tocar</p>")


if __name__ == "__main__":
    unittest.main()
