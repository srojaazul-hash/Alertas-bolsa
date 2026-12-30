"""framework.store — Memoria del sistema (SQLite, un solo archivo).

La v1 solo guardaba URLs vistas: no se podía saber qué se había detectado hace una
semana ni medir si un cambio de reglas mejoraba algo. Aquí queda todo: artículos con
su texto, señales, eventos, alertas, etiquetas, precios y operaciones.

El texto de los artículos se borra a los `KEEP_BODY_DAYS` días si nadie lo ha
etiquetado; el resto ocupa poco y se conserva.
"""

import json
import re
import sqlite3
import zlib
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit

from framework.text import normalize

KEEP_BODY_DAYS = 120

_SCHEMA = """
CREATE TABLE IF NOT EXISTS runs(
  id INTEGER PRIMARY KEY, started TEXT NOT NULL, finished TEXT, git_commit TEXT,
  fetched INTEGER DEFAULT 0, new INTEGER DEFAULT 0, signals INTEGER DEFAULT 0, error TEXT);
CREATE TABLE IF NOT EXISTS articles(
  id INTEGER PRIMARY KEY, url TEXT NOT NULL UNIQUE, link TEXT NOT NULL, title TEXT NOT NULL,
  title_key TEXT NOT NULL, body BLOB, source TEXT NOT NULL, feed TEXT NOT NULL,
  published TEXT NOT NULL, fetched TEXT NOT NULL, run_id INTEGER,
  UNIQUE(source, title_key));
CREATE TABLE IF NOT EXISTS events(
  id INTEGER PRIMARY KEY, asset TEXT NOT NULL, grp TEXT NOT NULL, zone_grp TEXT NOT NULL,
  category TEXT NOT NULL, zone TEXT NOT NULL, phase INTEGER NOT NULL, phase_start TEXT NOT NULL,
  opened TEXT NOT NULL, last_evidence TEXT NOT NULL, score REAL NOT NULL DEFAULT 0,
  peak REAL NOT NULL DEFAULT 0, level TEXT, title TEXT, closed TEXT,
  alerted_level TEXT, alerted_phase INTEGER);
CREATE INDEX IF NOT EXISTS ix_events_open ON events(asset, closed);
CREATE TABLE IF NOT EXISTS signals(
  id INTEGER PRIMARY KEY, article_id INTEGER NOT NULL REFERENCES articles(id), asset TEXT NOT NULL,
  category TEXT NOT NULL, zone TEXT NOT NULL, direction INTEGER NOT NULL, severity REAL NOT NULL,
  detail TEXT NOT NULL, engine TEXT NOT NULL, event_id INTEGER REFERENCES events(id),
  created TEXT NOT NULL, UNIQUE(article_id, asset));
CREATE INDEX IF NOT EXISTS ix_signals_event ON signals(event_id);
CREATE TABLE IF NOT EXISTS alerts(
  id INTEGER PRIMARY KEY, event_id INTEGER NOT NULL REFERENCES events(id), reason TEXT NOT NULL,
  level TEXT NOT NULL, score REAL NOT NULL, phase INTEGER NOT NULL, created TEXT NOT NULL,
  first_published TEXT, mode TEXT NOT NULL DEFAULT 'email', sent TEXT, attempts INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS labels(
  article_id INTEGER NOT NULL REFERENCES articles(id), asset TEXT NOT NULL, label TEXT NOT NULL,
  labelled TEXT NOT NULL, PRIMARY KEY(article_id, asset));
CREATE TABLE IF NOT EXISTS health(
  source TEXT PRIMARY KEY, failures INTEGER NOT NULL DEFAULT 0, last_ok TEXT, last_try TEXT,
  last_error TEXT, last_count INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS prices(
  ticker TEXT NOT NULL, date TEXT NOT NULL, close REAL NOT NULL, PRIMARY KEY(ticker, date));
CREATE TABLE IF NOT EXISTS llm_calls(
  id INTEGER PRIMARY KEY, kind TEXT NOT NULL, model TEXT NOT NULL, article_id INTEGER, asset TEXT,
  created TEXT NOT NULL, ok INTEGER NOT NULL, output TEXT);
CREATE TABLE IF NOT EXISTS analyses(
  id INTEGER PRIMARY KEY, alert_id INTEGER NOT NULL REFERENCES alerts(id), engine TEXT NOT NULL,
  created TEXT NOT NULL, input TEXT NOT NULL, output TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS trades(
  id INTEGER PRIMARY KEY, analysis_id INTEGER NOT NULL REFERENCES analyses(id), asset TEXT NOT NULL,
  ticker TEXT NOT NULL, side INTEGER NOT NULL, notional REAL NOT NULL, reason TEXT NOT NULL,
  created TEXT NOT NULL, entry_date TEXT, entry REAL, exit_date TEXT, exit REAL, exit_reason TEXT,
  pnl REAL);
CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT);
"""


def now() -> datetime:
    return datetime.now(timezone.utc)


def iso(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse(text: str) -> datetime:
    return datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def normalize_url(url: str) -> str:
    """URL canónica para no repetir artículos: sin query, fragmento, www ni barra final."""
    if not url:
        return ""
    parts = urlsplit(url.strip())
    if parts.scheme.lower() not in ("http", "https"):
        return url.strip()
    host = parts.netloc.lower()
    host = host[4:] if host.startswith("www.") else host
    return f"https://{host}{parts.path.rstrip('/')}"


def title_key(title: str) -> str:
    return re.sub(r"[^\w]+", " ", normalize(title)).strip()[:200]


class Store:
    def __init__(self, path):
        if str(path) != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(str(path), timeout=30)
        self.db.row_factory = sqlite3.Row
        if str(path) != ":memory:":
            self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.executescript(_SCHEMA)
        self.db.commit()

    def close(self):
        self.db.close()

    def all(self, sql, *args):
        return self.db.execute(sql, args).fetchall()

    def one(self, sql, *args):
        return self.db.execute(sql, args).fetchone()

    def insert(self, table: str, **values) -> int:
        cols = ", ".join(values)
        marks = ", ".join("?" * len(values))
        return self.db.execute(f"INSERT INTO {table}({cols}) VALUES({marks})",
                               tuple(values.values())).lastrowid

    def update(self, table: str, row_id: int, **values) -> None:
        sets = ", ".join(f"{k}=?" for k in values)
        self.db.execute(f"UPDATE {table} SET {sets} WHERE id=?", (*values.values(), row_id))

    # -- Artículos ---------------------------------------------------------

    def knows(self, url: str, source: str, title: str) -> bool:
        return self.one("SELECT 1 FROM articles WHERE url=? OR (source=? AND title_key=?)",
                        normalize_url(url), source, title_key(title)) is not None

    def add_article(self, *, url, title, body, source, feed, published, run_id=None, when=None) -> int:
        return self.insert(
            "articles", url=normalize_url(url), link=url, title=title, title_key=title_key(title),
            body=zlib.compress((body or "").encode("utf-8")), source=source, feed=feed,
            published=iso(published), fetched=iso(when or now()), run_id=run_id)

    @staticmethod
    def body(row) -> str:
        return zlib.decompress(row["body"]).decode("utf-8") if row["body"] else ""

    def add_signal(self, article_id: int, asset: str, signal, event_id, when=None) -> int:
        detail = {k: getattr(signal, k) for k in
                  ("matched", "impact", "strength", "exposure", "relevance", "prominence", "modality")}
        return self.insert("signals", article_id=article_id, asset=asset, category=signal.category,
                           zone=signal.zone, direction=signal.direction, severity=signal.severity,
                           detail=json.dumps(detail, ensure_ascii=False), engine=signal.engine,
                           event_id=event_id, created=iso(when or now()))

    # -- Salud de fuentes --------------------------------------------------

    # Reintentos cada vez más espaciados; nunca se abandona del todo. En la v1 una
    # fuente degradada no se volvía a probar jamás.
    _COOLDOWN = ((3, 0), (15, 24), (10 ** 9, 72))

    def should_try(self, source: str, when=None) -> bool:
        row = self.one("SELECT * FROM health WHERE source=?", source)
        if row is None or row["last_try"] is None:
            return True
        hours = next(h for limit, h in self._COOLDOWN if row["failures"] < limit)
        return (when or now()) - parse(row["last_try"]) >= timedelta(hours=hours)

    def record_fetch(self, source: str, count=None, error: str = None, when=None) -> None:
        stamp = iso(when or now())
        self.db.execute("INSERT OR IGNORE INTO health(source) VALUES(?)", (source,))
        if error is None:
            self.db.execute("UPDATE health SET failures=0, last_ok=?, last_try=?, last_error=NULL,"
                            " last_count=? WHERE source=?", (stamp, stamp, count or 0, source))
        else:
            self.db.execute("UPDATE health SET failures=failures+1, last_try=?, last_error=?"
                            " WHERE source=?", (stamp, error[:200], source))

    # -- Varios --------------------------------------------------------------

    def get_meta(self, key: str, default=None):
        row = self.one("SELECT value FROM meta WHERE key=?", key)
        return row["value"] if row else default

    def set_meta(self, key: str, value: str) -> None:
        self.db.execute("INSERT INTO meta(key, value) VALUES(?, ?)"
                        " ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, str(value)))

    def purge(self, when=None) -> None:
        limit = iso((when or now()) - timedelta(days=KEEP_BODY_DAYS))
        self.db.execute("UPDATE articles SET body=NULL WHERE fetched<? AND body IS NOT NULL"
                        " AND id NOT IN (SELECT article_id FROM labels)", (limit,))
