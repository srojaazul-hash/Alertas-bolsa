"""framework.detect — De un artículo a, como mucho, una señal por asset.

Implementa `scoring_rules.md` §3. Las reglas buscan recall; la precisión sale de
multiplicar factores independientes, no de una lista de excepciones.
"""

import re
from collections import Counter
from typing import List, Optional

from framework.models import GLOBAL, AssetConfig, Rule, Signal
from framework.text import GAP, Document, any_of, compile_near, compile_terms

ZONE_WINDOW = 40        # palabras alrededor de la frase donde se busca la zona
ANCHOR_WINDOW = 60      # idem para el mineral
FAR_ZONE_FACTOR = 0.6   # la zona sale del resto del artículo, no de cerca

REL_TITLE, REL_NEAR, REL_DOC = 1.0, 0.9, 0.6
REL_WEAK_NEAR, REL_WEAK_DOC, REL_NONE = 0.5, 0.4, 0.2

LEAD_WORDS = 60
PROM_TITLE, PROM_LEAD, PROM_BODY = 1.0, 0.85, 0.5
MOD_FACT, MOD_THREAT, MOD_REQUEST, MOD_NEGATED = 1.0, 0.6, 0.4, 0.2

# --- Pistas alrededor de la frase detectada -------------------------------
# Solo cuentan en la misma frase y a pocas palabras.
_RELIEF_BEFORE = (
    "lift", "lifts", "lifted", "lifting", "end", "ends", "ended", "ending", "ease", "eases",
    "eased", "easing", "scrap*", "revok*", "remov*", "relax*", "overturn*", "cancel*", "replac*",
    "averts", "averted", "avoid", "avoids", "avoided", "restor*", "call* off", "called off", "resolv*", "clears", "cleared",
    "leve", "lever", "levee", "leveront", "met fin", "mettre fin", "fin de", "fin du", "remplac*",
    "evita", "evitan", "evitar", "levanta", "levantan", "levantar", "pone fin", "poner fin", "fin del", "suspende el veto",
    "encerra", "termina", "loosen*", "assoupli*", "alleg*", "suaviza*", "flexibiliza*",
)
# "export freeze lifted cobalt 48%" NO es alivio: "lifted" detrás solo vale en pasiva.
_PASSIVE = r"(?:is|was|been|be|being|are|were|est|ete|sera|fue|ha sido|foi)"
_RELIEF_AFTER_PASSIVE = ("lifted", "ended", "eased", "cancelled", "canceled", "resolved", "levee",
                         "leve", "levantad*", "terminad*", "resuelt*", "over", "called off")
_RELIEF_AFTER = ("lifted by", "lifted in", "lifted on", "lifted from", "lifted after", "ends", "ended", "expires", "expired", "called off", "averted", "prend fin",
                 "termina", "terminee")
_THREAT_BEFORE = (
    "could", "may", "might", "would", "threat*", "warn*", "consider*", "mull*", "weigh*", "if",
    "risk of", "risks", "fear*", "propos*", "plans", "planning", "possible",
    "potential", "looms", "pourrait", "veut", "quiere", "menace*", "envisage", "podria", "amenaza*", "ameaca*",
)
_REQUEST_BEFORE = ("calls for", "calls on", "call on", "urges", "urged", "demands", "demanded",
                   "wants", "seek", "seeks", "seeking", "exige", "exigen", "pide", "piden", "demande", "appelle", "reclame*")
_THREAT_AFTER = ("threat*", "looms", "looming", "notice", "possible", "likely")
_NEGATION_BEFORE = ("no", "not", "never", "without", "deny", "denies", "denied", "rules out",
                    "ruled out", "prevent*", "don't", "won't", "isn't", "sans", "jamais",
                    "dement", "sin", "nunca", "niega", "nao", "sem", "nega")
_NEGATION_AFTER = r"(?:has|have|had|is|was|are|were|did|does|do|will)" + GAP + r"not"


# "Open-ended halt" y "by end of year" llevan "end" pero no anuncian ningún final.
_NOT_AN_END = re.compile(
    r"open-ended|year-end|(?<!\w)(?:by|until|till|before|at|since|from) (?:the )?end(?!\w)"
    r"|(?<!\w)end of (?:the |this |next )?(?:year|month|week|quarter|decade|\d{4}"
    r"|jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)")


def _before(terms, gap):
    return re.compile(any_of(terms) + r"(?:" + GAP + r"\w+){0," + str(gap) + r"}(?:" + GAP + r")?$")


def _after(core, gap):
    return re.compile(r"^(?:" + GAP + r"\w+){0," + str(gap) + r"}?" + GAP + core)


_RX_RELIEF_BEFORE = _before(_RELIEF_BEFORE, 4)
_RX_STRIKE_RELIEF = _before(("suspend*", "depone*"), 2)
_RX_RELIEF_AFTER = _after("(?:" + any_of(_RELIEF_AFTER) + r"|lifted(?=\s*(?:[.,;:]|$)))", 1)
_RX_RELIEF_AFTER_PASSIVE = _after(_PASSIVE + r"(?:" + GAP + r"\w+)?" + GAP
                                  + any_of(_RELIEF_AFTER_PASSIVE), 1)
_RX_THREAT_BEFORE = _before(_THREAT_BEFORE, 4)
_RX_REQUEST_BEFORE = _before(_REQUEST_BEFORE, 5)
_RX_THREAT_AFTER = _after(any_of(_THREAT_AFTER), 0)
_RX_NEGATION_BEFORE = _before(_NEGATION_BEFORE, 2)
_RX_NEGATION_AFTER = _after(_NEGATION_AFTER, 1)


class Detector:
    """Reglas de un asset ya compiladas. Se construye una vez por ejecución."""

    def __init__(self, cfg: AssetConfig):
        self.cfg = cfg
        self._exclusions = compile_terms(cfg.anchor_exclusions)
        self._strong = compile_terms(cfg.strong_anchors)
        self._weak = compile_terms(cfg.weak_anchors)
        self._zones = [(z, compile_terms(z.terms)) for z in cfg.zones]
        self._rules = []
        for rule in cfg.rules:
            if rule.category not in cfg.categories:
                raise ValueError(f"regla con categoría desconocida: {rule.category}")
            blocked = _after(any_of(rule.not_followed_by), 1) if rule.not_followed_by else None
            inside = compile_terms(rule.not_containing)
            if rule.terms:
                self._rules.append((rule, compile_terms(rule.terms), blocked, inside))
            if rule.near:
                self._rules.append((rule, compile_near(*rule.near), blocked, inside))

    # -- API ---------------------------------------------------------------

    def mentions_asset(self, title: str, body: str) -> bool:
        doc = Document(title, body, self._exclusions)
        return self._strong.search(doc.text) is not None

    def is_interesting(self, title: str, summary: str) -> bool:
        """¿Merece la pena descargar la página? Basta mineral, zona o término del sector."""
        text = Document(title, summary, self._exclusions).text
        return any(rx.search(text) for rx in
                   [self._strong, self._weak] + [rx for _, rx in self._zones] if rx)

    def detect(self, title: str, body: str) -> Optional[Signal]:
        """Señal más severa del artículo, o None. Una sola por artículo (§2)."""
        signals = self.detect_all(title, body)
        return signals[0] if signals else None

    def detect_all(self, title: str, body: str) -> List[Signal]:
        """Todas las señales, de más a menos severa (para diagnóstico)."""
        doc = Document(title, body, self._exclusions)
        strong, weak = doc.positions(self._strong), doc.positions(self._weak)
        zones = [(idx, in_title, zone.code) for zone, rx in self._zones
                 for idx, in_title in doc.positions(rx)]
        found = []
        for rule, pattern, blocked, inside in self._rules:
            for m in pattern.finditer(doc.text):
                if blocked is not None and blocked.search(doc.text[m.end():m.end() + 60]):
                    continue
                if inside is not None and inside.search(m.group()):
                    continue
                signal = self._evaluate(doc, rule, m, strong, weak, zones)
                if signal is not None:
                    found.append((-signal.severity, m.start(), signal))
        # El titular manda: si niega o suaviza algo, el cuerpo no lo contradice.
        in_headline = {self.cfg.categories[s.category].group for _, pos, s in found
                       if doc.in_title(pos)}
        found = [t for t in found if doc.in_title(t[1])
                 or self.cfg.categories[t[2].category].group not in in_headline]
        # A igual severidad gana lo que se dice antes en el texto.
        found.sort(key=lambda t: t[:2])
        return [s for _, _, s in found]

    # -- Factores ------------------------------------------------------------

    def _evaluate(self, doc, rule: Rule, m, strong, weak, zones) -> Optional[Signal]:
        category = self.cfg.categories[rule.category]
        word, in_title = doc.word_index(m.start()), doc.in_title(m.start())

        zone, exposure = self._locate(category.family, word, in_title, zones,
                                      bool(strong and any(t for _, t in strong)))
        if zone is None or exposure <= 0:
            return None

        relevance, anchored = self._relevance(word, in_title, strong, weak)
        if rule.needs_strong and relevance < REL_NEAR:
            return None
        floor = self.cfg.relevance_floor.get((category.family, zone), 0.0)
        if rule.needs_anchor and not anchored and floor < REL_WEAK_NEAR:
            return None
        relevance = max(relevance, floor)

        direction, modality = self._cues(doc, rule, m)
        if in_title:
            prominence = PROM_TITLE
        else:
            lead_end = doc.word_index(doc.title_end) + LEAD_WORDS
            prominence = PROM_LEAD if word <= lead_end else PROM_BODY
        severity = (100 * category.impact * rule.strength * exposure * relevance
                    * prominence * modality)
        if severity < 1:
            return None
        return Signal(category=rule.category, zone=zone, direction=direction,
                      severity=round(severity, 1), matched=m.group()[:80],
                      impact=category.impact, strength=rule.strength, exposure=round(exposure, 3),
                      relevance=relevance, prominence=prominence, modality=modality)

    def _locate(self, family, word, in_title, zones, anchor_in_title):
        """Zona del evento y su exposición. Ver §3.1."""
        matrix = self.cfg.exposure.get(family, {})
        near = {z for idx, zt, z in zones if zt} if in_title else set()
        if not near:
            near = {z for idx, zt, z in zones if zt or abs(idx - word) <= ZONE_WINDOW}
        factor = 1.0
        if not near:
            if zones:
                near = {Counter(z for _, _, z in zones).most_common(1)[0][0]}
                factor = FAR_ZONE_FACTOR
            elif anchor_in_title:
                near = {GLOBAL}
            else:
                return None, 0.0
        # Lo concreto gana al país: con "RDC" y "Kivu", el evento está en Kivu.
        parents = {self.cfg.zone(z).parent for z in near if self.cfg.zone(z)}
        near = {z for z in near if z not in parents} or near
        best = max(sorted(near), key=lambda z: matrix.get(z, matrix.get("*", 0.0)))
        return best, matrix.get(best, matrix.get("*", 0.0)) * factor

    @staticmethod
    def _relevance(word, in_title, strong, weak):
        """(relevancia, hay mención cercana). Ver §3.2."""
        def near(positions):
            return any(t and in_title or abs(i - word) <= ANCHOR_WINDOW for i, t in positions)
        if any(t for _, t in strong):
            return REL_TITLE, True
        if near(strong):
            return REL_NEAR, True
        if strong:
            return REL_DOC, False
        if near(weak) or any(t for _, t in weak):
            return REL_WEAK_NEAR, True
        if weak:
            return REL_WEAK_DOC, False
        return REL_NONE, False

    @staticmethod
    def _cues(doc, rule: Rule, m):
        """Dirección y modalidad a partir de las palabras vecinas. Ver §3.3 y §3.4."""
        start = max(0, m.start() - 80)
        before = doc.text[start:m.start()]
        if start and " " in before:
            before = before[before.index(" "):]   # no partir una palabra ("week|end")
        before = _NOT_AN_END.sub("", before)
        # También el interior de la frase salvo su última palabra: en "sindicato evita
        # huelga" o "union threatens strike" la pista está entre los dos términos.
        contexts = (before, before + m.group()[:m.group().rfind(" ") + 1])
        after = doc.text[m.end():m.end() + 80]

        def precedes(pattern):
            return any(pattern.search(c) for c in contexts)

        direction = rule.direction
        # "Removes striking workers" habla de personas: no acaba la huelga.
        if direction > 0 and "striking" not in m.group() and (precedes(_RX_RELIEF_BEFORE) or _RX_RELIEF_AFTER.search(after)
                              or _RX_RELIEF_AFTER_PASSIVE.search(after)):
            direction = -1
        if direction > 0 and rule.category.startswith("LAB-") and precedes(_RX_STRIKE_RELIEF):
            direction = -1
        if precedes(_RX_NEGATION_BEFORE) or _RX_NEGATION_AFTER.search(after):
            # "LFP no sustituye al cobalto" apoya la demanda: invierte el signo.
            return (1 if rule.direction < 0 else direction), MOD_NEGATED
        if precedes(_RX_REQUEST_BEFORE):
            return direction, MOD_REQUEST
        if precedes(_RX_THREAT_BEFORE) or _RX_THREAT_AFTER.search(after):
            return direction, MOD_THREAT
        return direction, MOD_FACT
