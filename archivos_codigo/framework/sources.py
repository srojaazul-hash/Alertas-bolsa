"""framework.sources — Descarga de noticias: RSS, NewsAPI y GNews.

Todo sale con la misma forma (`Item`). El nombre del medio se normaliza con
`canonical` para que "Reuters" cuente como la misma fuente llegue por donde llegue.
"""

import logging
import re
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import List, Optional
from urllib.parse import urlsplit

import feedparser
import requests
from bs4 import BeautifulSoup
from dateutil import parser as dateparser

from framework.models import Source
from framework.text import normalize

log = logging.getLogger("framework.sources")

MAX_AGE_HOURS = 48
MAX_BODY = 8000
_TIMEOUT = 20
_MIN_PARAGRAPH_CHARS = 300
# Pausa entre peticiones al mismo servidor. Google News responde 429 si se le piden
# varias seguidas; GNews limita por segundo.
HOST_PAUSE = {"news.google.com": 4.0, "gnews.io": 2.0}
DEFAULT_PAUSE = 1.0


class SourceError(Exception):
    pass


@dataclass
class Item:
    url: str
    title: str
    body: str
    source: str             # medio que firma (canónico)
    feed: str               # por dónde ha llegado
    published: datetime
    has_page: bool = True   # False: la URL es una redirección que no da el artículo


_SUFFIX = re.compile(r"\.(com|net|org|cd|info|news|fr|cl|co\.uk|co\.za|co|us|io)$")


def canonical(name: str) -> str:
    """"The Guardian" → guardian · "Mining.com" → mining · "S&P Global" → s_p_global"""
    text = _SUFFIX.sub("", normalize(name))
    text = re.sub(r"^(the|www\.)\s*", "", text)
    return "_".join(re.findall(r"[a-z0-9]+", text)) or "desconocido"


def make_session(contact: str = "") -> requests.Session:
    session = requests.Session()
    suffix = f"; contact: {contact}" if contact else ""
    session.headers.update({
        "User-Agent": f"CommoditySupplyMonitor/2.0 (research bot{suffix})",
        "Accept": "application/rss+xml, application/xml, text/xml, text/html, */*",
        "Accept-Language": "en,fr;q=0.8,es;q=0.7",
    })
    return session


def extract_article_text(html: str, max_chars: int = MAX_BODY) -> str:
    """Cuerpo del artículo, solo de los <p>.

    Nunca `get_text()` de la página entera: africanews ponía "DRC Ebola outbreak" en
    la barra lateral de todas sus páginas y todo artículo heredaba la zona RDC
    (2026-10-15). Solo se usa la página completa si apenas hay párrafos.
    """
    soup = BeautifulSoup(html, "lxml")
    for tag in soup(["script", "style", "nav", "footer", "header", "aside", "form"]):
        tag.decompose()
    text = " ".join(p.get_text(" ", strip=True) for p in soup.find_all("p"))
    if len(text) < _MIN_PARAGRAPH_CHARS:
        text = soup.get_text(" ", strip=True)
    return text[:max_chars]


def run_by_host(jobs: list, workers: int = 1) -> list:
    """Ejecuta [(host, función)] y devuelve [(resultado, error)] en el mismo orden.

    Nunca hay dos peticiones a la vez al mismo servidor. En la VM (1 GB, CPU
    compartida) se usa un solo hilo; `ALERT_WORKERS` permite más en otra máquina.
    """
    groups = {}
    for i, (host, job) in enumerate(jobs):
        groups.setdefault(host, []).append((i, job))
    results = [None] * len(jobs)

    def work(host):
        for n, (i, job) in enumerate(groups[host]):
            if n:
                time.sleep(HOST_PAUSE.get(host, DEFAULT_PAUSE))
            try:
                results[i] = (job(), None)
            except Exception as exc:
                results[i] = (None, exc)

    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        list(pool.map(work, groups))
    return results


def fetch_page(session, url: str) -> Optional[str]:
    """Texto de la página, o None. Un fallo aquí no es grave: queda el resumen."""
    try:
        resp = session.get(url, timeout=_TIMEOUT)
        resp.raise_for_status()
        if "html" not in resp.headers.get("Content-Type", "html"):
            return None
        return extract_article_text(resp.text)
    except Exception as exc:
        log.debug("página no descargada %s: %s", url, exc)
        return None


def _fresh(published: datetime) -> bool:
    return datetime.now(timezone.utc) - published <= timedelta(hours=MAX_AGE_HOURS)


def _plain(html: str) -> str:
    return BeautifulSoup(html or "", "lxml").get_text(" ", strip=True)[:MAX_BODY]


def _entry_date(entry) -> Optional[datetime]:
    for field in ("published_parsed", "updated_parsed", "created_parsed"):
        value = entry.get(field)
        if value:
            return datetime(*value[:6], tzinfo=timezone.utc)
    return None


def fetch_rss(session, source: Source) -> List[Item]:
    resp = session.get(source.url, timeout=_TIMEOUT)
    resp.raise_for_status()
    feed = feedparser.parse(resp.content)
    if not feed.entries and (feed.bozo or source.kind != "aggregator"):
        # Una búsqueda puede no traer nada; el feed de un medio, no.
        raise SourceError("feed sin entradas")
    items = []
    for entry in feed.entries:
        title, link = _plain(entry.get("title", "")), entry.get("link", "")
        published = _entry_date(entry)
        if not title or not link:
            continue
        # Sin fecha no se puede saber si es noticia: se trata como de ahora.
        published = min(published or datetime.now(timezone.utc), datetime.now(timezone.utc))
        if not _fresh(published):
            continue
        medium, body = source.name, _plain(entry.get("summary", ""))
        if source.kind == "aggregator":
            outlet = (entry.get("source") or {}).get("title", "")
            if outlet:
                title = title[:-len(outlet) - 3] if title.endswith(f" - {outlet}") else title
                medium = canonical(outlet)
            body = ""       # el resumen de Google News solo repite titular y medio
        items.append(Item(link, title, body, medium, source.name, published,
                          has_page=source.kind != "aggregator"))
    return items


def _api_items(articles: list, feed: str) -> List[Item]:
    items = []
    for art in articles or []:
        url, title = art.get("url") or "", (art.get("title") or "").strip()
        if not url or not title or title == "[Removed]":
            continue
        try:
            published = dateparser.parse(art.get("publishedAt", ""))
            if published.tzinfo is None:
                published = published.replace(tzinfo=timezone.utc)
        except (ValueError, OverflowError, TypeError):
            published = datetime.now(timezone.utc)
        if not _fresh(published):
            continue
        outlet = (art.get("source") or {}).get("name") or urlsplit(url).netloc
        body = _plain(" ".join(p for p in (art.get("description"), art.get("content")) if p))
        items.append(Item(url, title, body, canonical(outlet), feed, published))
    return items


def _since(hours=MAX_AGE_HOURS) -> str:
    return (datetime.now(timezone.utc) - timedelta(hours=hours)).strftime("%Y-%m-%dT%H:%M:%SZ")


def fetch_newsapi(session, key: str, query: str, lang: str) -> List[Item]:
    """NewsAPI.org. El plan gratuito retrasa los artículos 24 h y sus términos lo
    limitan a desarrollo: ver `data_sources.md`."""
    resp = session.get("https://newsapi.org/v2/everything", timeout=_TIMEOUT,
                       headers={"X-Api-Key": key},
                       params={"q": query, "language": lang, "from": _since()[:-1],
                               "sortBy": "publishedAt", "pageSize": 100})
    data = _json(resp)
    if data.get("status") != "ok":
        raise SourceError(str(data.get("message", "respuesta no válida")))
    return _api_items(data.get("articles"), "newsapi")


def fetch_gnews(session, key: str, query: str, lang: str) -> List[Item]:
    """GNews.io. El plan gratuito devuelve 10 artículos por petición."""
    # La clave va en cabecera y no en la URL para que no acabe en un log de errores.
    resp = session.get("https://gnews.io/api/v4/search", timeout=_TIMEOUT,
                       headers={"X-Api-Key": key},
                       params={"q": query, "lang": lang, "from": _since(), "max": 10,
                               "sortby": "publishedAt"})
    data = _json(resp)
    if "articles" not in data:
        raise SourceError(str(data.get("errors") or data.get("error") or "respuesta no válida"))
    return _api_items(data["articles"], "gnews")


def _json(resp) -> dict:
    if resp.status_code >= 400:
        # Sin raise_for_status(): su mensaje incluye la URL completa.
        raise SourceError(f"HTTP {resp.status_code}")
    return resp.json()
