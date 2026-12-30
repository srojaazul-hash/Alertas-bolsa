#!/usr/bin/env python3
"""Punto de entrada único. Ejecutar desde `archivos_codigo/`: `python -m run <orden>`.

  ciclo            descarga, detecta y alerta (lo que ejecuta el cron)
  estado           eventos abiertos, últimas ejecuciones y fuentes caídas
  etiquetar [N]    marcar N artículos a mano (señales y no-señales mezcladas)
  evaluar [json]   precisión y recall sobre lo etiquetado
  simular [json]   qué alertas habría dado el modelo actual con las noticias guardadas
  informe          panel HTML con eventos, operaciones y métricas
  estudio          reacción del mercado a hechos conocidos (docs/estudio_eventos.md)
  docs             regenera docs/generado/*.md desde el código
  correo-prueba    envía un correo de prueba
"""

import logging
import sys
from contextlib import closing
from logging.handlers import TimedRotatingFileHandler

from assets import ASSETS
from framework import prices, replay
from framework.docs import write_docs
from framework.events import EventBook, current_score
from framework.settings import REPO, Settings
from framework.store import Store, iso, now

log = logging.getLogger("run")


def setup_logging(settings: Settings) -> None:
    settings.log_path.parent.mkdir(parents=True, exist_ok=True)
    formatter = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    for handler in (TimedRotatingFileHandler(settings.log_path, when="midnight", backupCount=14,
                                             encoding="utf-8"), logging.StreamHandler()):
        handler.setFormatter(formatter)
        root.addHandler(handler)
    logging.getLogger("urllib3").setLevel(logging.WARNING)


def active_assets(settings: Settings) -> dict:
    return {n: ASSETS[n] for n in settings.names("ASSETS", ",".join(ASSETS)) if n in ASSETS}


def cmd_ciclo(settings, args):
    from framework.cycle import full_cycle
    setup_logging(settings)
    store = Store(settings.db_path)
    previous = store.one("SELECT COALESCE(MAX(id), 0) id FROM runs")["id"]
    try:
        full_cycle(store, active_assets(settings), settings)
        return 0
    except Exception as exc:
        log.exception("El ciclo ha fallado")
        store.db.rollback()
        # Si falló antes de apuntarse, se apunta aquí: un fallo sin rastro parece "todo bien",
        # y marcar la última fila ensuciaría la ejecución anterior.
        run_id = store.one("SELECT MAX(id) id FROM runs WHERE id>?", previous)["id"] \
            or store.insert("runs", started=iso(now()))
        store.update("runs", run_id, error=f"{type(exc).__name__}: {exc}"[:300])
        store.db.commit()
        return 1
    finally:
        store.close()


def cmd_estado(settings, args):
    with closing(Store(settings.db_path)) as store:
        return print_status(store, settings)


def print_status(store, settings) -> int:
    if store.one("SELECT 1 FROM runs") is None:
        print(f"Ningún ciclo ejecutado todavía en {settings.db_path}\n"
              "Lánzalo con `python -m run ciclo` y espera a que termine (varios minutos).")
        return 0
    for name, cfg in active_assets(settings).items():
        book = EventBook(store, cfg)
        index = book.horizon_index()
        print(f"\n{cfg.display}  SSC {index['SSC']:.0f} · SMC {index['SMC']:.0f}")
        for e in book.open_events()[:15]:
            way = "+" if e["phase"] > 0 else "-"
            print(f"  {current_score(cfg, e, now()):5.1f} {way} {e['category']:<17} {e['zone']:<13} "
                  f"{(e['title'] or '')[:90]}")
    print("\nÚltimas ejecuciones")
    for r in store.all("SELECT * FROM runs ORDER BY id DESC LIMIT 6"):
        print(f"  {r['started']}  nuevos={r['new']} señales={r['signals']} commit={r['git_commit']} "
              f"{r['error'] or ('ok' if r['finished'] else 'SIN TERMINAR')}")
    health = store.all("SELECT * FROM health ORDER BY failures DESC, source")
    broken = [h for h in health if h["failures"]]
    print(f"\nFuentes que respondieron en su último intento: {len(health) - len(broken)} de {len(health)}")
    for h in broken:
        print(f"  {h['source']:<24} {h['failures']} seguidos · {(h['last_error'] or '').split(' for url')[0][:70]}")
    wanted = prices.tickers_of(active_assets(settings))
    latest = {r["ticker"]: r["d"] for r in store.all("SELECT ticker, MAX(date) d FROM prices GROUP BY ticker")}
    print(f"Precios: {len(wanted & set(latest))} de {len(wanted)} valores · "
          f"último cierre {max(latest.values(), default='ninguno')}")
    return 0


def cmd_etiquetar(settings, args):
    """Mezcla señales con artículos sin señal: solo con señales no se puede medir recall."""
    store = Store(settings.db_path)
    limit = int(args[0]) if args else 30
    rows = store.all(
        "SELECT * FROM (SELECT a.id, a.title, a.source, s.asset FROM signals s JOIN articles a"
        " ON a.id=s.article_id WHERE NOT EXISTS (SELECT 1 FROM labels l WHERE l.article_id=a.id"
        " AND l.asset=s.asset) ORDER BY s.severity DESC LIMIT ?)"
        " UNION ALL SELECT * FROM (SELECT a.id, a.title, a.source, ? AS asset FROM articles a"
        " WHERE a.id NOT IN (SELECT article_id FROM signals) AND a.id NOT IN"
        " (SELECT article_id FROM labels) AND a.feed LIKE 'busqueda%' ORDER BY RANDOM() LIMIT ?)",
        limit * 2 // 3, next(iter(active_assets(settings))), limit - limit * 2 // 3)
    print("a = aprieta la oferta · v = alivia · c = contexto (habla de un evento real, sin novedad)"
          "\nr = ruido · intro = saltar · q = salir\n")
    for r in rows:
        answer = input(f"[{r['asset']}] {r['source']}: {r['title']}\n  > ").strip().lower()
        if answer == "q":
            break
        if answer in replay.LABELS:
            store.db.execute("INSERT OR REPLACE INTO labels VALUES(?,?,?,?)",
                             (r["id"], r["asset"], replay.LABELS[answer], iso(now())))
            store.db.commit()
    return 0


def cmd_evaluar(settings, args):
    store = None if args else Store(settings.db_path)
    for name, cfg in active_assets(settings).items():
        articles = (replay.corpus_articles(args[0], name) if args
                    else replay.labelled_articles(store, name))
        if not articles:
            print(f"[{name}] sin artículos etiquetados: usa `python -m run etiquetar`")
            continue
        report = replay.evaluate(cfg, articles)
        print(report.text())
        for failure in report.failures[:25]:
            print("   ·", failure[:150])
    return 0


def cmd_simular(settings, args):
    articles = (replay.corpus_dated(args[0]) if args
                else replay.stored_articles(Store(settings.db_path)))
    alerts = replay.simulate(active_assets(settings), articles)
    print(f"{len(articles)} artículos · {len(alerts)} alertas")
    for alert in alerts:
        print(" ", replay.describe(alert))
    return 0


def cmd_informe(settings, args):
    from framework.report import write_report
    path = write_report(Store(settings.db_path), active_assets(settings),
                        settings.home / "data" / "informe.html")
    print(f"Informe en {path}")
    return 0


def cmd_estudio(settings, args):
    from framework.pipeline import workers
    from framework.report import write_study
    from framework.sources import make_session
    store = Store(settings.db_path)
    prices.update(store, make_session(), prices.tickers_of(ASSETS), workers(settings))
    print(f"Escrito {write_study(store, ASSETS, REPO / 'docs' / 'estudio_eventos.md')}")
    return 0


def cmd_docs(settings, args):
    for path in write_docs(ASSETS, REPO / "docs" / "generado"):
        print(f"Escrito {path}")
    return 0


def cmd_correo_prueba(settings, args):
    from framework.notifier import send
    ok = send(settings, "Prueba del sistema de alertas", "<p>El correo funciona.</p>")
    print("Enviado" if ok else "No enviado: revisa SMTP_USER, SMTP_PASS y ALERT_TO en el .env")
    return 0 if ok else 1


COMMANDS = {"ciclo": cmd_ciclo, "estado": cmd_estado, "etiquetar": cmd_etiquetar,
            "evaluar": cmd_evaluar, "simular": cmd_simular, "informe": cmd_informe,
            "estudio": cmd_estudio, "docs": cmd_docs, "correo-prueba": cmd_correo_prueba}


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if not argv or argv[0] not in COMMANDS:
        print(__doc__)
        return 0 if not argv else 2
    return COMMANDS[argv[0]](Settings.load(), argv[1:])


if __name__ == "__main__":
    sys.exit(main())
