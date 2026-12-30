"""assets.feeds — Fuentes compartidas y generador de feeds de búsqueda.

La ingesta es única: cada feed se descarga una vez por ejecución aunque lo usen
varios assets. Estado de cada fuente y descartes: `data_sources.md`.
"""

from urllib.parse import urlencode

from framework.models import Source

FEEDS = (
    # Minería
    Source("northern_miner", "https://www.northernminer.com/feed/", full_text=True),
    Source("international_mining", "https://im-mining.com/feed/"),
    Source("mining_technology", "https://www.mining-technology.com/feed/"),
    Source("australian_mining", "https://www.australianmining.com.au/feed/"),
    Source("resource_world", "https://resourceworld.com/feed/"),
    Source("cobalt_institute", "https://www.cobaltinstitute.org/category/news/feed/", full_text=True),
    # África
    Source("africanews", "https://www.africanews.com/feed/", full_text=True),
    Source("rfi_english", "https://www.rfi.fr/en/rss", full_text=True),
    Source("rfi_afrique", "https://www.rfi.fr/fr/afrique/rss", lang="fr", full_text=True),
    Source("allafrica", "https://allafrica.com/tools/headlines/rdf/latest/headlines.rdf"),
    Source("bbc_africa", "https://feeds.bbci.co.uk/news/world/africa/rss.xml"),
    Source("club_of_mozambique", "https://clubofmozambique.com/feed/"),
    Source("lusaka_times", "https://www.lusakatimes.com/feed/"),
    Source("reliefweb", "https://reliefweb.int/updates/rss.xml?country=cod"),
    # Asia
    Source("antara", "https://en.antaranews.com/rss/business-investment.xml"),
    Source("mongabay", "https://news.mongabay.com/feed/"),
    # Materias primas
    Source("cnbc_commodities",
           "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=10001147"),
    Source("oilprice", "https://oilprice.com/rss/main"),
    Source("investing", "https://www.investing.com/rss/news_25.rss"),
    Source("gdacs", "https://www.gdacs.org/xml/rss.xml"),
)

_LOCALES = {
    "en": {"hl": "en-US", "gl": "US", "ceid": "US:en"},
    "fr": {"hl": "fr", "gl": "FR", "ceid": "FR:fr"},
    "es": {"hl": "es-419", "gl": "CL", "ceid": "CL:es-419"},
}


def search_feeds(asset: str, queries: dict, days: int = 2) -> tuple:
    """Feeds RSS de búsqueda de Google News, uno por consulta.

    Traen titular y medio (Reuters, FT, Bloomberg…) sin cuerpo. Basta: las reglas
    puntúan titulares. En mayo se quitaron porque "devolvían 0 artículos", pero eran
    consultas sin `when:`, que ordenan por relevancia y caen fuera del filtro de 48 h.
    """
    feeds = []
    for lang, texts in queries.items():
        for i, text in enumerate(texts, 1):
            params = {"q": f"{text} when:{days}d", **_LOCALES[lang]}
            feeds.append(Source(f"busqueda_{asset}_{lang}{i}",
                                "https://news.google.com/rss/search?" + urlencode(params),
                                kind="aggregator", lang=lang))
    return tuple(feeds)
