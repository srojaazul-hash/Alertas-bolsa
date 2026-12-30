"""assets — Minerales vigilados. Añadir uno = escribir su `dictionary.py` y ponerlo aquí."""

from assets.cobalt.dictionary import COBALT_CONFIG
from assets.copper.dictionary import COPPER_CONFIG

ASSETS = {cfg.name: cfg for cfg in (COBALT_CONFIG, COPPER_CONFIG)}
