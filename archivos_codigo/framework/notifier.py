"""framework.notifier — Correos: alerta por evento y resumen semanal.

El correo dice qué ha pasado, quién lo cuenta y por qué puntúa así. No da consejos
de entrada ni plazos: el sistema no tiene evidencia para sostenerlos.
"""

import json
import logging
import smtplib
from datetime import timedelta
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from html import escape
from typing import Dict

from framework.events import PHASE_NAMES, EventBook, current_score
from framework.models import AssetConfig, Signal
from framework.settings import Settings
from framework.store import Store, iso, now, parse

log = logging.getLogger("framework.notifier")

MAX_ATTEMPTS = 9            # tres días de reintentos
_COLORS = {"ROJO": "#b3261e", "NARANJA": "#b85c00", "AMARILLO": "#8a6d00", "VERDE": "#2e6b34"}
_REASONS = {"nuevo": "Evento nuevo", "sube": "Sube de nivel", "giro": "Cambio de situación"}


def send(settings: Settings, subject: str, html: str) -> bool:
    user, password = settings.get("SMTP_USER"), settings.get("SMTP_PASS")
    if not user or not password:
        log.warning("Email sin configurar; no se envía: %s", subject)
        return False
    message = MIMEMultipart("alternative")
    message["Subject"], message["From"] = subject, user
    message["To"] = settings.get("ALERT_TO", user)
    message.attach(MIMEText(html, "html", "utf-8"))
    try:
        with smtplib.SMTP(settings.get("SMTP_HOST", "smtp.gmail.com"),
                          int(settings.get("SMTP_PORT", "587")), timeout=30) as server:
            server.starttls()
            server.login(user, password)
            server.send_message(message)
        log.info("Email enviado: %s", subject)
        return True
    except Exception as exc:
        log.error("Email no enviado (%s): %s", type(exc).__name__, subject)
        return False


def _page(title: str, color: str, inner: str) -> str:
    return (f'<div style="font-family:Segoe UI,Arial,sans-serif;max-width:680px;color:#222;'
            f'line-height:1.45"><div style="background:{color};color:#fff;padding:14px 18px">'
            f'<b style="font-size:17px">{escape(title)}</b></div>'
            f'<div style="padding:14px 18px;border:1px solid #ddd;border-top:0">{inner}</div></div>')


def signal_from_row(row) -> Signal:
    return Signal(category=row["category"], zone=row["zone"], direction=row["direction"],
                  severity=row["severity"], engine=row["engine"], **json.loads(row["detail"]))


def render_alert(store: Store, cfg: AssetConfig, alert) -> tuple:
    event = store.one("SELECT * FROM events WHERE id=?", alert["event_id"])
    book, category = EventBook(store, cfg), cfg.categories[event["category"]]
    zone = cfg.zone(event["zone"])
    place = zone.label if zone else "sin zona concreta"
    evidence = [(e, r) for e, r in book.evidence(event["id"])
                if e.direction == alert["phase"] and e.published >= parse(event["phase_start"])]
    evidence.sort(key=lambda t: -(t[0].severity * t[0].credibility))
    subject = f"[{alert['level']}] {cfg.display} — {category.label} · {place}"
    if alert["phase"] < 0:
        subject += " (alivio)"
    rows = "".join(
        f'<li style="margin-bottom:8px"><a href="{escape(r["link"], quote=True)}">'
        f'{escape(e.title)}</a><br><small>{escape(e.source)} · credibilidad {e.credibility:.2f} · '
        f'{e.published:%d %b %H:%M} UTC · severidad {e.severity:.0f}</small></li>'
        for e, r in evidence[:8])
    index = book.horizon_index(parse(alert["created"]))
    inner = (f'<p><b>{_REASONS[alert["reason"]]}</b> que {PHASE_NAMES[alert["phase"]]}. '
             f'Puntuación <b>{alert["score"]:.0f}/100</b> con {len({e.source for e, _ in evidence})} '
             f'fuente(s).</p><h4>Qué dicen las fuentes</h4><ul>{rows}</ul>')
    if evidence:
        inner += (f'<h4>Por qué puntúa así</h4><p>Artículo principal: '
                  f'{escape(signal_from_row(evidence[0][1]).explain())}<br>'
                  f'<small>Frase detectada: “{escape(signal_from_row(evidence[0][1]).matched)}”</small></p>')
    inner += _render_analysis(store, alert["id"])
    inner += (f'<p><small>Índices: SSC {index["SSC"]:.0f} · SMC {index["SMC"]:.0f}. '
              f'Evento {event["id"]}, alerta {alert["id"]}. Señal automática para paper trading; '
              f'no es asesoramiento financiero.</small></p>')
    return subject, _page(subject, _COLORS[alert["level"]], inner)


def _render_analysis(store: Store, alert_id: int) -> str:
    row = store.one("SELECT * FROM analyses WHERE alert_id=? ORDER BY id DESC", alert_id)
    if row is None:
        return ""
    data = json.loads(row["output"])
    assets = "".join(f"<li><b>{escape(a['ticker'])}</b> {escape(a['direccion'])} "
                     f"(convicción {a['conviccion']:.2f}) — {escape(a['razon'])}</li>"
                     for a in data["activos_afectados"])
    risks = "".join(f"<li>{escape(r)}</li>" for r in data["riesgos_clave"])
    return (f'<h4>Lectura del analista ({escape(row["engine"])})</h4>'
            f'<ul>{assets or "<li>Sin activos con tesis clara</li>"}</ul>'
            f'<p><b>Riesgos</b></p><ul>{risks}</ul>'
            f'<p><b>Qué la invalidaría:</b> {escape(data["que_invalidaria_esta_lectura"])}</p>')


def deliver(store: Store, assets: Dict[str, AssetConfig], settings: Settings) -> int:
    """Envía lo pendiente. Lo que falle se queda para el siguiente run."""
    sent = 0
    for alert in store.all("SELECT a.*, e.asset FROM alerts a JOIN events e ON e.id=a.event_id"
                           " WHERE a.sent IS NULL AND a.mode='email' AND a.attempts<?"
                           " ORDER BY a.id", MAX_ATTEMPTS):
        if alert["asset"] not in assets:
            continue
        subject, html = render_alert(store, assets[alert["asset"]], alert)
        ok = send(settings, subject, html)
        store.update("alerts", alert["id"], attempts=alert["attempts"] + 1,
                     sent=iso(now()) if ok else None)
        store.db.commit()
        sent += ok
    return sent


def weekly_digest(store: Store, assets: Dict[str, AssetConfig], settings: Settings,
                  extra: str = "") -> bool:
    """Resumen de los lunes: lo que está en observación y la salud del sistema.

    Sin él, "no hay correos" podía significar "todo tranquilo" o "la VM lleva un mes
    caída", y no había forma de distinguirlo.
    """
    when = now()
    week = f"{when.isocalendar()[0]}-{when.isocalendar()[1]:02d}"
    if when.weekday() != 0 or store.get_meta("digest") == week:
        return False
    blocks = []
    for name, cfg in assets.items():
        rows = "".join(
            f"<tr><td>{current_score(cfg, e, when):.0f}</td><td>{escape(cfg.categories[e['category']].label)}"
            f"</td><td>{escape(cfg.zone(e['zone']).label if cfg.zone(e['zone']) else '—')}</td>"
            f"<td>{escape((e['title'] or '')[:110])}</td></tr>"
            for e in EventBook(store, cfg).open_events()[:12] if current_score(cfg, e, when) >= 10)
        blocks.append(f"<h4>{cfg.display}</h4>" + (
            f'<table cellpadding="5" style="font-size:13px">{rows}</table>' if rows
            else "<p>Nada en observación.</p>"))
    since = iso(when - timedelta(days=7))
    runs = store.one("SELECT COUNT(*) n, COALESCE(SUM(new),0) a, COALESCE(SUM(signals),0) s FROM runs"
                     " WHERE started>=? AND finished IS NOT NULL", since)
    broken = store.all("SELECT source, failures FROM health WHERE failures>=5 ORDER BY failures DESC")
    pending = store.one("SELECT COUNT(DISTINCT article_id) n FROM signals WHERE article_id NOT IN"
                        " (SELECT article_id FROM labels)")["n"]
    blocks.append(f"<h4>Sistema</h4><p>{runs['n']} ejecuciones de 21 · {runs['a']} artículos nuevos · "
                  f"{runs['s']} señales · {pending} artículos por etiquetar.</p>")
    if broken:
        blocks.append("<p>Fuentes caídas: " + ", ".join(
            f"{escape(b['source'])} ({b['failures']})" for b in broken) + "</p>")
    ok = send(settings, f"Resumen semanal {week} — vigilancia de suministro",
              _page(f"Resumen semanal {week}", "#37474f", "".join(blocks) + extra))
    if ok:
        store.set_meta("digest", week)
        store.db.commit()
    return ok
