"""framework.outcomes — ¿Se mueve el mercado después de un evento?

Retorno de cada instrumento desde el primer cierre posterior a la noticia, menos lo que
hizo el índice de referencia, y comparado con lo que ese valor se mueve en un periodo
cualquiera. Sin esa comparación, un +5% de una acción que oscila un 7% parece un acierto.
"""

import statistics
from bisect import bisect_left
from datetime import datetime
from typing import Dict, List, Optional, Tuple

from framework.prices import close_time

HORIZONS = (1, 5, 20)       # sesiones


def entry_index(dates: List[str], known_at: datetime, ticker: str = "") -> Optional[int]:
    """Primera sesión cuyo cierre es posterior a conocer la noticia."""
    i = bisect_left(dates, known_at.strftime("%Y-%m-%d"))
    while i < len(dates) and close_time(dates[i], ticker) <= known_at:
        i += 1
    return i if i < len(dates) else None


def excess_return(prices: Dict[str, float], bench: Dict[str, float], known_at: datetime,
                  horizon: int, from_previous: bool = False, ticker: str = "") -> Optional[float]:
    """Retorno en exceso a `horizon` sesiones. `from_previous` incluye el salto inicial,
    que no se puede capturar operando pero sí mide si el valor reacciona."""
    dates = sorted(set(prices) & set(bench))
    start = entry_index(dates, known_at, ticker)
    if start is None:
        return None
    end = start + horizon
    start -= from_previous
    end -= from_previous
    if start < 0 or end >= len(dates):
        return None
    a, b = dates[start], dates[end]
    return (prices[b] / prices[a] - 1) - (bench[b] / bench[a] - 1)


def typical_move(prices: Dict[str, float], bench: Dict[str, float],
                 horizon: int) -> Optional[Tuple[float, float]]:
    """(media, desviación típica) del retorno en exceso en un periodo cualquiera."""
    dates = sorted(set(prices) & set(bench))
    moves = [(prices[b] / prices[a] - 1) - (bench[b] / bench[a] - 1)
             for a, b in zip(dates, dates[horizon:])]
    return (statistics.mean(moves), statistics.pstdev(moves)) if len(moves) > 30 else None
