"""Report rendering: the plain table, the Markdown file and the JSON document."""
import json
import sys
import urllib.parse
from pathlib import Path

from .util import now_iso

MANUAL = {
    "TMview": "https://www.tmdn.org/tmview/#/tmview/results?page=1&pageSize=30&criteria=C&basicSearch={n}",
    "WIPO Global Brand Database": "https://branddb.wipo.int/en/similarname?sort=score%20desc&start=0&searchType=business&q={n}",
}


def manual_links(name):
    q = urllib.parse.quote(name)
    return {k: v.format(n=q) for k, v in MANUAL.items()}


def top_reason(row):
    for want in ("taken", "risky"):
        for r in row["reasons"]:
            if r["kind"] == want:
                return r["text"]
    return row["reasons"][0]["text"] if row["reasons"] else ""


def render(rows, controls, out=sys.stdout):
    order = {"CLEAR": 0, "RISKY": 1, "TAKEN": 2}
    rows = sorted(rows, key=lambda r: (order.get(r["verdict"], 3), r["score"], r["name"]))
    p = lambda s="": print(s, file=out)
    p("namecheck %s   controls: %s" % (
        now_iso(), " ".join("%s=%s" % (k, "ok" if v.get("ok") else "FAIL")
                            for k, v in (controls or {}).items()) or "-"))
    p()
    w = max([len(r["name"]) for r in rows] + [6])
    p("%-*s  %-6s  %6s  %-14s  %5s  %s" % (w, "NAME", "VERDICT", "SCORE", "NAME.COM",
                                            "FREE", "TOP REASON"))
    p("-" * (w + 8 + 8 + 16 + 7 + 40))
    for r in rows:
        com = (r["sites"].get(r["name"].lower() + ".com") or {}).get("class", "none")
        if (r["domains"].get(r["name"].lower() + ".com") or {}).get("status") == "free":
            com = "free"
        p("%-*s  %-6s  %6d  %-14s  %5d  %s" % (w, r["name"], r["verdict"], r["score"],
                                               com, r["free_alternatives"],
                                               top_reason(r)[:70]))
    p()
    for r in rows:
        if r["verdict"] == "TAKEN":
            continue
        n = r["name"].lower()
        p("== %s: %s (score %d)" % (r["name"], r["verdict"], r["score"]))
        for x in r["reasons"]:
            p("   - %s%s" % (x["text"], (" [%s]" % x["url"]) if x.get("url") else ""))
        alt = [d for d, s in r["domains"].items() if s.get("status") == "free"]
        p("   free domains: %s" % (", ".join(sorted(alt)) or "none"))
        for d, s in sorted(r["domains"].items()):
            if s.get("status") == "registered":
                site = r["sites"].get(d) or {}
                p("   taken: %-18s %-9s %s" % (d, site.get("class", "?"),
                                               (site.get("title") or "")[:52]))
        hits = (r["search"] or {}).get("results") or []
        for h in hits[:3]:
            p("   search: %s  %s" % (h["title"][:58], h["url"][:70]))
        for k, u in manual_links(r["name"]).items():
            p("   manual: %s %s" % (k, u))
        p()
    p("== unverified")
    any_unv = False
    for r in rows:
        if r["unverified"]:
            any_unv = True
            p("   %-12s %s" % (r["name"], ", ".join(r["unverified"])))
    if not any_unv:
        p("   none")
    p()
    p("A CLEAR verdict means no check here found anything. Registers not scraped: TMview,")
    p("WIPO, EUIPO and every national office; a search engine can miss a company. Use the")
    p("manual links, then a lawyer, before committing to a name.")


def render_md(rows, controls):
    order = {"CLEAR": 0, "RISKY": 1, "TAKEN": 2}
    rows = sorted(rows, key=lambda r: (order.get(r["verdict"], 3), r["score"], r["name"]))
    L = ["# Name check %s" % now_iso(), "", "| Name | Verdict | Score | NAME.com | Free alt | Top reason |",
         "|---|---|---|---|---|---|"]
    for r in rows:
        n = r["name"].lower()
        com = (r["sites"].get(n + ".com") or {}).get("class", "-")
        if (r["domains"].get(n + ".com") or {}).get("status") == "free":
            com = "free"
        L.append("| %s | %s | %d | %s | %d | %s |" % (r["name"], r["verdict"], r["score"],
                                                      com, r["free_alternatives"],
                                                      top_reason(r).replace("|", "\\|")[:90]))
    L.append("")
    for r in rows:
        if r["verdict"] == "TAKEN":
            continue
        L += ["## %s: %s (score %d)" % (r["name"], r["verdict"], r["score"]), ""]
        for x in r["reasons"]:
            L.append("- %s%s" % (x["text"], (" — <%s>" % x["url"]) if x.get("url") else ""))
        alt = sorted(d for d, s in r["domains"].items() if s.get("status") == "free")
        L.append("- free domains: %s" % (", ".join(alt) or "none"))
        for d, s in sorted(r["domains"].items()):
            if s.get("status") == "registered":
                site = r["sites"].get(d) or {}
                L.append("  - taken: `%s` %s — %s" % (d, site.get("class", "?"),
                                                     (site.get("title") or "")[:80]))
        for h in ((r["search"] or {}).get("results") or [])[:3]:
            L.append("  - search: [%s](%s)" % (h["title"][:60], h["url"]))
        for k, u in manual_links(r["name"]).items():
            L.append("  - manual: [%s](%s)" % (k, u))
        L.append("")
    L += ["## Unverified", ""]
    unv = [r for r in rows if r["unverified"]]
    L += ["- %s: %s" % (r["name"], ", ".join(r["unverified"])) for r in unv] or ["- none"]
    L += ["", "A CLEAR verdict means no check here found anything. Registers not scraped: "
          "TMview, WIPO, EUIPO, national offices; search engines miss companies. Use the "
          "manual links, then a lawyer."]
    return "\n".join(L) + "\n"


def json_doc(rows, controls):
    """The --json document: the same keys and order as before the split."""
    doc = {"generated": now_iso(),
           "controls": {k: v for k, v in controls.items()},
           "names": {}}
    for r in rows:
        doc["names"][r["name"]] = {
            "verdict": r["verdict"], "score": r["score"],
            "reasons": r["reasons"], "uspto": r["uspto"], "domains": r["domains"],
            "sites": r["sites"], "handles": r["handles"], "apps": r["apps"],
            "search": r["search"], "unverified": r["unverified"],
            "free_alternatives": r["free_alternatives"],
            "manual": manual_links(r["name"]),
        }
    return json.dumps(doc, indent=1)


def write_text(path, text):
    Path(path).write_text(text)
