"""framework.replay — Medir antes de cambiar: evaluación y simulación.

- `evaluate`: precisión y recall de la detección sobre artículos etiquetados.
- `simulate`: qué alertas habría mandado el modelo actual con noticias pasadas.
"""

import json
import math
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, List

from framework.detect import Detector
from framework.events import EventBook
from framework.models import AssetConfig
from framework.store import Store, parse

LABELS = {"a": "aprieta", "v": "alivia", "c": "contexto", "r": "ruido"}
_CORPUS = {"S": "aprieta", "E": "alivia", "C": "contexto", "N": "ruido"}


@dataclass
class Report:
    asset: str
    labelled: int = 0
    events: int = 0             # etiquetados como aprieta/alivia
    detected: int = 0
    wrong_direction: int = 0
    strong: int = 0             # señales con severidad de alerta
    strong_noise: int = 0       # …sobre artículos etiquetados como ruido
    watch: int = 0              # señales en observación o más
    watch_noise: int = 0
    failures: List[str] = field(default_factory=list)

    @property
    def recall(self):
        return self.detected / self.events if self.events else None

    def text(self) -> str:
        def rate(part, total):
            return f"{part}/{total}" + (f" ({100 * part / total:.0f}%)" if total else "")
        return (f"[{self.asset}] {self.labelled} artículos etiquetados\n"
                f"  Recall de eventos:          {rate(self.detected, self.events)}\n"
                f"  Dirección equivocada:       {rate(self.wrong_direction, self.detected)}\n"
                f"  Ruido entre señales ≥15:    {rate(self.watch_noise, self.watch)}\n"
                f"  Ruido entre señales ≥40:    {rate(self.strong_noise, self.strong)}")


def labelled_articles(store: Store, asset: str) -> list:
    rows = store.all("SELECT a.*, l.label FROM labels l JOIN articles a ON a.id=l.article_id"
                     " WHERE l.asset=?", asset)
    return [(r["title"], store.body(r), r["label"]) for r in rows]


def corpus_articles(path: Path, asset: str) -> list:
    """Corpus JSON local de titulares (`data/corpus/`, no versionado)."""
    rows = json.loads(Path(path).read_text(encoding="utf-8"))
    return [(r["title"], "", _CORPUS[r[asset]]) for r in rows if asset in r]


def evaluate(cfg: AssetConfig, articles: list) -> Report:
    detector, report = Detector(cfg), Report(cfg.name, labelled=len(articles))
    for title, body, label in articles:
        signal = detector.detect(title, body)
        severity = signal.severity if signal else 0
        report.watch += severity >= 15
        report.strong += severity >= cfg.alert_min
        report.watch_noise += severity >= 15 and label == "ruido"
        report.strong_noise += severity >= cfg.alert_min and label == "ruido"
        if label not in ("aprieta", "alivia"):
            continue
        report.events += 1
        if signal is None:
            report.failures.append(f"no detectado ({label}): {title}")
            continue
        report.detected += 1
        if (signal.direction > 0) != (label == "aprieta"):
            report.wrong_direction += 1
            report.failures.append(f"dirección ({label}): {title}")
    return report


def simulate(assets: Dict[str, AssetConfig], articles: list, step_hours: int = 8) -> list:
    """Repasa el pasado en pasos de 8 h, como el cron, sin mirar al futuro.

    `articles`: [(publicado, fuente, titular, cuerpo)]. Devuelve las alertas.
    """
    store = Store(":memory:")
    detectors = {n: Detector(c) for n, c in assets.items()}
    books = {n: EventBook(store, c) for n, c in assets.items()}
    pending = sorted(articles, key=lambda a: a[0])
    alerts, i = [], 0
    if not pending:
        return alerts
    clock = pending[0][0].replace(hour=0, minute=0, second=0, microsecond=0)
    while i < len(pending):
        # Sin noticias no puede haber alertas: se salta hasta el siguiente paso con algo.
        steps = max(1, math.ceil((pending[i][0] - clock) / timedelta(hours=step_hours)))
        clock += timedelta(hours=step_hours) * steps
        while i < len(pending) and pending[i][0] <= clock:
            published, source, title, body = pending[i]
            i += 1
            if store.knows(f"sim://{i}", source, title):
                continue
            article = store.add_article(url=f"sim://{i}", title=title, body=body, source=source,
                                        feed="sim", published=published, when=clock)
            for name, detector in detectors.items():
                signal = detector.detect(title, body)
                if signal:
                    event = books[name].attach(signal, published)
                    store.add_signal(article, name, signal, event, clock)
                    books[name].refresh(event)
        for name, book in books.items():
            book.close_stale(clock)
            for alert_id in book.decide(when=clock):
                alerts.append(dict(store.one(
                    "SELECT a.created, e.asset, a.level, a.score, a.reason, a.phase, e.category,"
                    " e.zone, e.title FROM alerts a JOIN events e ON e.id=a.event_id WHERE a.id=?",
                    alert_id)))
    return alerts


def stored_articles(store: Store) -> list:
    return [(parse(r["published"]), r["source"], r["title"], store.body(r))
            for r in store.all("SELECT * FROM articles")]


def corpus_dated(path: Path) -> list:
    from framework.sources import canonical
    rows = json.loads(Path(path).read_text(encoding="utf-8"))
    return [(datetime.fromisoformat(r["date"]).replace(hour=12, tzinfo=timezone.utc),
             canonical(r["source"]), r["title"], "") for r in rows]


def describe(alert: dict) -> str:
    way = "aprieta" if alert["phase"] > 0 else "alivia"
    return (f"{alert['created'][:16]} [{alert['asset']}] {alert['level']} {alert['score']:.0f} "
            f"{alert['reason']} · {alert['category']} {alert['zone']} ({way}) · {alert['title'][:90]}")
