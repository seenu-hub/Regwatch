import io
import os
import re
from pathlib import Path

import yaml

KW_PATH = Path(__file__).resolve().parent.parent / "config" / "keywords.yaml"


def load_keywords(path=KW_PATH):
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def _hit(term, text):
    t = term.strip()
    if len(t) <= 5 and t.isalpha():  # short acronyms: whole word only
        return re.search(rf"\b{re.escape(t)}\b", text, re.I) is not None
    return t.lower() in text.lower()


def tag(title, kw, extra_text=""):
    text = f"{title} {extra_text}"
    tags = [name for name, terms in kw["tags"].items() if any(_hit(t, text) for t in terms)]
    priority = any(_hit(p, text) for p in kw.get("priority", []))
    return tags, priority


def llm_enabled():
    return bool(os.getenv("ANTHROPIC_API_KEY")) and os.getenv("REGWATCH_LLM", "1") != "0"


def _pdf_text(url, verify=True, limit=6000):
    from pypdf import PdfReader
    from .collectors import session
    r = session(verify).get(url, timeout=60)
    r.raise_for_status()
    reader = PdfReader(io.BytesIO(r.content))
    text = " ".join((p.extract_text() or "") for p in reader.pages[:6])
    return " ".join(text.split())[:limit]


def summarize(title, url, verify=True):
    """Optional 2-3 line LLM summary. Returns '' on any failure (never blocks the run)."""
    if not llm_enabled():
        return ""
    try:
        import anthropic
        body = _pdf_text(url, verify) if url.lower().split("?")[0].endswith(".pdf") else ""
        client = anthropic.Anthropic()
        msg = client.messages.create(
            model=os.getenv("REGWATCH_MODEL", "claude-sonnet-4-5"),
            max_tokens=300,
            messages=[{"role": "user", "content":
                       "Summarize this Indian regulatory notice for a compliance team in 2-3 plain sentences. "
                       "State what changed, who is affected, and any effective date or deadline. "
                       "If the text is missing, summarize from the title only and say so.\n\n"
                       f"Title: {title}\nText: {body or '(not available)'}"}],
        )
        return msg.content[0].text.strip()
    except Exception as e:  # noqa: BLE001
        return ""
