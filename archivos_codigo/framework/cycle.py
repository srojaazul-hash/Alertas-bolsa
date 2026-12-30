"""framework.cycle — Ciclo del cron: noticias, precios, análisis, papel y correo.

Lo secundario nunca impide lo principal: si falla Yahoo o el analista, la alerta sale.
"""

import logging
from typing import Dict

from framework.models import AssetConfig
from framework.notifier import deliver, weekly_digest
from framework.pipeline import run_cycle
from framework.settings import Settings
from framework.store import Store

log = logging.getLogger("framework.cycle")


def full_cycle(store: Store, assets: Dict[str, AssetConfig], settings: Settings):
    result = run_cycle(store, assets, settings)
    deliver(store, assets, settings)
    weekly_digest(store, assets, settings)
    store.db.commit()
    return result
