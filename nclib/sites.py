"""Reading a registered domain's page, and classifying what sits on it."""
import re
from html import unescape

from . import config
from .util import has_software_word, strip_tags

TITLE_RE = re.compile(r"<title[^>]*>(.*?)</title", re.S | re.I)
DESC_RE = re.compile(r'<meta[^>]+name=["\']description["\'][^>]*content=["\']([^"\']*)',
                     re.I | re.S)
DESC_RE2 = re.compile(r'<meta[^>]+content=["\']([^"\']*)["\'][^>]*name=["\']description["\']',
                      re.I | re.S)


def parse_page(html_text):
    title = DESC = ""
    m = TITLE_RE.search(html_text or "")
    if m:
        title = " ".join(strip_tags(m.group(1)).split())[:180]
    m = DESC_RE.search(html_text or "") or DESC_RE2.search(html_text or "")
    if m:
        DESC = " ".join(unescape(m.group(1)).split())[:300]
    return title, DESC


def classify_page(http_status, title, description, body=""):
    """parked | software | other | blocked | none."""
    if not http_status and not title and not body:
        return "none"
    blob = " ".join([title or "", description or ""])
    low_blob = blob.lower()
    head = (body or "")[:20000].lower()
    if http_status in (406, 429, 503) or any(m in low_blob for m in config.BLOCKED_MARKERS[:4]):
        return "blocked"
    if any(m in low_blob or m in head[:4000] for m in config.BLOCKED_MARKERS):
        return "blocked"
    if any(m in low_blob or m in head for m in config.PARKED_MARKERS):
        return "parked"
    if not title.strip() and not description.strip():
        if http_status and http_status >= 400:
            return "none"
        if not (body or "").strip():
            return "none"
        return "parked" if "index of /" in head or len(body.strip()) < 400 else "other"
    if has_software_word(blob):
        return "software"
    return "other"


class Sites:
    def __init__(self, http):
        self.http = http

    def read(self, domain):
        out = {"domain": domain, "final_url": "", "title": "", "description": "",
               "http": 0, "class": "none", "tls_error": None}
        for scheme in ("https", "http"):
            res = self.http.fetch(f"{scheme}://{domain}/", timeout=8)
            if res.get("tls_error"):
                out["tls_error"] = res["tls_error"]
            if res.get("slow") and not res.get("body"):
                out["class"] = "none"
                out["error"] = "timeout"
                return out
            if res["http"] or res["body"]:
                out["http"] = res["http"]
                out["final_url"] = res.get("final_url") or f"{scheme}://{domain}/"
                title, desc = parse_page(res["body"])
                out["title"], out["description"] = title, desc
                out["class"] = classify_page(res["http"], title, desc, res["body"])
                return out
        return out
