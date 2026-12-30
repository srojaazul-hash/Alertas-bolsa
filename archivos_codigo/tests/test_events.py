"""Eventos persistentes y política de alerta (`scoring_rules.md` §4–§5)."""

import unittest
from datetime import datetime, timedelta, timezone

from assets.cobalt.dictionary import COBALT_CONFIG
from framework.detect import Detector
from framework.events import EventBook, Evidence, confidence, event_score
from framework.store import Store

T0 = datetime(2026, 11, 23, 8, tzinfo=timezone.utc)
DETECTOR = Detector(COBALT_CONFIG)


def ev(source, cred, severity, title=None, direction=1, day=0):
    return Evidence(source, cred, title or f"{source} informa aparte", T0 + timedelta(days=day),
                    direction, severity)


class Puntuacion(unittest.TestCase):
    def test_una_fuente_de_primer_nivel_basta(self):
        self.assertAlmostEqual(event_score([ev("reuters", 1.0, 100)]), 85.0)

    def test_confirmacion_sube_confianza(self):
        dos = [ev("a", 0.55, 100, "uno dos tres"), ev("b", 0.55, 100, "cuatro cinco seis")]
        self.assertGreater(confidence(dos), 0.7)

    def test_teletipo_republicado_cuenta_una_vez(self):
        t = "Congo halts cobalt exports as prices slide"
        copias = [ev("a", 0.55, 100, t), ev("b", 0.55, 100, t), ev("c", 0.40, 100, t)]
        self.assertAlmostEqual(confidence(copias), confidence(copias[:1]))

    def test_muchos_articulos_menores_no_inflan(self):
        menores = [ev(f"m{i}", 0.7, 12, f"asunto {i} distinto{i} otro{i}") for i in range(20)]
        self.assertLessEqual(event_score(menores), 12)

    def test_web_dudosa_exagerada_no_arrastra(self):
        self.assertLess(event_score([ev("naturalnews", 0.10, 100), ev("reuters", 1.0, 20)]), 25)


class Escenario(unittest.TestCase):
    """Pasa titulares por el detector real y comprueba qué alertas salen."""

    def setUp(self):
        self.store = Store(":memory:")
        self.book = EventBook(self.store, COBALT_CONFIG)
        self.n = 0

    def tearDown(self):
        self.store.close()

    def run_day(self, day, *news):
        """news = (fuente, titular). Devuelve los motivos de alerta de ese run."""
        when = T0 + timedelta(days=day)
        for source, title in news:
            self.n += 1
            signal = DETECTOR.detect(title, "")
            self.assertIsNotNone(signal, title)
            event = self.book.attach(signal, when)
            article = self.store.add_article(url=f"https://x/{self.n}", title=title, body="",
                                             source=source, feed="t", published=when, when=when)
            self.store.add_signal(article, "cobalt", signal, event, when)
            self.book.refresh(event)
        self.book.close_stale(when)
        ids = self.book.decide(when=when)
        return [self.store.one("SELECT reason FROM alerts WHERE id=?", i)["reason"] for i in ids]

    def events(self):
        return self.book.open_events()

    def test_veto_rdc_alerta_solo(self):
        # El falso negativo de noviembre de 2026: un evento único tiene que alertar.
        self.assertEqual(self.run_day(0, ("northern_miner", "Congo to reimpose cobalt export ban")),
                         ["nuevo"])

    def test_mismo_evento_no_repite_alerta(self):
        self.run_day(0, ("reuters", "Congo suspends cobalt exports from Nov 30"))
        self.assertEqual(self.run_day(1, ("bbc", "DR Congo halts cobalt exports to lift prices")), [])
        self.assertEqual(self.run_day(2, ("rfi", "La RDC suspend ses exportations de cobalt")), [])
        self.assertEqual(len(self.events()), 1)

    def test_sube_de_nivel_al_confirmarse(self):
        self.assertEqual(self.run_day(0, ("desconocido", "Congo suspends cobalt exports")), ["nuevo"])
        self.assertEqual(self.run_day(1, ("reuters", "Kinshasa halts all cobalt shipments abroad")),
                         ["sube"])

    def test_levantar_el_veto_es_giro_y_no_mas_veto(self):
        self.run_day(0, ("reuters", "Congo suspends cobalt exports"))
        self.assertEqual(self.run_day(20, ("reuters", "Congo lifts cobalt export ban")), ["giro"])
        self.assertEqual(self.events()[0]["phase"], -1)

    def test_reimponerlo_es_otro_giro(self):
        self.run_day(0, ("reuters", "Congo suspends cobalt exports"))
        self.run_day(20, ("reuters", "Congo lifts cobalt export ban"))
        self.assertEqual(self.run_day(30, ("reuters", "Congo reimposes cobalt export ban")), ["giro"])

    def test_rumor_de_levantarlo_no_gira(self):
        self.run_day(0, ("reuters", "Congo suspends cobalt exports"))
        self.assertEqual(self.run_day(3, ("blog", "Congo could lift cobalt export ban")), [])
        self.assertEqual(self.events()[0]["phase"], 1)

    def test_noticias_mixtas_no_hacen_oscilar(self):
        # Septiembre de 2025: el veto se sustituye por cuotas y la prensa cuenta las dos cosas.
        self.run_day(0, ("reuters", "Congo to replace cobalt export ban with quotas"),
                     ("afp", "Kinshasa ends moratorium on cobalt shipments"))
        self.assertEqual(self.run_day(1, ("mining", "DRC sets limits on cobalt exports")), [])
        self.assertEqual(self.run_day(3, ("bloomberg", "Congo sticks to cobalt export quotas")), [])
        self.assertEqual(self.events()[0]["phase"], -1)

    def test_eventos_menores_distintos_no_alertan(self):
        # En la v1, siete noticias de 8 puntos sumaban 32 y disparaban.
        self.assertEqual(self.run_day(
            0, ("a", "Durban port backlog delays cargo"), ("b", "Cobalt prices jump in China"),
            ("c", "Protests near Zambia cobalt mine"), ("d", "Flood hits Indonesia nickel mine"),
            ("e", "Rebels attack village near Goma, cobalt traders watch")), [])

    def test_el_evento_envejece_y_se_cierra(self):
        self.run_day(0, ("a", "Durban port backlog delays cargo"))
        self.assertEqual(len(self.events()), 1)
        self.run_day(40)
        self.assertEqual(self.events(), [])

    def test_kivu_y_cinturon_son_eventos_distintos(self):
        self.run_day(0, ("a", "Rebels attack mine near Goma"), ("b", "Gunmen attack mine in Kolwezi"))
        self.assertEqual(len(self.events()), 2)


if __name__ == "__main__":
    unittest.main()
