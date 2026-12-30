"""framework.pipeline — Un ciclo completo: descargar, detectar, agrupar y alertar.

La ingesta es única para todos los assets: cada feed se descarga una vez y cada
artículo se evalúa contra todos los minerales.
"""

import logging
import subprocess
from dataclasses import dataclass, field
from typing import Dict, List
from urllib.parse import urlsplit

from framework import sources
from framework.detect import Detector
from framework.events import EventBook
from framework.models import AssetConfig
from framework.settings import REPO, Settings
from framework.store import Store, iso, now

log = logging.getLogger("framework.pipeline")

MAX_PAGES = 120             # páginas completas por run (memoria y cortesía)
_API_HOST = {"newsapi": "newsapi.org", "gnews": "gnews.io"}


@dataclass
class CycleResult:
    run_id: int
    new_articles: int = 0
    signals: int = 0
    alerts: List[int] = field(default_factory=list)


def workers(settings: Settings) -> int:
    return int(settings.get("ALERT_WORKERS", "1"))


def git_commit() -> str:
    """Commit con el que corre el código, para saber qué versión produjo cada run."""
    try:
        return subprocess.run(["git", "-C", str(REPO), "rev-parse", "--short", "HEAD"],
                              capture_output=True, text=True, timeout=10).stdout.strip()
    except Exception:
        return ""


def collect(store: Store, session, assets: Dict[str, AssetConfig], settings: Settings) -> list:
    """Descarga todas las fuentes. Un fallo en una nunca detiene las demás."""
    jobs, seen = [], set()
    for cfg in assets.values():
        for source in cfg.sources:
            if source.name not in seen:
                seen.add(source.name)
                jobs.append((source.name, urlsplit(source.url).netloc,
                             lambda s=source: sources.fetch_rss(session, s)))
    for name, fetch in (("newsapi", sources.fetch_newsapi), ("gnews", sources.fetch_gnews)):
        key = settings.get(f"{name.upper()}_KEY")
        if not key:
            continue
        for cfg in assets.values():
            for lang, queries in cfg.queries.items():
                for i, query in enumerate(queries, 1):
                    jobs.append((f"{name}_{cfg.name}_{lang}{i}", _API_HOST[name],
                                 lambda f=fetch, k=key, q=query, l=lang: f(session, k, q, l)))
    items = []
    jobs = [j for j in jobs if store.should_try(j[0])]
    results = sources.run_by_host([(host, job) for _, host, job in jobs], workers(settings))
    for (name, _, _), (found, error) in zip(jobs, results):
        if error is None:
            store.record_fetch(name, count=len(found))
            log.info("FUENTE OK    %-28s %3d recientes", name, len(found))
            items.extend(found)
        else:
            store.record_fetch(name, error=f"{type(error).__name__}: {error}")
            log.warning("FUENTE FALLO %-28s %s", name, type(error).__name__)
    store.db.commit()
    return items


def _full_texts(items, detectors, session, page_workers) -> dict:
    """{posición: texto} de las páginas que merece la pena descargar."""
    chosen = [i for i, item in enumerate(items) if item.has_page and any(
        d.is_interesting(item.title, item.body) for d in detectors.values())][-MAX_PAGES:]
    jobs = [(urlsplit(items[i].url).netloc, lambda u=items[i].url: sources.fetch_page(session, u))
            for i in chosen]
    return {i: text for i, (text, _) in zip(chosen, sources.run_by_host(jobs, page_workers))}


def ingest(store: Store, items: list, detectors: Dict[str, Detector], books: Dict[str, EventBook],
           run_id: int, session=None, extractor=None, page_workers: int = 1) -> CycleResult:
    """Guarda lo nuevo, detecta señales y actualiza eventos."""
    result = CycleResult(run_id)
    # Por antigüedad: el evento se construye en el orden en que ocurrió.
    items = [i for i in sorted(items, key=lambda i: i.published)
             if not store.knows(i.url, i.source, i.title)]
    bodies = _full_texts(items, detectors, session, page_workers) if session else {}
    for position, item in enumerate(items):
        if store.knows(item.url, item.source, item.title):
            continue        # el mismo artículo por dos vías en este run
        body = max(item.body, bodies.get(position) or "", key=len)
        article_id = store.add_article(url=item.url, title=item.title, body=body, source=item.source,
                                       feed=item.feed, published=item.published, run_id=run_id)
        result.new_articles += 1
        for name, detector in detectors.items():
            signal = detector.detect(item.title, body)
            if signal is None:
                continue
            if extractor is not None:
                signal = extractor(article_id, item, body, name, signal)
                if signal is None:
                    continue
            event_id = books[name].attach(signal, item.published)
            store.add_signal(article_id, name, signal, event_id)
            books[name].refresh(event_id)
            result.signals += 1
            log.info("SEÑAL [%s] %-16s %-13s dir=%+d sev=%5.1f evento=%d fuente=%s | %s | %s",
                     name, signal.category, signal.zone, signal.direction, signal.severity,
                     event_id, item.source, signal.matched, item.title[:90])
        store.db.commit()
    return result


def run_cycle(store: Store, assets: Dict[str, AssetConfig], settings: Settings,
              extractor=None) -> CycleResult:
    run_id = store.insert("runs", started=iso(now()), git_commit=git_commit())
    store.db.commit()
    log.info("=== Ciclo %d iniciando (%s) ===", run_id, ", ".join(assets))
    session = sources.make_session(settings.get("BOT_EMAIL"))
    detectors = {name: Detector(cfg) for name, cfg in assets.items()}
    books = {name: EventBook(store, cfg) for name, cfg in assets.items()}
    items = collect(store, session, assets, settings)
    result = ingest(store, items, detectors, books, run_id, session, extractor, workers(settings))
    # Un asset sin validar registra sus alertas pero no manda correo.
    emailing = settings.names("ALERT_ASSETS", "cobalt")
    for name, book in books.items():
        book.close_stale()
        result.alerts += book.decide("email" if name in emailing else "silencio")
        index = book.horizon_index()
        log.info("RESUMEN [%s] eventos abiertos=%d SSC=%.1f SMC=%.1f", name,
                 len(book.open_events()), index["SSC"], index["SMC"])
    store.purge()
    store.update("runs", run_id, finished=iso(now()), fetched=len(items), new=result.new_articles,
                 signals=result.signals)
    store.db.commit()
    log.info("Total articulos=%d nuevos=%d señales=%d alertas=%d", len(items), result.new_articles,
             result.signals, len(result.alerts))
    return result
