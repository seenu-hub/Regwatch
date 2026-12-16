import html as H
import json
import os
import smtplib
import urllib.request
from datetime import datetime, timedelta, timezone
from email.mime.text import MIMEText
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "digests"


def new_items(con, hours=26):
    since = (datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat(timespec="seconds")
    return con.execute("SELECT * FROM items WHERE baseline=0 AND first_seen>=? "
                       "ORDER BY priority DESC, regulator, published DESC", (since,)).fetchall()


def build(items, warnings):
    today = datetime.now().strftime("%d %b %Y")
    md = [f"# Regulatory updates: {today}", f"{len(items)} new item(s).", ""]
    h = [f"<h2>Regulatory updates: {today}</h2><p>{len(items)} new item(s).</p>"]
    if warnings:
        md += ["## Source health warnings"] + [f"- {w}" for w in warnings] + [""]
        h.append("<h3>Source health warnings</h3><ul>" + "".join(f"<li>{H.escape(w)}</li>" for w in warnings) + "</ul>")
    cur = None
    for r in items:
        if r["regulator"] != cur:
            cur = r["regulator"]
            md.append(f"## {cur}")
            h.append(f"<h3>{H.escape(cur)}</h3>")
        flag = "🔴 " if r["priority"] else ""
        meta = " | ".join(x for x in [r["published"], r["tags"]] if x)
        md.append(f"- {flag}[{r['title']}]({r['url']})" + (f" ({meta})" if meta else ""))
        h.append(f"<p>{flag}<a href='{H.escape(r['url'])}'>{H.escape(r['title'])}</a>"
                 f"<br><small>{H.escape(meta)}</small>")
        if r["summary"]:
            md.append(f"  - {r['summary']}")
            h.append(f"<br>{H.escape(r['summary'])}")
        h.append("</p>")
    if not items:
        md.append("No new updates today.")
        h.append("<p>No new updates today.</p>")
    return "\n".join(md), "\n".join(h)


def save(md, html):
    OUT.mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%d")
    (OUT / f"{stamp}.md").write_text(md, encoding="utf-8")
    (OUT / f"{stamp}.html").write_text(html, encoding="utf-8")
    return OUT / f"{stamp}.html"


def send_email(subject, html):
    host, to = os.getenv("SMTP_HOST"), os.getenv("DIGEST_TO")
    if not (host and to):
        return False
    msg = MIMEText(html, "html", "utf-8")
    msg["Subject"], msg["From"], msg["To"] = subject, os.getenv("SMTP_FROM", os.getenv("SMTP_USER", "")), to
    with smtplib.SMTP(host, int(os.getenv("SMTP_PORT", 587))) as s:
        s.starttls()
        if os.getenv("SMTP_USER"):
            s.login(os.getenv("SMTP_USER"), os.getenv("SMTP_PASSWORD", ""))
        s.sendmail(msg["From"], [x.strip() for x in to.split(",")], msg.as_string())
    return True


def send_slack(md):
    url = os.getenv("SLACK_WEBHOOK_URL")
    if not url:
        return False
    req = urllib.request.Request(url, data=json.dumps({"text": md[:3500]}).encode(),
                                 headers={"Content-Type": "application/json"})
    urllib.request.urlopen(req, timeout=20)
    return True
