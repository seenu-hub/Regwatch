import argparse
import sys
from pathlib import Path

import yaml

from datetime import datetime

from . import collectors, db, digest, enrich, health, site

CFG = Path(__file__).resolve().parent.parent / "config" / "sources.yaml"


def load_sources(path=CFG):
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)["sources"]


def run(only=None, send=True, db_path=None, sources=None, collect_fn=None):
    collect_fn = collect_fn or collectors.collect
    sources = sources or load_sources()
    kw = enrich.load_keywords()
    con = db.connect(db_path)
    total_new = 0
    for src in sources:
        if src.get("enabled", True) is False or (only and only.lower() not in src["name"].lower()):
            continue
        baseline = not db.has_history(con, src["name"])
        try:
            found = collect_fn(src)
            new = db.insert_new(con, src["name"], src["regulator"], found, baseline)
            for row in new:
                tags, prio = enrich.tag(row["title"], kw)
                summ = "" if baseline else enrich.summarize(row["title"], row["url"], src.get("verify_ssl", True))
                db.update_enrichment(con, row["id"], tags, prio, summ)
            db.log_run(con, src["name"], True, len(found), len(new))
            total_new += 0 if baseline else len(new)
            tag_ = " (baseline load, not in digest)" if baseline else ""
            print(f"[ok]   {src['name']}: found {len(found)}, new {len(new)}{tag_}")
        except Exception as e:  # noqa: BLE001
            db.log_run(con, src["name"], False, 0, 0, str(e))
            print(f"[FAIL] {src['name']}: {e}")
    warns = health.warnings(con, sources)
    items = digest.new_items(con)
    md, html = digest.build(items, warns)
    path = digest.save(md, html)
    (digest.OUT / "LATEST.md").write_text(md, encoding="utf-8")
    site.build_site(con, warns, datetime.now().strftime("%d %b %Y %H:%M"))
    print(f"\nDigest: {path} ({len(items)} new items, {len(warns)} warnings)")
    if send:
        if digest.send_email(f"Regulatory updates: {len(items)} new", html):
            print("Email sent.")
        if digest.send_slack(md):
            print("Slack message sent.")
    return total_new


def test(only=None):
    """Dry-run every source: show what would be collected, change nothing."""
    for src in load_sources():
        if only and only.lower() not in src["name"].lower():
            continue
        flag = "" if src.get("enabled", True) else " [disabled]"
        try:
            items = collectors.collect(src)
            print(f"\n{src['name']}{flag}: {len(items)} items")
            for it in items[:5]:
                print(f"   {it['published'] or '----------'}  {it['title'][:80]}\n                {it['url']}")
            if not items:
                print("   ! nothing found: set a 'selector' for the listing area in sources.yaml")
        except Exception as e:  # noqa: BLE001
            print(f"\n{src['name']}{flag}: ERROR {e}")


def main():
    ap = argparse.ArgumentParser(prog="regwatch")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="collect, store, build digest, send")
    r.add_argument("--only")
    r.add_argument("--no-send", action="store_true")
    t = sub.add_parser("test", help="dry-run sources without saving")
    t.add_argument("--only")
    sub.add_parser("health", help="show source health warnings")
    a = ap.parse_args()
    if a.cmd == "run":
        run(a.only, send=not a.no_send)
    elif a.cmd == "test":
        test(a.only)
    elif a.cmd == "health":
        w = health.warnings(db.connect(), load_sources())
        print("\n".join(w) if w else "All sources healthy.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
