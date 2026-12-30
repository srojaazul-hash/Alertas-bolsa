"""assets.copper.dictionary — Lo que hace distinto al cobre.

Diferencia clave con el cobalto: la oferta está repartida. Ninguna mina pesa más
del ~5% mundial, así que las exposiciones por zona son menores y un solo evento
casi nunca llega a ROJO. A cambio, sí hay instrumentos líquidos que lo siguen.

Tablas legibles: `docs/generado/copper.md`.
"""

from assets.common import CATEGORIES, CREDIBILITY, RULES, ZONE_EXCLUSIONS, ZONES
from assets.feeds import FEEDS, search_feeds
from framework.models import (GLOBAL, MARKET, NATIONAL, SITE, TRANSIT, AssetConfig, Instrument, Rule)

EXPOSURE = {
    NATIONAL: {"CHILE": 1.0, "PERU": 0.75, "RDC": 0.8, "RDC-CINTURON": 0.8, "RDC-ESTE": 0.3,
               "CHINA": 0.6, "INDONESIA": 0.5, "EEUU": 0.4, "ZAMBIA": 0.5, "PANAMA": 0.35,
               "MEXICO": 0.3, "AUSTRALIA": 0.3, "MONGOLIA": 0.25, "ASIA-CENTRAL": 0.25,
               "CANADA": 0.2, "BRASIL": 0.15, "EUROPA": 0.15, GLOBAL: 0.6, "*": 0.03},
    SITE: {"CHILE": 0.75, "PERU": 0.65, "RDC-CINTURON": 0.75, "RDC": 0.4, "RDC-ESTE": 0.05,
           # Grasberg y Cobre Panamá son, cada una, "la mina" de su país.
           "INDONESIA": 0.7, "ZAMBIA": 0.45, "PANAMA": 0.6, "CHINA": 0.4, "EEUU": 0.35,
           "MEXICO": 0.3, "AUSTRALIA": 0.3, "MONGOLIA": 0.35, "CANADA": 0.25, "ASIA-CENTRAL": 0.2,
           "BRASIL": 0.15, "EUROPA": 0.15, GLOBAL: 0.4, "*": 0.03},
    TRANSIT: {"RDC-CINTURON": 0.6, "ZAMBIA": 0.5, "RDC": 0.4, "SUDAFRICA": 0.4, "TANZANIA": 0.4,
              "MOZAMBIQUE": 0.3, "ANGOLA": 0.3, "CHILE": 0.7, "PERU": 0.6, "PANAMA": 0.3,
              "CHINA": 0.3, GLOBAL: 0.2, "*": 0.03},
    MARKET: {"*": 1.0},
}

RELEVANCE_FLOOR = {
    (SITE, "RDC-CINTURON"): 0.6, (TRANSIT, "RDC-CINTURON"): 0.6, (TRANSIT, "ZAMBIA"): 0.5,
    (NATIONAL, "CHILE"): 0.4, (NATIONAL, "PERU"): 0.4,
}

_UP = ("surg*", "soar*", "jump*", "spik*", "rall*", "record high", "all-time high", "hits record",
       "dispar*", "sube", "maximos")
_DOWN = ("slump*", "plung*", "plummet*", "tumbl*", "crash*", "collaps*", "sink*", "desplom*")
_PRICE = ("copper price*", "copper futures", "price of copper", "precio del cobre",
          "cobre")


def _copper(verbs):
    """"copper surges": verbo pegado al metal. Con más distancia, "bridge collapse
    disrupts copper route" parecería una caída del precio."""
    return tuple(f"copper {v}" for v in verbs)


COPPER_RULES = (
    Rule("MKT-PRICE", 1.0, terms=_copper(_UP), near=(_PRICE, _UP, 3)),
    Rule("MKT-PRICE", 1.0, terms=_copper(_DOWN), near=(_PRICE, _DOWN, 3), direction=-1),
    Rule("DEM-SURGE", 1.0, terms=("copper shortage", "copper deficit", "copper supply deficit",
                                  "copper concentrate shortage", "deficit de cobre",
                                  "copper inventories fall", "copper stocks fall")),
    Rule("DEM-SUBSTITUTE", 0.6, direction=-1, terms=("copper surplus", "copper glut",
                                                     "aluminium replaces copper",
                                                     "aluminum replaces copper")),
    # Resultados de exploración: "strike" y "hits" no son huelgas.
)

INSTRUMENTS = (
    Instrument("CPER", "United States Copper Index Fund", 1, "Sigue futuros de cobre: exposición directa", fit=0.9),
    Instrument("COPX", "Global X Copper Miners", 1, "Mineras de cobre; apalancadas al precio", fit=0.8),
    Instrument("FCX", "Freeport-McMoRan", 1, "Gran productor; pierde si la mina parada es suya",
               fit=0.4),
    Instrument("SCCO", "Southern Copper", 1, "Productor en Perú y México", fit=0.5),
)

KNOWN_EVENTS = (
    ("2025-08-01", "Accidente mortal en El Teniente (Codelco)"),
    ("2025-09-24", "Freeport declara fuerza mayor en Grasberg"),
    ("2026-08-06", "La RDC prohíbe exportar concentrados"),
    ("2026-09-24", "BHP para Escondida tras un accidente mortal"),
    ("2026-12-19", "Chile suspende Los Bronces"),
)

QUERIES = {
    "en": (
        "copper AND (mine OR smelter) AND (strike OR halt OR suspends OR \"force majeure\")",
        "copper AND (export OR ban OR quota OR nationalization OR royalty)",
    ),
    "es": ("cobre AND (huelga OR paralización OR suspensión OR mina)",),
}

COPPER_CONFIG = AssetConfig(
    name="copper",
    display="COBRE",
    # Minas cuyo nombre basta para saber que se habla de cobre.
    strong_anchors=("copper", "cobre", "cuivre", "copper's", "escondida", "collahuasi", "los bronces",
                    "el teniente", "chuquicamata", "los pelambres", "las bambas", "cerro verde",
                    "antamina", "quellaveco", "grasberg", "cobre panama", "kamoa", "kakula", "oyu tolgoi",
                    "highland valley", "reko diq"),
    weak_anchors=("critical mineral*", "critical metal*", "base metal*", "mining compan*", "miners",
                  "mining", "minera", "mineria", "codelco", "freeport", "glencore", "antofagasta",
                  "bhp", "rio tinto", "anglo american", "ivanhoe", "first quantum", "southern copper"),
    anchor_exclusions=("copper strike", "strikes copper", "copper mountain college", "copper tone",
                       "coppertone", "copper wire theft", "cable theft") + ZONE_EXCLUSIONS,
    zones=ZONES,
    categories=CATEGORIES,
    rules=RULES + COPPER_RULES,
    exposure=EXPOSURE,
    relevance_floor=RELEVANCE_FLOOR,
    credibility=CREDIBILITY,
    instruments=INSTRUMENTS,
    known_events=KNOWN_EVENTS,
    sources=FEEDS + search_feeds("copper", {
        "en": ("copper mine strike OR halt OR suspends", "copper export ban OR quota OR force majeure",
               "copper smelter shutdown OR cuts"),
        "es": ("mina cobre huelga OR paralización", "Codelco OR Escondida huelga OR accidente")}),
    queries=QUERIES,
)
