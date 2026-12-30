"""assets.cobalt.dictionary — Lo que hace distinto al cobalto.

Tablas legibles de todos estos valores: `docs/generado/cobalt.md`.
"""

from assets.common import CATEGORIES, CREDIBILITY, RULES, ZONE_EXCLUSIONS, ZONES
from assets.feeds import FEEDS, search_feeds
from framework.models import (GLOBAL, MARKET, NATIONAL, SITE, TRANSIT, AssetConfig, Instrument, Rule)

# Cuánto importa cada zona según el tipo de evento. La RDC produce ~3/4 del cobalto
# mundial y casi todo sale del cinturón Katanga/Lualaba, no del este en conflicto.
EXPOSURE = {
    NATIONAL: {"RDC": 1.0, "RDC-CINTURON": 1.0, "RDC-ESTE": 0.6, "INDONESIA": 0.5, "CHINA": 0.5,
               "ZAMBIA": 0.35, "CUBA": 0.2, "FILIPINAS": 0.15, "AUSTRALIA": 0.15, "CANADA": 0.15,
               "EUROPA": 0.15, "TANZANIA": 0.25, "SUDAFRICA": 0.25, "ANGOLA": 0.25,
               "MOZAMBIQUE": 0.15, GLOBAL: 0.8, "*": 0.03},
    SITE: {"RDC-CINTURON": 1.0, "RDC": 0.5, "RDC-ESTE": 0.12, "INDONESIA": 0.45, "CHINA": 0.35,
           "ZAMBIA": 0.3, "CUBA": 0.2, "AUSTRALIA": 0.15, "FILIPINAS": 0.15, "CANADA": 0.15,
           "EUROPA": 0.2, GLOBAL: 0.4, "*": 0.03},
    TRANSIT: {"RDC-CINTURON": 0.9, "ZAMBIA": 0.8, "TANZANIA": 0.7, "SUDAFRICA": 0.7, "RDC": 0.6,
              "MOZAMBIQUE": 0.5, "ANGOLA": 0.5, "CHINA": 0.3, "INDONESIA": 0.3, "RDC-ESTE": 0.1,
              GLOBAL: 0.3, "*": 0.03},
    MARKET: {"*": 1.0},
}

# Zonas donde un evento importa aunque el texto no nombre el mineral.
RELEVANCE_FLOOR = {
    (SITE, "RDC-CINTURON"): 0.6, (TRANSIT, "RDC-CINTURON"): 0.6, (TRANSIT, "ZAMBIA"): 0.5,
    (TRANSIT, "SUDAFRICA"): 0.4, (TRANSIT, "TANZANIA"): 0.4,
    (NATIONAL, "RDC"): 0.6, (NATIONAL, "RDC-CINTURON"): 0.6,
}

_BAN_NOUNS = ("ban", "bans", "embargo", "veto", "freeze", "moratorium", "gel", "interdiction")
_UP = ("surg*", "soar*", "jump*", "spik*", "rall*", "rebound*", "skyrocket*", "record high",
       "bondi*", "hausse", "flamb*", "s'envol*", "dispar*", "leap*")
_DOWN = ("slump*", "plung*", "plummet*", "tumbl*", "crash*", "collaps*", "slid*", "sink*", "chute*",
         "effondr*", "desplom*", "halved")
_PRICE = ("price", "prices", "futures", "cours", "prix", "precio", "precios", "preco", "precos")

COBALT_RULES = (
    # "Congo's cobalt ban", "embargo sur le cobalt": no dicen "exportación".
    Rule("REG-EXPORT-BAN", 0.9, near=(_BAN_NOUNS, ("cobalt", "cobalto"), 3)),
    # "Congo's cobalt curbs", "quotas de cobalt".
    Rule("REG-EXPORT-LIMIT", 0.9, near=(
        ("curb", "curbs", "quota*", "restrictions", "controls", "cuota*", "restriccion*"),
        ("cobalt", "cobalto"), 3)),
    Rule("MKT-PRICE", 1.0, needs_strong=True, near=(_PRICE, _UP, 4)),
    Rule("MKT-PRICE", 1.0, needs_strong=True, near=(_PRICE, _DOWN, 4), direction=-1),
    Rule("DEM-SURGE", 1.0, terms=(
        "cobalt shortage", "cobalt supply deficit", "cobalt deficit", "cobalt stockpil*",
        "strategic reserve cobalt", "penurie de cobalt", "deficit de cobalto", "escassez de cobalto")),
    # Solo el verbo: "cobalt stockpiles" a secas suele ser género sin vender.
    Rule("DEM-SURGE", 1.0, near=(
        ("to stockpile", "stockpiling", "strategic reserve*", "strategic stockpile*", "squeeze",
         "shortage*"), ("cobalt", "cobalto"), 5)),
    Rule("DEM-SUBSTITUTE", 0.9, direction=-1, terms=(
        "cobalt-free batter*", "cobalt-free cathode*", "batterie sans cobalt", "bateria sin cobalto",
        "bateria sem cobalto")),
    Rule("DEM-SUBSTITUTE", 0.6, direction=-1, terms=(
        "lfp batter*", "lmfp batter*", "lithium iron phosphate", "sodium-ion batter*", "batterie lfp",
        "bateria lfp", "solid state batter*")),
)

# Ninguno cotiza el cobalto puro. `fit` es juicio, no estadística: con los cuatro vetos
# conocidos ninguno se separa claramente de su ruido (`docs/estudio_eventos.md`).
INSTRUMENTS = (
    Instrument("ELBM", "Electra Battery Materials", 1,
               "Refinería de cobalto en Canadá, fuera de la RDC", fit=0.6),
    Instrument("VALE", "Vale", 1, "Níquel y cobalto fuera de la RDC; exposición diluida", fit=0.3),
    Instrument("REMX", "VanEck Rare Earth & Strategic Metals", 1, "Cesta de metales críticos", fit=0.5),
    Instrument("LIT", "Global X Lithium & Battery Tech", 1, "Cadena de baterías; signo discutible", fit=0.2),
    Instrument("GLNCY", "Glencore (ADR)", 1, "Gran productor, pero con minas dentro de la RDC",
               fit=0.3, tradable=False),
    Instrument("603799.SS", "Zhejiang Huayou Cobalt (Shanghái)", 1,
               "Refinador chino; no se puede operar en Alpaca", fit=0.7, tradable=False),
)

KNOWN_EVENTS = (
    ("2025-02-24", "La RDC suspende la exportación cuatro meses"),
    ("2025-06-21", "Prorroga la suspensión tres meses"),
    ("2025-09-21", "Sustituye el veto por cuotas"),
    ("2026-11-23", "Anuncia una nueva suspensión desde el 30 de noviembre"),
)

QUERIES = {
    "en": (
        "cobalt AND (export OR ban OR quota OR suspension OR halt)",
        "cobalt AND (mine OR refinery) AND (strike OR shutdown OR attack OR flood OR \"force majeure\")",
        "(Kolwezi OR Lualaba OR Katanga OR Kasumbalesa OR \"Tenke Fungurume\")",
    ),
    "fr": ("cobalt AND (RDC OR Congo)",),
}

COBALT_CONFIG = AssetConfig(
    name="cobalt",
    display="COBALTO",
    strong_anchors=("cobalt", "cobalto", "cobalt's"),
    weak_anchors=("critical mineral*", "critical metal*", "battery metal*", "battery mineral*",
                  "minerais critiques", "minerales criticos", "minerais criticos", "copper", "nickel",
                  "cuivre", "cobre", "niquel", "mining compan*", "miners", "mining", "miniere*",
                  "cmoc", "glencore", "arecoms", "gecamines", "eurasian resources", "huayou", "ivanhoe"),
    # Usos de "cobalt" que no son el mineral.
    anchor_exclusions=("cobalt strike", "cobalt blue", "cobalt violet", "cobalt green", "chevy cobalt",
                       "chevrolet cobalt", "cobalt-60", "cobalt 60", "bleu cobalt",
                       "azul cobalto") + ZONE_EXCLUSIONS,
    zones=ZONES,
    categories=CATEGORIES,
    rules=RULES + COBALT_RULES,
    exposure=EXPOSURE,
    relevance_floor=RELEVANCE_FLOOR,
    credibility=CREDIBILITY,
    instruments=INSTRUMENTS,
    known_events=KNOWN_EVENTS,
    sources=FEEDS + search_feeds("cobalt", {
        "en": ("cobalt congo export", "cobalt mine OR refinery halt OR strike OR attack",
               "kolwezi OR lualaba OR kasumbalesa"),
        "fr": ("cobalt RDC", "Lualaba OR Katanga mine")}),
    queries=QUERIES,
)
