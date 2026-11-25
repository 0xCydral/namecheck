"""Web search: DuckDuckGo first, Bing when DuckDuckGo refuses, and the result parsers."""
import base64
import re
import threading
import time
import urllib.parse
from html import unescape

from . import config
from .util import has_software_word, registrable_domain, strip_tags, whole_word


class Search:
    URL = "https://html.duckduckgo.com/html/"
    BING = "https://www.bing.com/search?q="
    # DuckDuckGo bans an IP that asks too fast, and the ban outlasts the run. After this many
    # refusals in a row that engine is dropped for the rest of the run and Bing answers instead,
    # so one ban does not turn every name's search into "unverified".
    MAX_REFUSALS = 1

    def __init__(self, http):
        self.http = http
        self._refusals = 0
        self._bing_refusals = 0
        self._lock = threading.Lock()
        self._refusal_at = 0.0

    def _refused(self):
        # A block is not a per-name accident: once one engine refuses, every other name in the
        # run would wait out the same timeout for the same answer. Cool both engines down.
        with self._lock:
            self._refusals += 1
            self._refusal_at = time.time()

    def _cooling(self):
        with self._lock:
            return self._refusals >= self.MAX_REFUSALS and \
                time.time() - self._refusal_at < 600

    def _allowed(self):
        return not self._cooling()

    def _bing_allowed(self):
        with self._lock:
            return self._bing_refusals < self.MAX_REFUSALS

    def _bing_refused(self):
        with self._lock:
            self._bing_refusals += 1

    def run(self, name):
        """One query per engine, a refusal is never a result, and DDG falls back to Bing.

        DuckDuckGo answers a burst with 202/anomaly, 403 or a hang. None of those is an answer,
        so none is cached as a result. After the first refusal the run stops asking that engine
        and records the rest of its searches as unverified, instead of paying the timeout once
        per name.
        """
        q = '"%s" software' % name
        out = {"query": q, "http": 0, "results": [], "unverified": False, "engine": None}
        # A good answer from an earlier run is the answer: a warm run costs no request.
        hit = self.cached(name)
        if hit is not None:
            out["http"] = hit.get("http", 200)
            out["results"] = parse_ddg(hit.get("body") or "", config.HITS_SEARCH)
            out["engine"] = "duckduckgo (cached)"
            out["cached"] = True
            return out
        if self._allowed():
            got = self._ddg(q, out)
            if got is not None:
                return got
        if self._bing_allowed():
            got = self._bing(q, out)
            if got is not None:
                return got
        out["unverified"] = True
        out["error"] = "every search engine refused this run"
        return out

    def _ddg(self, q, out):
        body = urllib.parse.urlencode({"q": q})
        res = self.http.fetch(self.URL, data=body, method="POST", rps=config.SEARCH_MAX_RPS,
                              timeout=8, no_cache=True,
                              headers={
                                  "Content-Type": "application/x-www-form-urlencoded",
                                  "Accept": "text/html,application/xhtml+xml",
                                  "Referer": "https://html.duckduckgo.com/"})
        out["http"] = res["http"]
        text = res.get("body") or ""
        low = text.lower()
        results = parse_ddg(text, config.HITS_SEARCH)
        refused = res["http"] != 200 or "anomaly" in low or (
            "captcha" in low and not results) or (not results and len(text) < 2000)
        if refused:
            self._refused()
            return None
        out["results"] = results
        out["engine"] = "duckduckgo"
        self.http.cache.put(self._key(body), res)
        with self._lock:
            self._refusals = 0
        if not results and "no results" not in low:
            out["unverified"] = True
            out["error"] = "no results parsed"
        return out

    def _bing(self, q, out):
        url = self.BING + urllib.parse.quote_plus(q)
        res = self.http.fetch(url, timeout=12, rps=1,
                              headers={"Accept": "text/html,application/xhtml+xml",
                                       "Accept-Language": "en-US,en;q=0.9"})
        out["http"] = res["http"]
        text = res.get("body") or ""
        results = parse_bing(text, config.HITS_SEARCH)
        if res["http"] != 200 or not results:
            self._bing_refused()
            return None
        out["results"] = results
        out["engine"] = "bing"
        with self._lock:
            self._bing_refusals = 0
        return out

    def _key(self, body):
        # Must match Http.fetch's key byte for byte, or a warm cache never serves search.
        return "POST %s %r" % (self.URL, body[:200])

    def cached(self, name):
        q = '"%s" software' % name
        body = urllib.parse.urlencode({"q": q})
        return self.http.cache.get(self._key(body))


def parse_ddg(text, limit=8):
    """Top organic results: title, url, snippet. Ad redirects are dropped."""
    out = []
    blocks = re.split(r'class="result\s', text)
    for blk in blocks[1:]:
        if "result--ad" in blk[:200]:
            continue
        m = re.search(r'class="result__a"[^>]*href="([^"]+)"[^>]*>(.*?)</a>', blk, re.S)
        if not m:
            continue
        url = unescape(m.group(1))
        if "duckduckgo.com/y.js" in url or url.startswith("/"):
            continue
        title = strip_tags(m.group(2))
        s = re.search(r'class="result__snippet"[^>]*>(.*?)</a>', blk, re.S)
        snippet = strip_tags(s.group(1)) if s else ""
        out.append({"title": title[:180], "url": url, "snippet": snippet[:300]})
        if len(out) >= limit:
            break
    return out


def parse_bing(text, limit=8):
    """Top organic results from a Bing HTML page: title, url, snippet.

    Bing wraps outbound links in its own ck/a redirect carrying the target base64-encoded in
    `u=a1...`, so the real URL is decoded out of it; a link that does not decode is dropped
    rather than reported as a bing.com hit.
    """
    out = []
    for blk in re.split(r'class="b_algo"', text or "")[1:]:
        m = re.search(r"<h2[^>]*>\s*<a[^>]*href=\"([^\"]+)\"[^>]*>(.*?)</a>", blk, re.S)
        if not m:
            continue
        url = unescape(m.group(1))
        url = _bing_target(url)
        if not url:
            continue
        title = strip_tags(m.group(2))
        s = re.search(r"<p[^>]*>(.*?)</p>", blk, re.S)
        snippet = strip_tags(s.group(1)) if s else ""
        out.append({"title": title[:180], "url": url, "snippet": snippet[:300]})
        if len(out) >= limit:
            break
    return out


def _bing_target(url):
    if "bing.com/ck/a" not in url:
        return url if url.startswith("http") else ""
    q = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
    raw = (q.get("u") or [""])[0]
    if not raw.startswith("a1"):
        return ""
    b64 = raw[2:]
    b64 += "=" * (-len(b64) % 4)
    try:
        return base64.urlsafe_b64decode(b64).decode("utf-8", "replace")
    except Exception:
        return ""


def exact_software_hit(name, result):
    """Whole-word name in the title or the registrable domain, plus a software word."""
    title = result.get("title") or ""
    dom = registrable_domain(result.get("url") or "")
    in_name = whole_word(name, title) or whole_word(name, dom)
    if not in_name:
        return False
    return has_software_word(title) or has_software_word(result.get("snippet") or "")
