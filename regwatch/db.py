import hashlib
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "regwatch.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS items (
  id TEXT PRIMARY KEY, source TEXT, regulator TEXT, title TEXT, url TEXT,
  published TEXT, first_seen TEXT, tags TEXT DEFAULT '', priority INTEGER DEFAULT 0,
  summary TEXT DEFAULT '', baseline INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS runs (
  id INTEGER PRIMARY KEY AUTOINCREMENT, source TEXT, run_at TEXT,
  ok INTEGER, found INTEGER, new INTEGER, error TEXT DEFAULT ''
);
CREATE INDEX IF NOT EXISTS ix_items_seen ON items(first_seen);
CREATE INDEX IF NOT EXISTS ix_runs_source ON runs(source, run_at);
"""


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect(path=None):
    p = Path(path) if path else DB_PATH
    p.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(p)
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    return con


def item_id(source, url, title):
    return hashlib.sha256(f"{source}|{url}|{title.strip().lower()}".encode()).hexdigest()[:24]


def has_history(con, source):
    return con.execute("SELECT 1 FROM runs WHERE source=? AND ok=1 LIMIT 1", (source,)).fetchone() is not None


def insert_new(con, source, regulator, items, baseline):
    """Insert items not seen before. Returns the list of newly inserted rows (dicts)."""
    new = []
    for it in items:
        iid = item_id(source, it["url"], it["title"])
        if con.execute("SELECT 1 FROM items WHERE id=?", (iid,)).fetchone():
            continue
        row = dict(id=iid, source=source, regulator=regulator, title=it["title"], url=it["url"],
                   published=it.get("published") or "", first_seen=now(), baseline=1 if baseline else 0)
        con.execute("INSERT INTO items(id,source,regulator,title,url,published,first_seen,baseline) "
                    "VALUES(:id,:source,:regulator,:title,:url,:published,:first_seen,:baseline)", row)
        new.append(row)
    con.commit()
    return new


def update_enrichment(con, iid, tags, priority, summary=""):
    con.execute("UPDATE items SET tags=?, priority=?, summary=? WHERE id=?",
                (", ".join(tags), int(priority), summary, iid))
    con.commit()


def log_run(con, source, ok, found, new, error=""):
    con.execute("INSERT INTO runs(source,run_at,ok,found,new,error) VALUES(?,?,?,?,?,?)",
                (source, now(), int(ok), found, new, error[:500]))
    con.commit()
