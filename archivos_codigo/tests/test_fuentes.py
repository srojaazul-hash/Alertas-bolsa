"""Fuentes, salud y deduplicación. Sin red: las respuestas son simuladas."""

import unittest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from framework.models import Source
from framework.sources import (SourceError, canonical, extract_article_text, fetch_gnews,
                               fetch_newsapi, fetch_rss, run_by_host)
from framework.store import Store, normalize_url

NOW = datetime.now(timezone.utc)


class FakeSession:
    def __init__(self, content=b"", data=None, status=200):
        self.response = SimpleNamespace(content=content, status_code=status, json=lambda: data,
                                        raise_for_status=lambda: None)
        self.calls = []

    def get(self, url, **kwargs):
        self.calls.append((url, kwargs))
        return self.response


def rss(*entries):
    items = "".join(
        f"<item><title>{t}</title><link>{link}</link><pubDate>{d:%a, %d %b %Y %H:%M:%S} GMT</pubDate>"
        f"{extra}</item>" for t, link, d, extra in entries)
    return f"<?xml version='1.0'?><rss version='2.0'><channel>{items}</channel></rss>".encode()


class Extraccion(unittest.TestCase):
    """Casos AE: el texto de barras laterales no es el artículo."""

    HTML = ("<html><body><header>Menu</header><div><p>" + "Spain marked its National Day. " * 20 +
            "</p></div><div class='related'>NEWS 01:12 DRC Ebola outbreak flash flood</div>"
            "<aside>Congo cobalt mine attack in Kolwezi</aside></body></html>")

    def test_solo_parrafos(self):
        text = extract_article_text(self.HTML)
        self.assertIn("National Day", text)
        for ajeno in ("NEWS 01:12", "flash flood", "Kolwezi", "DRC"):
            self.assertNotIn(ajeno, text)

    def test_pagina_sin_parrafos(self):
        self.assertIn("Cobalt exports", extract_article_text("<div>Cobalt exports suspended</div>"))


class Nombres(unittest.TestCase):
    def test_canonical(self):
        for raw, expected in (("Reuters", "reuters"), ("BBC News", "bbc_news"),
                              ("South China Morning Post", "south_china_morning_post"),
                              ("Mining.com", "mining"), ("The Guardian", "guardian"),
                              ("S&P Global", "s_p_global"), ("Actualite.cd", "actualite"),
                              ("L'Écho", "l_echo"), ("", "desconocido")):
            with self.subTest(raw=raw):
                self.assertEqual(canonical(raw), expected)


class Url(unittest.TestCase):
    """Casos UN: el mismo artículo con URL distinta es el mismo artículo."""

    def test_normalizacion(self):
        for raw, expected in (
                ("", ""), ("acled://data_id_123", "acled://data_id_123"),
                ("https://reuters.com/a?utm_source=x&b=2", "https://reuters.com/a"),
                ("https://reuters.com/a#s", "https://reuters.com/a"),
                ("https://reuters.com/a/", "https://reuters.com/a"),
                ("https://reuters.com/", "https://reuters.com"),
                ("https://www.reuters.com/a", "https://reuters.com/a"),
                ("HTTP://Www.Reuters.COM/A/X/?r=f#s", "https://reuters.com/A/X")):
            with self.subTest(raw=raw):
                self.assertEqual(normalize_url(raw), expected)

    def test_store_reconoce_variantes(self):
        store = Store(":memory:")
        store.add_article(url="https://reuters.com/cobalt", title="Titular uno", body="x",
                          source="reuters", feed="rss", published=NOW)
        self.assertTrue(store.knows("https://www.reuters.com/cobalt/?utm=1", "otro", "Otro"))
        self.assertTrue(store.knows("https://news.google.com/xyz", "reuters", "Titular Uno!"))
        self.assertFalse(store.knows("https://bbc.com/otro", "bbc", "Titular uno"))
        self.assertEqual(store.body(store.one("SELECT * FROM articles")), "x")


class Salud(unittest.TestCase):
    """Casos SH: una fuente caída descansa, pero siempre se vuelve a probar."""

    def test_enfriamiento_y_recuperacion(self):
        store = Store(":memory:")
        for _ in range(3):
            self.assertTrue(store.should_try("x", NOW))
            store.record_fetch("x", error="fallo", when=NOW)
        self.assertFalse(store.should_try("x", NOW + timedelta(hours=8)))
        self.assertTrue(store.should_try("x", NOW + timedelta(hours=25)))
        store.record_fetch("x", error="fallo", when=NOW + timedelta(hours=25))
        self.assertFalse(store.should_try("x", NOW + timedelta(hours=30)))
        store.record_fetch("x", count=4, when=NOW + timedelta(hours=50))
        self.assertTrue(store.should_try("x", NOW + timedelta(hours=51)))


class Descarga(unittest.TestCase):
    def test_busqueda_atribuye_al_medio_real(self):
        content = rss(("Congo halts exports - Reuters", "https://news.google.com/1", NOW,
                       "<source url='https://reuters.com'>Reuters</source>"))
        item = fetch_rss(FakeSession(content), Source("busqueda", "https://x", kind="aggregator"))[0]
        self.assertEqual((item.source, item.title, item.has_page), ("reuters", "Congo halts exports", False))

    def test_descarta_lo_viejo(self):
        content = rss(("Viejo", "https://a/1", NOW - timedelta(days=5), ""),
                      ("Nuevo", "https://a/2", NOW, ""))
        self.assertEqual([i.title for i in fetch_rss(FakeSession(content), Source("a", "https://a"))],
                         ["Nuevo"])

    def test_feed_vacio_es_fallo_pero_busqueda_vacia_no(self):
        vacio = FakeSession(rss())
        with self.assertRaises(SourceError):
            fetch_rss(vacio, Source("a", "https://a"))
        self.assertEqual(fetch_rss(vacio, Source("b", "https://b", kind="aggregator")), [])

    def test_apis(self):
        article = {"url": "https://reuters.com/a", "title": "Cobalt news", "description": "d",
                   "publishedAt": NOW.isoformat(), "source": {"name": "Reuters"}}
        removed = {**article, "title": "[Removed]"}
        news = fetch_newsapi(FakeSession(data={"status": "ok", "articles": [article, removed]}), "k", "q", "en")
        gnews = fetch_gnews(FakeSession(data={"articles": [article]}), "k", "q", "en")
        self.assertEqual([i.source for i in news + gnews], ["reuters", "reuters"])

    def test_error_de_api_no_revela_la_clave(self):
        for fetch in (fetch_newsapi, fetch_gnews):
            session = FakeSession(data={}, status=401)
            with self.assertRaises(SourceError) as caught:
                fetch(session, "CLAVE-SECRETA", "q", "en")
            self.assertNotIn("CLAVE-SECRETA", str(caught.exception))
            url, kwargs = session.calls[0]
            self.assertNotIn("CLAVE-SECRETA", url + str(kwargs["params"]))

    def test_un_fallo_no_detiene_al_resto(self):
        def rota():
            raise ValueError("x")
        results = run_by_host([("a", rota), ("b", lambda: 1), ("c", lambda: 2)], workers=2)
        self.assertIsInstance(results[0][1], ValueError)
        self.assertEqual([r for r, _ in results[1:]], [1, 2])


if __name__ == "__main__":
    unittest.main()
