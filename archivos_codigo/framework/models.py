"""framework.models — Tipos que describen un asset y lo que se detecta en él.

El framework no conoce ningún mineral: todo lo específico llega en un
`AssetConfig`. Significado de cada factor en `scoring_rules.md` §3.
"""

from dataclasses import dataclass, field
from typing import Dict, Optional, Tuple

NATIONAL, SITE, TRANSIT, MARKET = "NACIONAL", "SITIO", "TRANSITO", "MERCADO"
GLOBAL = "GLOBAL"


@dataclass(frozen=True)
class Category:
    """Tipo de evento. `group` decide qué categorías forman un mismo evento."""
    code: str
    label: str
    impact: float               # 0–1, peor caso razonable
    family: str                 # NATIONAL | SITE | TRANSIT | MARKET
    group: str
    half_life_days: float       # decaimiento sin noticias nuevas
    window_days: float          # cuánto tiempo se le pueden unir artículos
    short: float = 1.0          # peso en SSC
    macro: float = 1.0          # peso en SMC


@dataclass(frozen=True)
class Rule:
    """Regla de detección: frases literales (`terms`) o "A cerca de B" (`near`)."""
    category: str
    strength: float
    terms: Tuple[str, ...] = ()
    near: Optional[Tuple[Tuple[str, ...], Tuple[str, ...], int]] = None
    direction: int = 1          # +1 aprieta la oferta, -1 la relaja
    needs_anchor: bool = False  # mineral o término del sector cerca, o zona crítica
    needs_strong: bool = False  # el mineral mismo cerca, sin excepción por zona
    not_followed_by: Tuple[str, ...] = ()
    not_containing: Tuple[str, ...] = ()    # palabras que, en medio de la frase, la anulan


@dataclass(frozen=True)
class Zone:
    code: str
    label: str
    terms: Tuple[str, ...]
    parent: Optional[str] = None
    separate: bool = False      # sus eventos locales no se unen a los del país


@dataclass(frozen=True)
class Instrument:
    """Valor cotizado que se sigue. `sign` = sentido esperado si la oferta se aprieta."""
    ticker: str
    name: str
    sign: int
    thesis: str
    fit: float = 0.5            # 0–1, cuánto depende del suministro de este mineral
    tradable: bool = True       # operable en el paper trading


@dataclass(frozen=True)
class Source:
    name: str
    url: str
    kind: str = "rss"           # rss | aggregator (feed de búsqueda con varios medios)
    lang: str = "en"


@dataclass
class AssetConfig:
    name: str
    display: str
    strong_anchors: Tuple[str, ...]
    weak_anchors: Tuple[str, ...]
    anchor_exclusions: Tuple[str, ...]
    zones: Tuple[Zone, ...]
    categories: Dict[str, Category]
    rules: Tuple[Rule, ...]
    exposure: Dict[str, Dict[str, float]]                 # familia → zona → 0–1
    relevance_floor: Dict[Tuple[str, str], float]         # (familia, zona) → mínimo
    credibility: Dict[str, float]
    instruments: Tuple[Instrument, ...]
    sources: Tuple[Source, ...] = ()
    queries: Dict[str, Tuple[str, ...]] = field(default_factory=dict)
    # Hechos pasados con fecha, para medir qué instrumentos reaccionan (`run estudio`).
    known_events: Tuple[Tuple[str, str], ...] = ()
    default_credibility: float = 0.55
    benchmark: str = "SPY"
    alert_min: float = 40.0
    flip_min: float = 55.0
    levels: Tuple[Tuple[float, str], ...] = (
        (15.0, "VERDE"), (40.0, "AMARILLO"), (65.0, "NARANJA"), (float("inf"), "ROJO"))

    def level(self, score: float) -> str:
        for limit, name in self.levels:
            if score < limit:
                return name
        return self.levels[-1][1]

    def level_rank(self, name: Optional[str]) -> int:
        names = [n for _, n in self.levels]
        return names.index(name) if name in names else -1

    def zone(self, code: str) -> Optional[Zone]:
        return next((z for z in self.zones if z.code == code), None)


@dataclass(frozen=True)
class Signal:
    """Lo que un artículo dice sobre un asset, con todos sus factores a la vista."""
    category: str
    zone: str
    direction: int
    severity: float
    matched: str
    impact: float
    strength: float
    exposure: float
    relevance: float
    prominence: float
    modality: float
    engine: str = "reglas"

    def explain(self) -> str:
        return (f"{self.severity:.0f} = 100 × impacto {self.impact:.2f} × fuerza {self.strength:.2f}"
                f" × exposición {self.exposure:.2f} × relevancia {self.relevance:.2f}"
                f" × prominencia {self.prominence:.2f} × modalidad {self.modality:.2f}")
