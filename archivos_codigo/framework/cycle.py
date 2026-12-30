"""framework.cycle — Ciclo del cron: noticias → eventos → análisis → papel → correo.

Lo secundario nunca impide lo principal: si falla Yahoo o el analista, la alerta sale.
"""

import logging
from typing import Dict

from framework import analyst, paper, prices, sources
from framework.llm import Gemini, extractor
from framework.models import AssetConfig
from framework.notifier import deliver, weekly_digest
from framework.pipeline import run_cycle, workers
from framework.settings import Settings
from framework.store import Store

log = logging.getLogger("framework.cycle")


def full_cycle(store: Store, assets: Dict[str, AssetConfig], settings: Settings):
    llm = Gemini.create(store, settings)
    result = run_cycle(store, assets, settings, extractor(llm, assets))
    pending = [r["id"] for r in store.all(
        "SELECT id FROM alerts WHERE id NOT IN (SELECT alert_id FROM analyses)")]
    for name, step in (
            ("precios", lambda: prices.update(store, sources.make_session(), prices.tickers_of(assets),
                                              workers(settings))),
            ("analista", lambda: analyst.analyze(store, assets, pending, llm)),
            ("papel", lambda: (paper.open_trades(store, assets, pending), paper.settle(store)))):
        try:
            step()
        except Exception:
            store.db.rollback()
            log.exception("Fallo en '%s'; el ciclo continúa", name)
    deliver(store, assets, settings)
    weekly_digest(store, assets, settings)
    store.db.commit()
    return result
