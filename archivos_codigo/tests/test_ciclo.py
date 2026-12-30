"""Ciclo completo sin red: pipeline, correo, analista, papel, LLM y documentación."""

import contextlib
import io
import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import run
from assets import ASSETS
from framework import analyst, cycle, notifier, paper, pipeline
from framework.docs import render
from framework.events import EventBook
from framework.llm import Gemini, extractor
from framework.outcomes import entry_index, excess_return
from framework.settings import REPO, Settings
from framework.sources import Item
from framework.store import Store, iso, now

COBALT = {"cobalt": ASSETS["cobalt"]}
VETO = "Congo suspends cobalt exports until further notice"


def item(title, source="reuters", hours=2, url=None):
    return Item(url or f"https://{source}.com/{abs(hash(title))}", title, "", source, "prueba",
                now() - timedelta(hours=hours), has_page=False)


class Base(unittest.TestCase):
    def setUp(self):
        self.store = Store(":memory:")
        self.settings = Settings(Path("."), {})
        self.addCleanup(self.store.close)

    def cycle(self, *items, assets=COBALT, sent=True, llm=None):
        """Un ciclo entero con noticias dadas. Devuelve los asuntos enviados."""
        subjects = []

        def send(settings, subject, html):
            subjects.append((subject, html))
            return sent
        with mock.patch.object(pipeline, "collect", return_value=list(items)), \
                mock.patch.object(cycle.prices, "update", return_value=0), \
                mock.patch.object(notifier, "send", side_effect=send), \
                mock.patch.object(cycle, "weekly_digest"), \
                mock.patch.object(Gemini, "create", return_value=llm):
            cycle.full_cycle(self.store, assets, self.settings)
        return subjects


class Correo(Base):
    def test_alerta_unica_y_explicada(self):
        sent = self.cycle(item(VETO))
        self.assertEqual(len(sent), 1)
        subject, html = sent[0]
        self.assertIn("ROJO", subject)
        for expected in ("reuters.com", "prominencia", "Lectura del analista", "Qué la invalidaría"):
            self.assertIn(expected, html)
        self.assertEqual(self.cycle(item(VETO)), [])

    def test_correo_fallido_se_reintenta(self):
        # La v1 daba la alerta por enviada aunque fallase el SMTP.
        self.assertEqual(len(self.cycle(item(VETO), sent=False)), 1)
        self.assertEqual(len(self.cycle()), 1)
        self.assertEqual(self.cycle(), [])

    def test_asset_sin_validar_no_manda_correo(self):
        noticia = item("Chile orders halt of Los Bronces copper mine")
        self.assertEqual(self.cycle(noticia, assets={"copper": ASSETS["copper"]}), [])
        self.assertEqual(self.store.one("SELECT mode FROM alerts")["mode"], "silencio")

    def test_titular_hostil_se_escapa(self):
        _, html = self.cycle(item(VETO + " <script>alert(1)</script>"))[0]
        self.assertNotIn("<script>", html)

    def test_lo_secundario_no_bloquea_la_alerta(self):
        with mock.patch.object(cycle.analyst, "analyze", side_effect=RuntimeError("x")), \
                self.assertLogs("framework.cycle", "ERROR"):
            self.assertEqual(len(self.cycle(item(VETO))), 1)


class Ingesta(Base):
    def test_fuente_rota_no_detiene_el_ciclo(self):
        def fetch(session, source):
            if source.name == "northern_miner":
                raise ConnectionError("caída")
            return [item(VETO)] if source.name == "africanews" else []
        with mock.patch.object(pipeline.sources, "fetch_rss", side_effect=fetch), \
                mock.patch.object(pipeline.sources, "run_by_host", side_effect=lambda jobs, w: [
                    _attempt(job) for _, job in jobs]):
            items = pipeline.collect(self.store, None, COBALT, self.settings)
        self.assertEqual([i.title for i in items], [VETO])
        self.assertEqual(self.store.one("SELECT failures f FROM health WHERE source='northern_miner'")["f"], 1)

    def test_mismo_articulo_por_dos_vias_cuenta_una_vez(self):
        self.cycle(item(VETO, url="https://reuters.com/a"), item(VETO, url="https://news.google.com/b"))
        self.assertEqual(self.store.one("SELECT COUNT(*) n FROM signals")["n"], 1)

    def test_importar_no_crea_archivos(self):
        with tempfile.TemporaryDirectory() as folder:
            Settings(Path(folder), {}).db_path
            self.assertEqual(list(Path(folder).iterdir()), [])


def _attempt(job):
    try:
        return job(), None
    except Exception as exc:
        return None, exc


class Analista(Base):
    def test_formato_y_determinismo(self):
        self.cycle(item(VETO))
        row = self.store.one("SELECT * FROM analyses")
        data, output = json.loads(row["input"]), json.loads(row["output"])
        analyst.validate(output)
        self.assertEqual(analyst.by_rules(data), output)
        self.assertAlmostEqual(sum(s["probabilidad"] for s in output["escenarios"]), 1.0, places=2)

    def test_alivio_invierte_el_sentido(self):
        self.cycle(item("Congo lifts cobalt export ban"))
        output = json.loads(self.store.one("SELECT output FROM analyses")["output"])
        self.assertEqual({a["direccion"] for a in output["activos_afectados"]}, {"bajista"})

    def test_validador_rechaza_formas_incorrectas(self):
        self.cycle(item(VETO))
        good = json.loads(self.store.one("SELECT output FROM analyses")["output"])
        for change in ({"horizonte_estimado": "pronto"}, {"probabilidad_materializacion": 1.4},
                       {"riesgos_clave": "uno"}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                analyst.validate({**good, **change})


class Papel(Base):
    START = datetime(2026, 3, 2, 8, tzinfo=timezone.utc)

    def prices(self, ticker, closes, start="2026-01-05"):
        day = datetime.strptime(start, "%Y-%m-%d")
        for close in closes:
            while day.weekday() > 4:
                day += timedelta(days=1)
            self.store.db.execute("INSERT OR REPLACE INTO prices VALUES(?,?,?)",
                                  (ticker, day.strftime("%Y-%m-%d"), close))
            day += timedelta(days=1)

    def trade(self, after, side=1):
        """Operación abierta el 2 de marzo (sesión 40) con `after` como cierres siguientes."""
        self.prices("REMX", [100 + (i % 2) for i in range(40)] + [100] + after)
        event = self.store.insert("events", asset="cobalt", grp="g", zone_grp="z", category="REG-EXPORT-BAN",
                                  zone="RDC", phase=1, phase_start=iso(self.START), opened=iso(self.START),
                                  last_evidence=iso(self.START))
        alert = self.store.insert("alerts", event_id=event, reason="nuevo", level="ROJO", score=85, phase=1,
                                  created=iso(self.START))
        output = {"activos_afectados": [{"ticker": "REMX", "conviccion": 0.5, "razon": "r",
                                         "direccion": "alcista" if side > 0 else "bajista"}]}
        self.store.insert("analyses", alert_id=alert, engine="reglas", created=iso(self.START), input="{}",
                          output=json.dumps(output))
        ids = paper.open_trades(self.store, COBALT, [alert], self.START)
        paper.settle(self.store)
        self.alert = alert
        return self.store.one("SELECT * FROM trades WHERE id=?", ids[0]) if ids else None

    def test_entra_al_cierre_siguiente_con_5_por_ciento(self):
        t = self.trade([101])
        self.assertEqual((t["entry_date"], t["notional"], t["exit"]), ("2026-03-02", 5000.0, None))
        self.assertAlmostEqual(t["entry"], 100.1)

    def test_salidas(self):
        for closes, side, reason in (([99, 94, 120], 1, "stop"), ([105, 112, 90], 1, "objetivo"),
                                     ([106], -1, "stop"), ([100] * 25, 1, "tiempo")):
            with self.subTest(reason=reason, side=side):
                self.setUp()
                self.assertEqual(self.trade(closes, side)["exit_reason"], reason)

    def test_giro_del_evento_cierra(self):
        self.trade([101])
        event = self.store.one("SELECT event_id e FROM alerts")["e"]
        self.store.insert("alerts", event_id=event, reason="giro", level="ROJO", score=85, phase=-1,
                          created=iso(self.START + timedelta(days=1)))
        self.prices("REMX", [101, 102], start="2026-03-04")
        paper.settle(self.store)
        self.assertEqual(self.store.one("SELECT exit_reason r FROM trades")["r"], "giro del evento")

    def test_no_opera_valores_con_demasiado_ruido(self):
        with mock.patch.object(paper, "MAX_DAILY_MOVE", 0.001):
            self.assertIsNone(self.trade([101]))

    def test_una_posicion_por_valor(self):
        self.trade([101])
        self.assertEqual(paper.open_trades(self.store, COBALT, [self.alert], self.START), [])

    def test_metricas_y_curva(self):
        self.trade([105, 112])
        m = paper.metrics(self.store)
        self.assertEqual((m["cerradas"], m["aciertos"], m["sharpe"]), (1, 1.0, None))
        self.assertAlmostEqual(paper.equity_curve(self.store)[-1][1], paper.CAPITAL + m["resultado"], places=2)

    def test_no_mira_al_futuro(self):
        dates = ["2026-03-02", "2026-03-03"]
        tarde = datetime(2026, 3, 2, 22, tzinfo=timezone.utc)
        self.assertEqual(entry_index(dates, tarde), 1)
        # Shanghái ya ha cerrado a las 08:00 UTC: no se puede entrar a ese precio.
        self.assertEqual(entry_index(dates, self.START, "603799.SS"), 1)
        self.assertEqual(entry_index(dates, self.START, "REMX"), 0)
        self.assertIsNone(excess_return({d: 1 for d in dates}, {d: 1 for d in dates}, self.START, 5))


class FakeGemini(Gemini):
    def __init__(self, store, mode, answer=None, error=None):
        super().__init__(store, Settings(Path("."), {}), mode, SimpleNamespace(models=self))
        self.answer, self.error, self.asked = answer, error, 0

    def generate_content(self, **kwargs):
        self.asked += 1
        if self.error:
            raise self.error
        return SimpleNamespace(text=json.dumps(self.answer))


class CapaLLM(Base):
    NO = {"relevante": False, "categoria": "LAB-STRIKE", "zona": "RDC", "direccion": "aprieta",
          "modalidad": "hecho", "certeza": 0.9, "motivo": "es una bombonería"}
    TITLE = "Workers on strike at Cobalt Chocolatiers in Lubumbashi"

    def signals(self, llm):
        store = self.store
        cfg = ASSETS["cobalt"]
        from framework.detect import Detector
        return pipeline.ingest(store, [item(self.TITLE)], {"cobalt": Detector(cfg)},
                               {"cobalt": EventBook(store, cfg)}, 1, None, extractor(llm, COBALT)).signals

    def test_on_descarta_lo_irrelevante(self):
        self.assertEqual(self.signals(FakeGemini(self.store, "on", self.NO)), 1 - 1)

    def test_shadow_no_cambia_nada_pero_guarda(self):
        self.assertEqual(self.signals(FakeGemini(self.store, "shadow", self.NO)), 1)
        self.assertEqual(self.store.one("SELECT ok FROM llm_calls")["ok"], 1)

    def test_respuesta_invalida_conserva_las_reglas(self):
        self.assertEqual(self.signals(FakeGemini(self.store, "on", {"relevante": False})), 1)

    def test_cuota_agotada_deja_de_llamar(self):
        llm = FakeGemini(self.store, "on", error=RuntimeError("429 RESOURCE_EXHAUSTED"))
        with self.assertLogs("framework.llm", "ERROR"):
            self.assertEqual(self.signals(llm), 1)
        self.assertIsNone(llm._ask("x", "y", {}))
        self.assertEqual(llm.asked, 1)

    def test_apagado_por_defecto(self):
        self.assertIsNone(Gemini.create(self.store, Settings(Path("."), {"GEMINI_API_KEY": "x"})))


class Ordenes(unittest.TestCase):
    """`run estado` es lo que se mira para saber si el sistema vive: no puede engañar."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.settings = Settings(Path(folder.name), {})
        quiet = mock.patch.object(run, "setup_logging")
        quiet.start()
        self.addCleanup(quiet.stop)

    def status(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            run.cmd_estado(self.settings, [])
        return out.getvalue()

    def broken_cycle(self, error):
        with mock.patch.object(Gemini, "create", side_effect=error), self.assertLogs("run", "ERROR"):
            self.assertEqual(run.cmd_ciclo(self.settings, []), 1)

    def test_sin_ciclos_lo_dice(self):
        text = self.status()
        self.assertIn("Ningún ciclo", text)
        self.assertIn("alertas.db", text)
        self.assertNotIn("ninguna", text)       # "sin fallos" sería mentira: no se ha probado nada

    def test_fallo_antes_de_arrancar_queda_registrado(self):
        self.broken_cycle(RuntimeError("fallo temprano"))
        self.assertIn("fallo temprano", self.status())

    def test_un_solo_fallo_ya_se_ve(self):
        # Con el umbral en 3 seguidos, tras el primer ciclo siempre parecía todo bien.
        store = Store(self.settings.db_path)
        store.insert("runs", started=iso(now()), finished=iso(now()))
        store.record_fetch("busqueda_cobalt_en1", error="HTTPError: 429 Client Error for url: https://x.test/q")
        store.record_fetch("busqueda_cobalt_en2", count=43)
        store.db.execute("INSERT INTO prices VALUES('REMX', '2026-12-29', 50)")
        store.db.commit()
        store.close()
        text = self.status()
        self.assertIn("1 de 2", text)
        self.assertIn("busqueda_cobalt_en1", text)
        self.assertIn("429", text)
        self.assertNotIn("https://", text)
        self.assertIn("2026-12-29", text)

    def test_fallo_no_ensucia_la_ejecucion_anterior(self):
        store = Store(self.settings.db_path)
        store.insert("runs", started=iso(now()), finished=iso(now()))
        store.db.commit()
        store.close()
        self.broken_cycle(RuntimeError("fallo temprano"))
        lines = [l for l in self.status().splitlines() if "nuevos=" in l]
        self.assertEqual(len(lines), 2)
        self.assertTrue(lines[1].endswith("ok"))


class Documentacion(unittest.TestCase):
    def test_tablas_generadas_al_dia(self):
        for name, cfg in ASSETS.items():
            with self.subTest(asset=name):
                self.assertEqual((REPO / "docs" / "generado" / f"{name}.md").read_text(encoding="utf-8"),
                                 render(cfg), "ejecuta `python -m run docs`")


if __name__ == "__main__":
    unittest.main()
