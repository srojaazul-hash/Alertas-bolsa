"""framework.events — Eventos persistentes y decisión de alertar.

Implementa `scoring_rules.md` §4 y §5. Un evento reúne lo que varias fuentes dicen
sobre lo mismo durante días. Los eventos nunca se suman entre sí.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import List, Optional

from framework.models import GLOBAL, MARKET, NATIONAL, AssetConfig, Signal
from framework.store import Store, iso, now, parse
from framework.text import similarity

CREDIBILITY_CAP = 0.85      # ninguna fuente sola da certeza
SYNDICATED = 0.6            # parecido entre titulares para considerarlos el mismo teletipo
CLOSE_BELOW = 5.0
QUIET_DAYS = 3              # un evento pequeño pero reciente sigue abierto para acumular fuentes
FLIP_RATIO = 0.9            # lo contrario debe pesar casi tanto como lo vigente para girar
PHASE_NAMES = {1: "aprieta la oferta", -1: "alivia la oferta"}


@dataclass(frozen=True)
class Evidence:
    source: str
    credibility: float
    title: str
    published: datetime
    direction: int
    severity: float


def zone_group(cfg: AssetConfig, family: str, zone: str) -> str:
    """Zonas que forman un mismo evento.

    Lo nacional afecta al país entero. Lo local separa el este de la RDC del cinturón
    minero, pero une "RDC" y "cinturón": muchos titulares solo dicen "Congo".
    """
    if family == MARKET:
        return GLOBAL
    info = cfg.zone(zone)
    if info is None or info.parent is None:
        return zone
    return zone if (family != NATIONAL and info.separate) else info.parent


def _independent(evidence: List[Evidence]) -> List[List[Evidence]]:
    """Agrupa evidencia que no es independiente: mismo medio o mismo teletipo."""
    groups: List[List[Evidence]] = []
    for e in sorted(evidence, key=lambda x: (-x.credibility, x.published)):
        home = next((g for g in groups if any(e.source == o.source for o in g)), None) \
            or next((g for g in groups if similarity(e.title, g[0].title) >= SYNDICATED), None)
        if home is None:
            groups.append([e])
        else:
            home.append(e)
    return groups


def _confidence(groups: List[List[Evidence]], minimum: float) -> float:
    doubt = 1.0
    for group in groups:
        best = max((e.credibility for e in group if e.severity >= minimum), default=0.0)
        doubt *= 1 - CREDIBILITY_CAP * best
    return 1 - doubt


def confidence(evidence: List[Evidence]) -> float:
    """1 − Π(1 − 0,85·cred) sobre fuentes independientes."""
    return _confidence(_independent(evidence), 0.0)


def event_score(evidence: List[Evidence]) -> float:
    """Mayor severidad que las fuentes sostienen: máx de s × confianza(severidad ≥ s)."""
    groups = _independent(evidence)
    return max((s * _confidence(groups, s) for s in {e.severity for e in evidence}), default=0.0)


def current_score(cfg: AssetConfig, event, when: datetime) -> float:
    """Score vigente: decae a la mitad cada `half_life_days` sin noticias."""
    days = max(0.0, (when - parse(event["last_evidence"])).total_seconds() / 86400)
    return event["score"] * 0.5 ** (days / cfg.categories[event["category"]].half_life_days)


class EventBook:
    """Eventos de un asset sobre el Store."""

    def __init__(self, store: Store, cfg: AssetConfig):
        self.store, self.cfg = store, cfg

    # -- Asignación --------------------------------------------------------

    def attach(self, signal: Signal, published: datetime) -> int:
        """Id del evento al que pertenece la señal; lo crea si hace falta."""
        category = self.cfg.categories[signal.category]
        group = zone_group(self.cfg, category.family, signal.zone)
        candidates = [
            e for e in self.store.all(
                "SELECT * FROM events WHERE asset=? AND grp=? AND closed IS NULL ORDER BY score DESC",
                self.cfg.name, category.group)
            if abs((published - parse(e["last_evidence"])).total_seconds())
            <= category.window_days * 86400]
        exact = [e for e in candidates if e["zone_grp"] == group]
        # "Cobalt jumps on export halt" no dice dónde: es el evento abierto si solo hay uno.
        vague = [e for e in candidates if group == GLOBAL or e["zone_grp"] == GLOBAL]
        if exact:
            return exact[0]["id"]
        if len(vague) == 1:
            if vague[0]["zone_grp"] == GLOBAL:
                self.store.update("events", vague[0]["id"], zone_grp=group, zone=signal.zone)
            return vague[0]["id"]
        stamp = iso(published)
        return self.store.insert(
            "events", asset=self.cfg.name, grp=category.group, zone_grp=group,
            category=signal.category, zone=signal.zone, phase=signal.direction, phase_start=stamp,
            opened=stamp, last_evidence=stamp)

    # -- Recalcular ----------------------------------------------------------

    def evidence(self, event_id: int) -> list:
        """[(Evidence, fila)] ordenadas por fecha."""
        rows = self.store.all(
            "SELECT s.*, a.title, a.source, a.published, a.link FROM signals s"
            " JOIN articles a ON a.id=s.article_id WHERE s.event_id=? ORDER BY a.published, s.id",
            event_id)
        return [(Evidence(r["source"],
                          self.cfg.credibility.get(r["source"], self.cfg.default_credibility),
                          r["title"], parse(r["published"]), r["direction"], r["severity"]), r)
                for r in rows]

    def refresh(self, event_id: int) -> None:
        """Recalcula fase, score y nivel a partir de toda la evidencia."""
        event = self.store.one("SELECT * FROM events WHERE id=?", event_id)
        items = self.evidence(event_id)
        phase, start = event["phase"], parse(event["phase_start"])
        contrary = [e for e, _ in items if e.direction != phase and e.published > start]
        if contrary:
            aligned = [e for e, _ in items if e.direction == phase and e.published >= start]
            latest = max(e.published for e in contrary)
            # Sin histéresis, "veto sustituido por cuotas" (sep 2025) giraba 6 veces en 15 días.
            needed = max(self.cfg.flip_min, FLIP_RATIO * current_score(self.cfg, event, latest))
            if (event_score(contrary) >= needed or not aligned) and \
                    latest >= max((e.published for e in aligned), default=start):
                phase = -phase
                start = min(e.published for e in contrary)
        current = [(e, r) for e, r in items if e.direction == phase and e.published >= start]
        if not current:
            return
        score = event_score([e for e, _ in current])
        top, row = max(current, key=lambda t: (t[0].severity * t[0].credibility, t[0].published))
        # Un eco menor no rejuvenece el evento.
        fresh = max(e.published for e, _ in current if e.severity >= top.severity * 0.5)
        self.store.update(
            "events", event_id, phase=phase, phase_start=iso(start), last_evidence=iso(fresh),
            score=round(score, 1), peak=round(max(score, event["peak"]), 1),
            level=self.cfg.level(score), category=row["category"], zone=row["zone"],
            title=top.title)

    # -- Alertas ---------------------------------------------------------------

    def close_stale(self, when: Optional[datetime] = None) -> None:
        when = when or now()
        for e in self.open_events():
            window = self.cfg.categories[e["category"]].window_days
            quiet = when - parse(e["last_evidence"])
            if (quiet > timedelta(days=QUIET_DAYS)
                    and current_score(self.cfg, e, when) < CLOSE_BELOW) \
                    or quiet > timedelta(days=2 * window):
                self.store.update("events", e["id"], closed=iso(when))

    def open_events(self) -> list:
        return self.store.all("SELECT * FROM events WHERE asset=? AND closed IS NULL"
                              " ORDER BY score DESC", self.cfg.name)

    def decide(self, mode: str = "email", when: Optional[datetime] = None) -> List[int]:
        """Crea las alertas que tocan (§5) y devuelve sus ids."""
        when = when or now()
        created = []
        for e in self.open_events():
            score = current_score(self.cfg, e, when)
            if score < self.cfg.alert_min:
                continue
            level = self.cfg.level(score)
            if e["alerted_level"] is None:
                reason = "nuevo"
            elif e["phase"] != e["alerted_phase"]:
                reason = "giro"
            elif self.cfg.level_rank(level) > self.cfg.level_rank(e["alerted_level"]):
                reason = "sube"
            else:
                continue
            first = self.store.one(
                "SELECT MIN(a.published) AS p FROM signals s JOIN articles a ON a.id=s.article_id"
                " WHERE s.event_id=? AND s.direction=? AND a.published>=?",
                e["id"], e["phase"], e["phase_start"])["p"]
            created.append(self.store.insert(
                "alerts", event_id=e["id"], reason=reason, level=level, score=round(score, 1),
                phase=e["phase"], created=iso(when), first_published=first, mode=mode))
            self.store.update("events", e["id"], alerted_level=level, alerted_phase=e["phase"])
        return created

    def horizon_index(self, when: Optional[datetime] = None) -> dict:
        """SSC y SMC informativos (§5.1): máximo, no suma, de lo que aprieta la oferta."""
        when = when or now()
        scores = [(current_score(self.cfg, e, when), self.cfg.categories[e["category"]])
                  for e in self.open_events() if e["phase"] > 0]
        return {"SSC": round(max((s * c.short for s, c in scores), default=0.0), 1),
                "SMC": round(max((s * c.macro for s, c in scores), default=0.0), 1)}
