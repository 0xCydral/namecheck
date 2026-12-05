"""US trademark search: exact and one-edit marks from the USPTO's public search API."""
import json

from . import config
from .util import classes_of, levenshtein

USPTO_URL = "https://tmsearch.uspto.gov/prod-stage-v1-0-0/tmsearch"


class Trademarks:
    def __init__(self, http):
        self.http = http

    def query(self, q, size=100, frm=0, timeout=25):
        payload = json.dumps({
            "query": {"bool": {"must": [{"query_string": {"query": q,
                                                          "default_operator": "AND"}}]}},
            "size": size, "from": frm, "track_total_hits": True,
        })
        # Pace requests to reduce refusals from the public register.
        res = self.http.fetch(USPTO_URL, data=payload, timeout=timeout, rps=3,
                              headers={"Content-Type": "application/json",
                                       "Origin": "https://tmsearch.uspto.gov",
                                       "Accept": "application/json"})
        return res

    def hits(self, q, cap=300):
        """Rows from a query, following the 100-row pages up to `cap`."""
        rows, total, http = [], None, None
        for frm in range(0, cap, 100):
            res = self.query(q, size=100, frm=frm)
            http = res["http"]
            if http != 200:
                return rows, None, http
            try:
                j = json.loads(res["body"])
            except ValueError:
                return rows, None, http
            hits = j.get("hits", {})
            total = hits.get("totalValue", hits.get("total"))
            page = hits.get("hits", [])
            rows.extend(page)
            if not page or total is None or len(rows) >= total:
                break
        return rows, total, http

    def screen_all(self, name):
        """The name, plus its core words when generic words were dropped from it."""
        core = core_words(name)
        tm = self.screen(name)
        return tm if core == name else merge_screens(tm, self.screen(core))

    def screen(self, name):
        """Exact and one-edit marks, alive, in classes 9/35/36/42. Pure given rows."""
        q = "%s AND LD:true AND IC:(009 OR 035 OR 036 OR 042)" % wordmark_query(name)
        rows, total, http = self.hits(q)
        if http != 200:
            return {"query": q, "http": http, "total": None, "exact": [], "near": [],
                    "unverified": True}
        exact, near, seen = [], [], set()
        for row in rows:
            src = row.get("source", row)
            wm = (src.get("wordmark") or "").strip()
            rid = row.get("id") or src.get("id")
            if not wm or rid in seen:
                continue
            seen.add(rid)
            dist = levenshtein(name, wm)
            if dist > 1 or src.get("alive") is not True:
                continue
            keep = classes_of(src.get("internationalClass")) & config.KEEP_CLASSES
            if not keep:
                continue
            item = {"serial": str(rid), "wordmark": wm,
                    "owner": _owner_text(src.get("ownerName")),
                    "classes": sorted(keep), "dist": dist,
                    "url": "https://tsdr.uspto.gov/#caseNumber=%s&caseSearchType=US_APPLICATION&caseType=DEFAULT&searchType=statusSearch" % rid}
            (exact if dist == 0 else near).append(item)
        return {"query": q, "http": http, "total": total, "exact": exact,
                "near": near, "unverified": False}


# Words an examiner treats as descriptive: "Handful Software" stands or falls on HANDFUL.
GENERIC_WORDS = {"labs", "lab", "software", "studio", "studios", "works", "apps", "app",
                 "inc", "co", "company", "hq", "group", "tech", "technologies", "systems",
                 "digital", "the"}


def core_words(name):
    """The distinctive part of a name; the name itself when nothing generic is in it."""
    words = [w for w in name.split() if w.lower() not in GENERIC_WORDS]
    return " ".join(words) or name


def merge_screens(phrase, core):
    """One screen holding the phrase's marks and its core words' marks, once each."""
    out = {"query": "%s ; %s" % (phrase["query"], core["query"]),
           "http": phrase["http"] if phrase["http"] != 200 else core["http"],
           "total": (phrase.get("total") or 0) + (core.get("total") or 0),
           "unverified": bool(phrase.get("unverified") or core.get("unverified"))}
    seen = set()
    for key in ("exact", "near"):
        out[key] = []
        for m in phrase.get(key, []) + core.get(key, []):
            if m["serial"] not in seen:
                seen.add(m["serial"])
                out[key].append(m)
    return out


def wordmark_query(name):
    """One word gets a one-edit fuzzy match; several words are matched as a phrase."""
    if " " in name:
        return 'WD:"%s"' % name.upper()
    return "WD:%s~1" % name.upper()


def _owner_text(owner):
    if isinstance(owner, list):
        return "; ".join(str(o) for o in owner)[:200]
    return str(owner or "")[:200]
