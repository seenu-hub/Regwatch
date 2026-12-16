import re
import warnings
from urllib.parse import urljoin

import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
import requests
from bs4 import BeautifulSoup
from dateutil import parser as dparse
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

UA = "Mozilla/5.0 (compatible; RegWatch/1.0; internal compliance monitoring)"
DOC_EXT = (".pdf", ".doc", ".docx", ".xls", ".xlsx", ".zip")
NOISE = {"home", "contact us", "sitemap", "about us", "skip to main content", "login", "faq", "faqs",
         "feedback", "disclaimer", "privacy policy", "terms and conditions", "screen reader access",
         "read more", "click here", "more", "view all", "rti", "hyperlinking policy", "help", "back"}
NOTICE_WORDS = re.compile(r"notif|circular|notice|order|gazette|guideline|amend|rule|regulation|press release|"
                          r"advisory|public notice|office memorandum|corrigendum|draft|standard|licen[cs]e", re.I)
DATE_PATTERNS = [
    r"\b\d{1,2}[/\-.]\d{1,2}[/\-.]\d{4}\b",
    r"\b\d{1,2}(?:st|nd|rd|th)?[ \-]+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*[ ,\-]+\d{4}\b",
    r"\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\.? \d{1,2}, \d{4}\b",
    r"\b\d{4}-\d{2}-\d{2}\b",
]
DATE_RE = re.compile("|".join(DATE_PATTERNS), re.I)


def session(verify=True):
    s = requests.Session()
    retry = Retry(total=3, backoff_factor=2, status_forcelist=[429, 500, 502, 503, 504])
    s.mount("https://", HTTPAdapter(max_retries=retry))
    s.mount("http://", HTTPAdapter(max_retries=retry))
    s.headers.update({"User-Agent": UA, "Accept-Language": "en-IN,en;q=0.9"})
    s.verify = verify
    if not verify:
        warnings.filterwarnings("ignore", message="Unverified HTTPS request")
    return s


def fetch_static(url, verify=True, timeout=45):
    r = session(verify).get(url, timeout=timeout)
    r.raise_for_status()
    return r.content if "xml" in r.headers.get("content-type", "") else r.text


def fetch_rendered(url, timeout=60):
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as e:
        raise RuntimeError("js: true needs Playwright: pip install playwright && playwright install chromium") from e
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(user_agent=UA, ignore_https_errors=True)
        page.goto(url, wait_until="networkidle", timeout=timeout * 1000)
        html = page.content()
        b.close()
    return html


def norm_date(text):
    m = DATE_RE.search(text or "")
    if not m:
        return ""
    try:
        return dparse.parse(m.group(0).replace("th ", " ").replace("st ", " ").replace("nd ", " ").replace("rd ", " "),
                            dayfirst=True).date().isoformat()
    except (ValueError, OverflowError):
        return ""


def _local(tag):
    return tag.rsplit("}", 1)[-1]


def parse_rss(content):
    """Minimal RSS 2.0 / Atom parser (no external dependency)."""
    if isinstance(content, str):
        content = content.encode("utf-8")
    root = ET.fromstring(content)
    out = []
    for el in root.iter():
        if _local(el.tag) not in ("item", "entry"):
            continue
        f = {}
        for ch in el:
            k = _local(ch.tag)
            if k == "link":
                f["link"] = ch.get("href") or (ch.text or "").strip()
            elif k in ("title", "pubDate", "published", "updated", "date"):
                f.setdefault(k, (ch.text or "").strip())
        raw = f.get("pubDate") or f.get("published") or f.get("updated") or f.get("date") or ""
        pub = ""
        if raw:
            try:
                pub = parsedate_to_datetime(raw).date().isoformat()
            except (TypeError, ValueError):
                pub = norm_date(raw)
        out.append({"title": " ".join(f.get("title", "").split()), "url": f.get("link", ""), "published": pub})
    return [o for o in out if o["title"] and o["url"]]


def parse_html(html, base_url, cfg=None):
    cfg = cfg or {}
    soup = BeautifulSoup(html, "html.parser")
    roots = soup.select(cfg["selector"]) if cfg.get("selector") else [soup]
    link_re = re.compile(cfg["link_pattern"], re.I) if cfg.get("link_pattern") else None
    min_len = cfg.get("min_title_len", 15)
    items, seen = [], set()
    for root in roots:
        for a in root.find_all("a", href=True):
            href = a["href"].strip()
            if href.lower().startswith(("javascript:", "#", "mailto:", "tel:")):
                continue
            title = " ".join(a.get_text(" ", strip=True).split())
            if len(title) < min_len or title.lower() in NOISE:
                continue
            url = urljoin(base_url, href)
            is_doc = url.lower().split("?")[0].endswith(DOC_EXT)
            if link_re:
                ok = bool(link_re.search(url) or link_re.search(title))
            else:
                ok = is_doc or bool(NOTICE_WORDS.search(title))
            if not ok or (url, title) in seen:
                continue
            seen.add((url, title))
            # date: look at the surrounding row/list item
            row = a.find_parent(["tr", "li", "article", "div"])
            ctx = row.get_text(" ", strip=True) if row else title
            published = norm_date(ctx[:400]) or norm_date(title)
            items.append({"title": title, "url": url, "published": published})
    return items


def collect(src):
    """Fetch and parse one source. Returns a list of {title,url,published}."""
    verify = src.get("verify_ssl", True)
    if src["type"] == "rss":
        return parse_rss(fetch_static(src["url"], verify))
    html = fetch_rendered(src["url"]) if src.get("js") else fetch_static(src["url"], verify)
    if isinstance(html, bytes):
        html = html.decode("utf-8", "ignore")
    items = parse_html(html, src["url"], src)
    return items[: src.get("max_items", 100)]
