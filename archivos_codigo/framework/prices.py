"""framework.prices — Precios de cierre diarios (Yahoo Finance).

Es un endpoint público pero no oficial: puede cambiar sin aviso. Por eso los precios se
guardan y nada crítico depende de que responda.
"""

import logging
from datetime import datetime, timedelta, timezone
from typing import Dict, Iterable, List, Tuple

from framework.sources import run_by_host
from framework.store import Store, now

log = logging.getLogger("framework.prices")

_URL = "https://query1.finance.yahoo.com/v8/finance/chart/{}"


def fetch_daily(session, ticker: str, days: str = "1mo") -> List[Tuple[str, float]]:
    """[(fecha, cierre ajustado)] de sesiones terminadas."""
    resp = session.get(_URL.format(ticker), params={"range": days, "interval": "1d"}, timeout=20)
    if resp.status_code >= 400:
        raise ValueError(f"HTTP {resp.status_code}")
    result = resp.json()["chart"]["result"][0]
    quotes = result["indicators"]
    closes = (quotes.get("adjclose") or [{}])[0].get("adjclose") or quotes["quote"][0]["close"]
    rows = []
    for stamp, close in zip(result.get("timestamp") or [], closes):
        day = datetime.fromtimestamp(stamp, timezone.utc)
        # La vela del día en curso cambia hasta el cierre: usarla sería mirar al futuro.
        if close is not None and close_time(day.strftime("%Y-%m-%d"), ticker) <= now():
            rows.append((day.strftime("%Y-%m-%d"), round(float(close), 4)))
    return rows


# Cierre en UTC según la bolsa (sufijo del ticker). Shanghái cierra antes de que
# empiece el día en Europa: tratarla como Nueva York sería operar en el pasado.
_CLOSE = {"SS": (7, 15), "SZ": (7, 15), "AX": (6, 30), "L": (16, 45)}


def close_time(date: str, ticker: str = "") -> datetime:
    """Momento a partir del cual se conoce el cierre. Por defecto, Nueva York en invierno."""
    hour, minute = _CLOSE.get(ticker.rpartition(".")[2] if "." in ticker else "", (21, 15))
    return datetime.strptime(date, "%Y-%m-%d").replace(hour=hour, minute=minute, tzinfo=timezone.utc)


def update(store: Store, session, tickers: Iterable[str], workers: int = 1) -> int:
    """Completa los precios que faltan. La primera vez trae dos años."""
    jobs, names = [], []
    for ticker in sorted(set(tickers)):
        last = store.one("SELECT MAX(date) d FROM prices WHERE ticker=?", ticker)["d"]
        if last and close_time(last) + timedelta(days=1) > now():
            continue
        names.append(ticker)
        span = "1mo" if last and now() - close_time(last) < timedelta(days=25) else "2y"
        jobs.append((f"yahoo-{len(jobs) % max(1, workers)}",
                     lambda t=ticker, s=span: fetch_daily(session, t, s)))
    added = 0
    for ticker, (rows, error) in zip(names, run_by_host(jobs, workers)):
        if error is not None:
            log.warning("PRECIO FALLO %s: %s", ticker, type(error).__name__)
            continue
        # Reemplazar corrige ajustes por dividendos posteriores.
        store.db.executemany("INSERT OR REPLACE INTO prices VALUES(?,?,?)",
                             [(ticker, d, c) for d, c in rows])
        added += len(rows)
    store.db.commit()
    return added


def series(store: Store, ticker: str) -> Dict[str, float]:
    return {r["date"]: r["close"] for r in
            store.all("SELECT date, close FROM prices WHERE ticker=? ORDER BY date", ticker)}


def tickers_of(assets: dict) -> set:
    return {i.ticker for c in assets.values() for i in c.instruments} | {c.benchmark for c in assets.values()}
