"""framework.report — Panel HTML local con eventos, papel y métricas (Fase 5).

Un único archivo sin dependencias ni red: se abre con doble clic. También escribe el
estudio de eventos conocidos (`run estudio`).
"""

import json
from datetime import datetime, timezone
from html import escape
from math import sqrt
from pathlib import Path
from statistics import mean
from typing import Dict

from framework import paper
from framework.events import EventBook, current_score
from framework.models import AssetConfig
from framework.outcomes import HORIZONS, excess_return, typical_move
from framework.prices import series
from framework.store import Store, now, parse

_CSS = """
:root{--bg:#fff;--ink:#191919;--soft:#666;--line:#e4e4e4;--s1:#257de0}
@media(prefers-color-scheme:dark){:root{--bg:#191919;--ink:#efefef;--soft:#9c9c9c;--line:#383838;--s1:#338ced}}
body{background:var(--bg);color:var(--ink);font:14px/1.5 "Segoe UI",system-ui,sans-serif;max-width:1040px;
margin:32px auto;padding:0 20px}h1{font-size:22px;margin:0}h2{font-size:16px;margin:36px 0 8px}
p,small{color:var(--soft)}table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}
th{text-align:left;color:var(--soft);font-weight:500}td,th{padding:6px 10px 6px 0;border-bottom:1px solid var(--line);
vertical-align:top}.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:16px;margin:20px 0}
.tile b{display:block;font-size:24px;font-weight:600}.wrap{overflow-x:auto}svg{width:100%;height:auto;display:block}
svg text{fill:var(--soft);font-size:11px}#tip{height:20px;color:var(--soft)}
"""

_HOVER = """
const s=document.getElementById('eq');if(s){const d=JSON.parse(s.dataset.points),t=document.getElementById('tip'),
c=document.getElementById('cross');s.addEventListener('pointermove',e=>{const r=s.getBoundingClientRect(),
x=(e.clientX-r.left)/r.width*900,p=d.reduce((a,b)=>Math.abs(b[2]-x)<Math.abs(a[2]-x)?b:a);
c.setAttribute('x1',p[2]);c.setAttribute('x2',p[2]);c.style.opacity=1;t.textContent=p[0]+' · '+p[1];});
s.addEventListener('pointerleave',()=>{c.style.opacity=0;t.textContent='';});}
"""


def _table(headers, rows, empty: str) -> str:
    if not rows:
        return f"<p>{escape(empty)}</p>"
    head = "".join(f"<th>{escape(h)}</th>" for h in headers)
    body = "".join("<tr>" + "".join(f"<td>{escape(str(c))}</td>" for c in r) + "</tr>" for r in rows)
    return f'<div class="wrap"><table><tr>{head}</tr>{body}</table></div>'


def _money(value: float) -> str:
    return f"{value:,.0f}".replace(",", ".")


def _equity_chart(curve) -> str:
    if len(curve) < 2:
        return "<p>La curva aparece cuando haya al menos dos sesiones con posiciones.</p>"
    values = [v for _, v in curve] + [paper.CAPITAL]
    low, high = min(values), max(values)
    pad = (high - low) * 0.1 or 100
    low, high = low - pad, high + pad

    def y(v):
        return round(210 - (v - low) / (high - low) * 190, 1)
    points = [(d, _money(v), round(70 + i * 810 / (len(curve) - 1), 1), y(v))
              for i, (d, v) in enumerate(curve)]
    path = " ".join(f"{'L' if i else 'M'}{p[2]},{p[3]}" for i, p in enumerate(points))
    grid = "".join(f'<line x1="70" x2="880" y1="{y(v)}" y2="{y(v)}" stroke="var(--line)"/>'
                   f'<text x="62" y="{y(v) + 4}" text-anchor="end">{_money(v)}</text>'
                   for v in (low + pad, (low + high) / 2, high - pad))
    data = escape(json.dumps([p[:3] for p in points]), quote=True)
    return (f'<svg id="eq" viewBox="0 0 900 240" role="img" aria-label="Capital simulado" data-points="{data}">'
            f'{grid}<path d="{path}" fill="none" stroke="var(--s1)" stroke-width="2"/>'
            f'<line id="cross" y1="10" y2="215" stroke="var(--soft)" style="opacity:0"/>'
            f'<text x="70" y="234">{points[0][0]}</text>'
            f'<text x="880" y="234" text-anchor="end">{points[-1][0]}</text></svg><div id="tip"></div>')


def _outcome_rows(store: Store, assets: Dict[str, AssetConfig]) -> list:
    """Qué hizo cada instrumento después de cada alerta."""
    rows = []
    for a in store.all("SELECT a.*, e.asset, e.category, e.title FROM alerts a JOIN events e"
                       " ON e.id=a.event_id WHERE a.reason<>'sube' ORDER BY a.id DESC LIMIT 60"):
        cfg = assets.get(a["asset"])
        if cfg is None:
            continue
        bench = series(store, cfg.benchmark)
        for i in cfg.instruments:
            moves = [excess_return(series(store, i.ticker), bench, parse(a["created"]), h, ticker=i.ticker)
                     for h in HORIZONS]
            if any(m is not None for m in moves):
                rows.append([a["created"][:10], cfg.display, a["category"], i.ticker,
                             "sube" if i.sign * a["phase"] > 0 else "baja"]
                            + ["—" if m is None else f"{100 * m:+.1f}%" for m in moves])
    return rows


def write_report(store: Store, assets: Dict[str, AssetConfig], path: Path) -> Path:
    m, when = paper.metrics(store), now()

    def shown(value, form):
        return "—" if value is None else form.format(value)
    tiles = [("Operaciones cerradas", str(m["cerradas"])), ("Abiertas", str(m["abiertas"])),
             ("Aciertos", shown(m["aciertos"], "{:.0%}")), ("Resultado simulado", _money(m["resultado"])),
             ("Caída máxima", f"{m['drawdown']:.1%}"), ("Sharpe (desde 60 sesiones)", shown(m["sharpe"], "{:.2f}")),
             ("Noticia → alerta (mediana)", shown(m["horas_noticia_alerta"], "{:.1f} h"))]
    parts = ['<div class="tiles">' + "".join(
        f'<div class="tile"><small>{escape(k)}</small><b>{escape(v)}</b></div>' for k, v in tiles) + "</div>"]
    if m["cerradas"] < 30:
        parts.append(f"<p>Con {m['cerradas']} operaciones cerradas estas cifras aún no dicen nada: "
                     "hacen falta al menos 30.</p>")
    parts.append("<h2>Capital simulado</h2>" + _equity_chart(paper.equity_curve(store)))
    for cfg in assets.values():
        rows = [[f"{current_score(cfg, e, when):.0f}", cfg.level(current_score(cfg, e, when)),
                 "aprieta" if e["phase"] > 0 else "alivia", cfg.categories[e["category"]].label,
                 cfg.zone(e["zone"]).label if cfg.zone(e["zone"]) else "Global", e["title"] or "",
                 e["last_evidence"][:10]] for e in EventBook(store, cfg).open_events()[:15]]
        parts.append(f"<h2>Eventos abiertos · {escape(cfg.display.capitalize())}</h2>" + _table(
            ["Score", "Nivel", "Efecto", "Tipo", "Zona", "Titular principal", "Última noticia"], rows,
            "Ninguno."))
    parts.append("<h2>Operaciones simuladas</h2>" + _table(
        ["Alerta", "Valor", "Sentido", "Entrada", "Salida", "Motivo", "Resultado", "Razón"],
        [[t["created"][:16], t["ticker"], "largo" if t["side"] > 0 else "corto",
          f"{t['entry_date']} a {t['entry']:.2f}" if t["entry"] else "pendiente del cierre",
          f"{t['exit_date']} a {t['exit']:.2f}" if t["exit"] else "—", t["exit_reason"] or "abierta",
          f"{t['pnl']:+,.0f}" if t["pnl"] is not None else "—", t["reason"]]
         for t in store.all("SELECT * FROM trades ORDER BY id DESC LIMIT 60")], "Todavía ninguna."))
    parts.append("<h2>Qué hizo el mercado tras cada alerta</h2><p>Retorno en exceso sobre el índice desde "
                 "el primer cierre posterior.</p>" + _table(
                     ["Alerta", "Mineral", "Tipo", "Valor", "Esperado"] + [f"{h} ses." for h in HORIZONS],
                     _outcome_rows(store, assets), "Aún no hay sesiones suficientes."))
    parts.append("<h2>Fuentes</h2>" + _table(
        ["Fuente", "Fallos seguidos", "Último acierto", "Artículos", "Error"],
        [[h["source"], h["failures"], (h["last_ok"] or "nunca")[:16], h["last_count"], h["last_error"] or ""]
         for h in store.all("SELECT * FROM health ORDER BY failures DESC, source")], "Sin datos."))
    html = (f'<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" '
            f'content="width=device-width"><title>Vigilancia de suministro</title><style>{_CSS}</style>'
            f"<h1>Vigilancia de suministro</h1><p>Generado {when:%d/%m/%Y %H:%M} UTC. Dinero simulado; "
            f"no es asesoramiento financiero.</p>{''.join(parts)}<script>{_HOVER}</script></html>")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(html, encoding="utf-8")
    return path


def write_study(store: Store, assets: Dict[str, AssetConfig], path: Path) -> Path:
    """Reacción de cada instrumento a hechos pasados con fecha conocida."""
    out = ["# Estudio de eventos conocidos", "",
           "> Generado con `python -m run estudio`. Retornos en exceso sobre el índice de referencia.", "",
           "Pregunta: ¿se mueven estos valores cuando pasa algo de verdad? Se supone la noticia conocida a "
           "las 08:00 UTC de la fecha indicada.", "",
           "- **Salto**: del cierre anterior al primero posterior. No se puede capturar, pero dice si el "
           "valor reacciona.",
           "- **5 y 20 sesiones**: desde el primer cierre posterior, que es lo que podría operar el sistema.",
           "- Las medias ya descuentan la tendencia del propio valor en estos dos años.",
           "- **z**: media dividida entre su error típico (σ/√n). Por debajo de 2 no se distingue del azar.",
           ""]
    for cfg in assets.values():
        out += [f"## {cfg.display.capitalize()}", ""] + [f"- {d}: {t}" for d, t in cfg.known_events]
        out += ["", "| Valor | Salto | z | 5 ses. | z | 20 ses. | z | n |", "|---|---|---|---|---|---|---|---|"]
        bench = series(store, cfg.benchmark)
        for i in cfg.instruments:
            prices, cells, counts = series(store, i.ticker), [], []
            for h in HORIZONS:
                moves = [excess_return(prices, bench, datetime.fromisoformat(d).replace(
                    hour=8, tzinfo=timezone.utc), h, from_previous=h == 1, ticker=i.ticker)
                    for d, _ in cfg.known_events]
                moves = [m for m in moves if m is not None]
                usual = typical_move(prices, bench, h)
                counts.append(len(moves))
                if not moves or not usual:
                    cells += ["—", "—"]
                    continue
                abnormal = mean(moves) - usual[0]
                cells += [f"{100 * abnormal:+.1f}%", f"{abnormal / (usual[1] / sqrt(len(moves))):+.1f}"]
            out.append(f"| {i.ticker} | " + " | ".join(cells) + f" | {'/'.join(map(str, counts))} |")
        out.append("")
    out += ["## Cómo leerlo", "",
            "Son cuatro o cinco hechos por mineral, elegidos sabiendo que fueron importantes, y treinta "
            "casillas: por puro azar se espera alguna z cercana a 2. Los periodos de 20 sesiones además "
            "comparten la subida del sector de 2025. Sirve para descartar instrumentos, no para demostrar "
            "que alguno funcione. La prueba válida será la de las "
            "alertas que el sistema emita a partir de ahora (`python -m run informe`).", ""]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(out), encoding="utf-8", newline="\n")
    return path
