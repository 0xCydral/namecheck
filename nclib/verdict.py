"""The verdict rules: evidence in, TAKEN / RISKY / CLEAR out, with the reason for each."""
from . import config
from .search import exact_software_hit
from .util import label

WEIGHTS = {
    "trademark_exact_9_42": 100,
    "software_site": 80,
    "search_hits": 15,          # per exact_software_hit
    "trademark_exact_35_36": 35,
    "trademark_near_9_42": 25,
    "blocked_or_other_site": 10,
    "handle_exact": 20,         # GitHub org / npm / PyPI / crates
    "app_exact": 20,
    "few_free_alternatives": 10,
    "unverified": 2,            # per unverified registry
}
FREE_ALTERNATIVES = ["get{n}.com", "use{n}.com", "try{n}.com", "{n}hq.com",
                     "{n}app.com", "{n}.app"]


def verdict_for(name, tm, domains, sites, handles, apps, search):
    """Every verdict lists its reasons, each with the evidence behind it."""
    reasons = []
    score = 0
    n = label(name).lower()
    taken = risky = False

    exact = (tm or {}).get("exact", [])
    near = (tm or {}).get("near", [])
    for m in exact:
        cls = set(m.get("classes") or [])
        if cls & config.CLASS9_42:
            taken = True
            reasons.append(_r("taken", "trademark_exact_9_42",
                              "Exact mark %s (class %s) alive: %s" %
                              (m["wordmark"], "/".join(m["classes"]), m["owner"]),
                              serial=m.get("serial"), url=m.get("url")))
        elif cls & config.CLASS35_36:
            risky = True
            reasons.append(_r("risky", "trademark_exact_35_36",
                              "Exact mark %s (class %s only) alive: %s" %
                              (m["wordmark"], "/".join(m["classes"]), m["owner"]),
                              serial=m.get("serial"), url=m.get("url")))
    for m in near:
        if set(m.get("classes") or []) & config.CLASS9_42:
            risky = True
            reasons.append(_r("risky", "trademark_near_9_42",
                              "One edit away: %s (class %s) alive: %s" %
                              (m["wordmark"], "/".join(m["classes"]), m["owner"]),
                              serial=m.get("serial"), url=m.get("url")))

    for dom, info in sorted((sites or {}).items()):
        cls = info.get("class")
        if cls == "software":
            taken = True
            reasons.append(_r("taken", "software_site",
                              "%s is a software site: %s" % (dom, info.get("title") or "?"),
                              url=info.get("final_url")))
        elif cls in ("other", "blocked"):
            reasons.append(_r("risky", "blocked_or_other_site",
                              "%s is %s: %s" % (dom, cls, info.get("title") or "?"),
                              url=info.get("final_url")))
            if dom == n + ".com":
                risky = True

    hits = [h for h in (search or {}).get("results", []) if exact_software_hit(name, h)]
    if len(hits) >= 2:
        taken = True
    elif hits:
        risky = True
    for h in hits:
        reasons.append(_r("taken" if len(hits) >= 2 else "risky", "search_hits",
                          "Search hit: %s" % h["title"], url=h["url"]))

    gh = (handles or {}).get("github") or {}
    if gh.get("exists") and (gh.get("login") or "").lower() == n:
        risky = True
        reasons.append(_r("risky", "handle_exact", "GitHub %s/%s exists" %
                          (gh.get("type"), gh.get("login", name)), url=gh.get("url")))
    for kind in ("npm", "pypi", "crates"):
        p = (handles or {}).get(kind) or {}
        if p.get("exists"):
            risky = True
            reasons.append(_r("risky", "handle_exact", "%s package %s exists: %s" %
                              (kind, n, p.get("description") or p.get("title") or ""),
                              url=p.get("url")))
    if (apps or {}).get("hits"):
        risky = True
        for a in apps["hits"]:
            reasons.append(_r("risky", "app_exact", "App Store: %s (%s)" %
                              (a["trackName"], a.get("seller") or "?"), url=a.get("url")))

    free_alt = [f.format(n=n) for f in FREE_ALTERNATIVES]
    free_count = sum(1 for d in free_alt if (domains.get(d) or {}).get("status") == "free")
    if free_count < 2:
        risky = True
        reasons.append(_r("risky", "few_free_alternatives",
                          "Only %d of %d alternative domains are free" %
                          (free_count, len(free_alt)), url=None))

    unverified = []
    if (tm or {}).get("unverified"):
        unverified.append("USPTO (HTTP %s)" % (tm or {}).get("http"))
    for reg, ctl in ((search and {"search": {"unverified": search.get("unverified"),
                                             "error": search.get("error")}}) or {}).items():
        if ctl.get("unverified"):
            unverified.append("web search (%s)" % (ctl.get("error") or "failed"))
    for k in ("github", "npm", "pypi", "crates", "itunes"):
        h = (handles or {}).get(k) or ({"itunes": apps} if k == "itunes" else {})
        if isinstance(h, dict) and h.get("unverified"):
            unverified.append(k)
    for dom, st in domains.items():
        if isinstance(st, dict) and st.get("unverified"):
            unverified.append(dom)

    for r in reasons:
        score += WEIGHTS.get(r["weight"], 0)
    if free_count < 2:
        pass
    score += WEIGHTS["unverified"] * len(unverified)

    if taken:
        verdict = "TAKEN"
    elif risky:
        verdict = "RISKY"
    else:
        verdict = "CLEAR"
    if not reasons:
        reasons.append(_r("clear", "none", "No mark, site, handle or search hit found", url=None))
    return {"verdict": verdict, "score": score, "reasons": reasons,
            "free_alternatives": free_count, "unverified": unverified}


def _r(kind, weight, text, serial=None, url=None):
    return {"kind": kind, "weight": weight, "text": text, "serial": serial, "url": url}
