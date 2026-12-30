"""framework.paper — Paper trading simulado (Fase 4). No toca dinero ni ningún bróker.

Reglas fijas, escritas antes de operar; no se cambian a mitad:

- 5% del capital por operación, 25% como máximo a la vez, una posición por valor.
- Entrada en el primer cierre posterior a la alerta (nunca al precio de antes).
- Salida al cierre: −5%, +10%, 30 días, o si el evento cambia de fase.
- No se opera un valor cuyo vaivén diario normal supera el 3%: el stop de −5% saltaría
  por ruido. Tampoco con convicción menor de 0,35.
- Coste de 0,1% por lado.
"""

import json
import math
import statistics
from datetime import datetime, timedelta
from typing import Dict, List, Optional

from framework.models import AssetConfig
from framework.outcomes import entry_index
from framework.prices import close_time, series
from framework.store import Store, iso, now, parse

CAPITAL = 100_000.0
SIZE, MAX_EXPOSURE = 0.05, 0.25
STOP, TARGET, MAX_DAYS = -0.05, 0.10, 30
MIN_CONVICTION, MAX_DAILY_MOVE, COST = 0.35, 0.03, 0.001


def daily_move(prices: Dict[str, float], ticker: str, when: datetime) -> Optional[float]:
    """Vaivén diario típico, solo con cierres ya conocidos en `when`."""
    values = [v for d, v in prices.items() if close_time(d, ticker) <= when][-120:]
    if len(values) < 30:
        return None
    return statistics.pstdev(b / a - 1 for a, b in zip(values, values[1:]))


def equity(store: Store) -> float:
    return CAPITAL + (store.one("SELECT SUM(pnl) s FROM trades WHERE exit IS NOT NULL")["s"] or 0.0)


def open_trades(store: Store, assets: Dict[str, AssetConfig], alert_ids, when=None) -> List[int]:
    """Convierte el análisis de cada alerta en órdenes simuladas."""
    created, when = [], when or now()
    for alert_id in alert_ids:
        row = store.one("SELECT n.*, e.asset FROM analyses n JOIN alerts a ON a.id=n.alert_id"
                        " JOIN events e ON e.id=a.event_id WHERE n.alert_id=? ORDER BY n.id DESC", alert_id)
        if row is None:
            continue
        known = {i.ticker: i for i in assets[row["asset"]].instruments if i.tradable}
        for asset in json.loads(row["output"])["activos_afectados"]:
            ticker = asset["ticker"]
            if ticker not in known or asset["conviccion"] < MIN_CONVICTION:
                continue
            move = daily_move(series(store, ticker), ticker, when)
            if move is None or move > MAX_DAILY_MOVE:
                continue
            if store.one("SELECT 1 FROM trades WHERE ticker=? AND exit IS NULL", ticker):
                continue
            capital = equity(store)
            used = store.one("SELECT COALESCE(SUM(notional),0) s FROM trades WHERE exit IS NULL")["s"]
            if used + SIZE * capital > MAX_EXPOSURE * capital + 1:
                continue
            created.append(store.insert(
                "trades", analysis_id=row["id"], asset=row["asset"], ticker=ticker,
                side=1 if asset["direccion"] == "alcista" else -1, notional=round(SIZE * capital, 2),
                reason=f"convicción {asset['conviccion']:.2f}: {asset['razon']}", created=iso(when)))
    store.db.commit()
    return created


def _flip_after(store: Store, trade) -> Optional[datetime]:
    """Momento en que el evento que motivó la operación cambió de fase."""
    row = store.one("SELECT MIN(b.created) c FROM analyses n JOIN alerts a ON a.id=n.alert_id"
                    " JOIN alerts b ON b.event_id=a.event_id AND b.phase<>a.phase AND b.created>a.created"
                    " WHERE n.id=?", trade["analysis_id"])
    return parse(row["c"]) if row["c"] else None


def settle(store: Store) -> None:
    """Rellena entradas y salidas con los cierres disponibles."""
    for trade in store.all("SELECT * FROM trades WHERE exit IS NULL"):
        ticker, side = trade["ticker"], trade["side"]
        prices = series(store, ticker)
        dates = list(prices)
        start = entry_index(dates, parse(trade["created"]), ticker)
        if start is None:
            continue
        entry = trade["entry"] or prices[dates[start]] * (1 + COST * side)
        if trade["entry"] is None:
            store.update("trades", trade["id"], entry=round(entry, 4), entry_date=dates[start])
        opened, flip = close_time(dates[start], ticker), _flip_after(store, trade)
        for date in dates[start + 1:]:
            moment = close_time(date, ticker)
            change = side * (prices[date] / entry - 1)
            reason = ("stop" if change <= STOP else "objetivo" if change >= TARGET
                      else "giro del evento" if flip and moment > flip
                      else "tiempo" if moment - opened >= timedelta(days=MAX_DAYS) else None)
            if reason:
                exit_price = prices[date] * (1 - COST * side)
                store.update("trades", trade["id"], exit=round(exit_price, 4), exit_date=date,
                             exit_reason=reason,
                             pnl=round(trade["notional"] * side * (exit_price / entry - 1), 2))
                break
    store.db.commit()


def equity_curve(store: Store) -> List[tuple]:
    """[(fecha, capital)] valorando cada día las posiciones abiertas."""
    trades = store.all("SELECT * FROM trades WHERE entry IS NOT NULL")
    if not trades:
        return []
    prices = {t["ticker"]: series(store, t["ticker"]) for t in trades}
    first = min(t["entry_date"] for t in trades)
    curve = []
    for date in sorted({d for p in prices.values() for d in p if d >= first}):
        value = CAPITAL
        for t in trades:
            if t["entry_date"] > date:
                continue
            if t["exit_date"] and t["exit_date"] <= date:
                value += t["pnl"]
            else:
                last = max((d for d in prices[t["ticker"]] if d <= date), default=None)
                value += t["notional"] * t["side"] * (prices[t["ticker"]][last] / t["entry"] - 1)
        curve.append((date, round(value, 2)))
    return curve


def metrics(store: Store) -> dict:
    closed = store.all("SELECT * FROM trades WHERE exit IS NOT NULL")
    curve = [v for _, v in equity_curve(store)]
    returns = [b / a - 1 for a, b in zip(curve, curve[1:])]
    spread = statistics.pstdev(returns) if len(returns) > 1 else 0
    peak, drawdown = 0.0, 0.0
    for value in curve:
        peak = max(peak, value)
        drawdown = max(drawdown, 1 - value / peak)
    waits = [(parse(a["created"]) - parse(a["first_published"])).total_seconds() / 3600
             for a in store.all("SELECT created, first_published FROM alerts WHERE first_published IS NOT NULL")]
    return {
        "cerradas": len(closed),
        "abiertas": store.one("SELECT COUNT(*) n FROM trades WHERE exit IS NULL")["n"],
        "aciertos": sum(t["pnl"] > 0 for t in closed) / len(closed) if closed else None,
        "resultado": sum(t["pnl"] for t in closed),
        # Con pocas sesiones un Sharpe es un número al azar; mejor no darlo.
        "sharpe": statistics.mean(returns) / spread * math.sqrt(252) if spread and len(returns) >= 60 else None,
        "drawdown": drawdown,
        "horas_noticia_alerta": statistics.median(waits) if waits else None,
    }
