"""Detección: límites de palabra, zonas, dirección y regresiones de auditorías reales.

Los titulares de auditorías están reescritos con palabras propias; el texto original de
los medios no se versiona.
"""

import unittest

from assets.cobalt.dictionary import COBALT_CONFIG
from assets.copper.dictionary import COPPER_CONFIG
from framework.detect import Detector
from framework.text import Document, compile_terms, normalize
from tests.articulos_sinteticos import build_test_articles

COBALT, COPPER = Detector(COBALT_CONFIG), Detector(COPPER_CONFIG)
ALERTA = COBALT_CONFIG.alert_min


def severity(title, body="", detector=COBALT):
    signal = detector.detect(title, body)
    return signal.severity if signal else 0.0


def zones(text, cfg=COBALT_CONFIG):
    doc = Document(text, "", compile_terms(cfg.anchor_exclusions))
    return {z.code for z in cfg.zones if compile_terms(z.terms).search(doc.text)}


class LimitesDePalabra(unittest.TestCase):
    """Casos WB y GB de la v1: el matching nunca es por substring."""

    def count(self, text, term):
        return len(compile_terms([term]).findall(normalize(text)))

    def test_keywords(self):
        for text, term, expected in (
                ("transport strike at Mombasa", "port strike", 0),
                ("the port strike at Durban port", "port strike", 1),
                ("couple of issues reported", "coup", 0),
                ("DRC coup attempt in Kinshasa", "coup", 1),
                ("banana export from Ecuador", "ban", 0),
                ("export ban announced on cobalt", "ban", 1),
                ("diamond mine shutdown reported", "mine", 1),
                ("analysts examine carefully the situation", "mine", 0)):
            with self.subTest(text=text, term=term):
                self.assertEqual(self.count(text, term), expected)

    def test_zonas(self):
        self.assertNotIn("RDC-ESTE", zones("Benin Niger relations summit in West Africa"))
        self.assertIn("RDC-ESTE", zones("Heavy fighting reported in Goma and Bukavu this week"))
        self.assertIn("RDC-CINTURON", zones("cobalt mining halted near Kolwezi in the DRC"))
        self.assertEqual(zones("clashes between the Salamat and Beni Halba tribes in Sudan"), set())
        self.assertEqual(zones("the industrial fan delivers 500 cfm of airflow"), set())
        self.assertIn("MOZAMBIQUE", zones("cargo rerouted through the Beira corridor in Mozambique"))

    def test_ancla(self):
        self.assertTrue(COBALT.mentions_asset("global cobalt supply tightens", ""))
        self.assertFalse(COBALT.mentions_asset("political tension rises across the region", ""))

    def test_cobalto_que_no_es_el_mineral(self):
        for title in ("Hackers use Cobalt Strike beacon", "GM recalls Chevrolet Cobalt sedans",
                      "The cobalt blue dress of the season"):
            with self.subTest(title=title):
                self.assertFalse(COBALT.mentions_asset(title, ""))

    def test_apostrofo_tipografico(self):
        self.assertEqual(normalize("Coup d’État"), "coup d'etat")

    def test_nacionalidad_de_la_empresa_no_es_zona(self):
        self.assertEqual(zones("Canadian company suspends mine in Pakistan"), {"ASIA-CENTRAL"})


class ArticulosHistoricos(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.signals = [COBALT.detect(a["title"], a["body"]) for a in build_test_articles()]

    def signal(self, number):
        return self.signals[number - 1]

    def test_01_ataque_en_kolwezi_alerta(self):
        self.assertGreaterEqual(self.signal(1).severity, ALERTA)
        self.assertEqual(self.signal(1).zone, "RDC-CINTURON")

    def test_02_bomboneria_limite_conocido_de_las_reglas(self):
        # "Workers on strike at Cobalt Chocolatiers in Lubumbashi": sin entender el texto
        # es indistinguible de una huelga minera. Lo resuelve la capa LLM (spec §8).
        self.assertIsNotNone(self.signal(2))

    def test_03_escasez_en_china_queda_en_observacion(self):
        self.assertIsNotNone(self.signal(3))
        self.assertLess(self.signal(3).severity, ALERTA)

    def test_04_semiconductores_no_alerta(self):
        self.assertTrue(self.signal(4) is None or self.signal(4).severity < ALERTA)

    def test_05_rutina_en_indonesia_solo_se_observa(self):
        # Menciona un "supply deficit" exagerado: señal débil esperada, también en la v1.
        self.assertLess(self.signal(5).severity, ALERTA)

    def test_06_huelga_reanudada_gana_a_la_mencion_cancelada(self):
        self.assertEqual(self.signal(6).direction, 1)
        self.assertGreaterEqual(self.signal(6).severity, ALERTA)

    def test_07_coup_de_grace_no_tapa_el_golpe_real(self):
        self.assertGreaterEqual(self.signal(7).severity, 30)

    def test_08_escasez_de_barcos_cancelada_no_puntua(self):
        self.assertTrue(self.signal(8) is None or self.signal(8).severity < 15)

    def test_09_lfp_no_sustituye_apoya_la_demanda(self):
        self.assertGreaterEqual(self.signal(9).direction, 1)

    def test_10_despliegue_militar_en_minas_se_detecta(self):
        self.assertEqual(self.signal(10).category, "GEO-CONFLICT")
        self.assertGreaterEqual(self.signal(10).severity, 15)


class VetoDeExportacion(unittest.TestCase):
    """Variantes del evento que la v1 perdía: solo reconocía "export ban" literal."""

    def test_formas_de_decirlo(self):
        for title in ("Kinshasa halts shipments of cobalt abroad", "Congo bans exports of cobalt",
                      "DRC suspends cobalt exports until further notice",
                      "Congo reimposes embargo on cobalt exports",
                      "La RDC gèle à nouveau les exportations de cobalt",
                      "La RDC impose un embargo sur le cobalt",
                      "RD Congo suspende las exportaciones de cobalto"):
            with self.subTest(title=title):
                signal = COBALT.detect(title, "")
                self.assertIsNotNone(signal)
                self.assertEqual(signal.category, "REG-EXPORT-BAN")
                self.assertEqual(signal.direction, 1)
                self.assertGreaterEqual(signal.severity, 60)

    def test_alivio(self):
        for title in ("Congo lifts cobalt export ban", "DRC to end ban on cobalt exports",
                      "Cobalt export ban lifted by Congo", "Congo resumes cobalt exports",
                      "La RDC lève l'embargo sur le cobalt"):
            with self.subTest(title=title):
                self.assertEqual(COBALT.detect(title, "").direction, -1)

    def test_trampas_de_direccion(self):
        for title in ("Congo export freeze lifted cobalt prices sharply",
                      "Congo resumes export ban on cobalt",
                      "Chile orders open-ended halt of cobalt mine"):
            with self.subTest(title=title):
                self.assertEqual(COBALT.detect(title, "").direction, 1)

    def test_condicional_pesa_menos(self):
        self.assertLess(severity("Congo could ban cobalt exports"), severity("Congo bans cobalt exports"))


class MedidaDeDiciembre(unittest.TestCase):
    """Fallos vistos al medir con titulares nuevos (2026-12-30), reescritos."""

    def check(self, detector, title, category, direction):
        with self.subTest(title=title):
            signal = detector.detect(title, "")
            self.assertIsNotNone(signal)
            self.assertEqual((signal.category, signal.direction), (category, direction))

    def test_fin_de_ano_no_es_fin_del_veto(self):
        for when in ("by end of year", "until the end of 2026", "at year-end"):
            self.check(COBALT, f"Producer sees unsold cobalt {when} due to Congo export ban",
                       "REG-EXPORT-BAN", 1)
        self.check(COBALT, "Congo to end cobalt export ban", "REG-EXPORT-BAN", -1)

    def test_suavizar_el_embargo_es_alivio(self):
        self.check(COBALT, "La RDC assouplit l'embargo sur ses exportations de cobalt", "REG-EXPORT-BAN", -1)

    def test_limites_sin_decir_exportacion(self):
        self.check(COBALT, "Miner criticises Congo cobalt curbs", "REG-EXPORT-LIMIT", 1)

    def test_produccion_que_cae(self):
        self.check(COPPER, "Chile copper output falls 9% in July", "OPS-CUT", 1)
        self.check(COPPER, "La producción de cobre en Chile cae un 9% en julio", "OPS-CUT", 1)
        signal = COPPER.detect("Copper falls as China industrial production rises", "")
        self.assertNotEqual(signal and signal.category, "OPS-CUT")

    def test_nueva_oferta_es_contexto_y_nunca_alerta(self):
        for title in ("Board approves big copper mine expansion in Chile",
                      "Minera impulsa ampliación de mina de cobre en Chile"):
            self.check(COPPER, title, "OPS-EXPANSION", -1)
            self.assertLess(severity(title, detector=COPPER), COPPER_CONFIG.alert_min)

    def test_acumular_reservas_sube_la_demanda(self):
        self.check(COBALT, "Pentagon moves to stockpile cobalt", "DEM-SURGE", 1)


class EventosConocidos(unittest.TestCase):
    """Un hecho mayor contado por una agencia tiene que poder alertar por sí solo.

    Es el fallo que motivó la v2: el veto de la RDC se detectó cinco veces y nunca alertó.
    """

    def test_una_agencia_basta(self):
        for detector, title in (
                (COBALT, "Congo suspends cobalt exports"),
                (COBALT, "Congo blocks exports from the Tenke Fungurume copper and cobalt mine"),
                (COPPER, "Panama orders closure of First Quantum copper mine"),
                (COPPER, "Freeport declares force majeure at Grasberg"),
                (COPPER, "Ivanhoe suspends underground mining at Kakula after seismic activity"),
                (COPPER, "Workers go on strike at Escondida mine")):
            with self.subTest(title=title):
                self.assertGreaterEqual(0.85 * severity(title, detector=detector), detector.cfg.alert_min)

    def test_huelgas_que_acaban_y_que_no(self):
        for title, direction in (("Union suspends strike at Chile copper mine", -1),
                                 ("Miner removes striking workers at Chile copper mine", 1),
                                 ("Strike suspends output at Chile copper mine", 1)):
            with self.subTest(title=title):
                self.assertEqual(COPPER.detect(title, "").direction, direction)

    def test_pedir_sanciones_no_es_imponerlas(self):
        self.assertLess(severity("Chile's president seeks sanctions against copper miner", detector=COPPER),
                        ALERTA)


class RuidoDeAuditorias(unittest.TestCase):
    """Falsos positivos del audit del 2026-12-02, más los del primer ciclo de la v2."""

    def test_no_alertan(self):
        for title in ("UN reviews armed conflict in Liberia",
                      "Zimbabwean recruit killed in Russian army amid armed conflict",
                      "Mozambique strengthens maritime security after armed conflict",
                      "Armed conflict displaces thousands in South Sudan",
                      "Zambia-DRC power interconnector to run through Kasumbalesa",
                      "Hundreds baptised in Kasumbalesa",
                      "Army colonel denies coup d'etat rumours in Guinea",
                      "African Union condemns military strikes on Cuba"):
            with self.subTest(title=title):
                self.assertLess(severity(title), 15)

    def test_transporte_sin_mineral_solo_se_observa(self):
        self.assertLess(severity("South African rail strike delays commuters"), 20)

    def test_titular_que_niega_manda_sobre_el_cuerpo(self):
        cuerpo = "Rumours said Congo would ban cobalt exports. Congo bans exports, blogs claimed."
        self.assertLess(severity("Congo denies ban on cobalt exports", cuerpo), ALERTA)

    def test_mencion_al_fondo_pesa_la_mitad(self):
        relleno = "The company reported quarterly results in line with expectations. " * 20
        eco = severity("Glencore reports results", relleno + "Congo suspended cobalt exports.")
        noticia = severity("Congo suspended cobalt exports")
        self.assertLessEqual(eco, noticia * 0.5)

    def test_conflicto_en_kivu_no_equivale_a_uno_en_katanga(self):
        kivu = severity("Rebels attack mine near Goma, cobalt traders alarmed")
        katanga = severity("Rebels attack mine near Kolwezi, cobalt traders alarmed")
        self.assertLess(kivu, 15)
        self.assertGreaterEqual(katanga, ALERTA)

    def test_exploracion_no_es_huelga(self):
        self.assertEqual(severity("Explorer extends copper strike to 360 metres", detector=COPPER), 0)


class Cobre(unittest.TestCase):
    def test_parada_en_chile_alerta(self):
        self.assertGreaterEqual(
            severity("Chile orders halt of Los Bronces copper mine", detector=COPPER), ALERTA)

    def test_huelga_evitada_es_alivio(self):
        signal = COPPER.detect("Sindicato de Escondida firma contrato y evita huelga", "")
        self.assertEqual(signal.direction, -1)

    def test_puente_hundido_no_es_caida_de_precio(self):
        signal = COPPER.detect("Zambia bridge collapse disrupts copper route", "")
        self.assertEqual(signal.category, "LOG-ROAD")


if __name__ == "__main__":
    unittest.main()
