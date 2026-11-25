"""The live controls and the command line."""
import argparse
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from .check import check_name
from .domains import Domains
from .handles import github_lookup, itunes_lookup, package_lookup
from .httpcache import Cache, Http
from .report import json_doc, render, render_md, write_text
from .search import Search
from .sites import Sites
from .uspto import Trademarks
from .util import safe_name


def selftest(http):
    ok = True

    def line(label, good, detail=""):
        nonlocal ok
        ok = ok and good
        print("%-4s %-46s %s" % ("ok" if good else "FAIL", label, detail))

    tm = Trademarks(http)
    rows, total, st = tm.hits("WD:RUBRIK AND LD:true")
    line("uspto RUBRIK returns hits", st == 200 and bool(rows) and (total or 0) > 0,
         "http %s total %s" % (st, total))
    rows2, total2, st2 = tm.hits("WD:ZZZXQVQZZ")
    line("uspto nonsense returns 0", st2 == 200 and (total2 or 0) == 0,
         "http %s total %s" % (st2, total2))
    dom = Domains(http)
    for k, v in sorted(dom.controls().items()):
        if k == "errors":
            continue
        line("registry %s controls" % k, bool(v.get("ok")),
             "reg=%s free=%s" % (v.get("registered_control"), v.get("free_control")))
    g = github_lookup("github", http)
    line("github organization exists", bool(g.get("exists")),
         "http %s via %s" % (g.get("http"), g.get("via")))
    g2 = github_lookup("zzzqxvqnotaname", http)
    line("github nonsense absent", g2.get("exists") is False, "http %s" % g2.get("http"))
    n1 = package_lookup("npm", "react", http)
    line("npm react exists", bool(n1.get("exists")), "http %s" % n1.get("http"))
    n2 = package_lookup("npm", "zzzqxvqnotaname", http)
    line("npm nonsense absent", n2.get("exists") is False, "http %s" % n2.get("http"))
    p1 = package_lookup("pypi", "requests", http)
    line("pypi requests exists", bool(p1.get("exists")), "http %s" % p1.get("http"))
    p2 = package_lookup("pypi", "zzzqxvqnotaname", http)
    line("pypi nonsense absent", p2.get("exists") is False, "http %s" % p2.get("http"))
    a = itunes_lookup("WhatsApp", http)
    line("itunes whatsapp has an app", bool(a.get("hits")), "%d hits" % len(a.get("hits") or []))
    # A control's FAIL line names a real change, never a refused answer: when the hosts
    # refuse this address every control fails for one cause, and verify.sh says so in one
    # line instead of reading it as many broken registries.
    if not ok:
        hints = [("%s=%s" % (k, v.get("registered_control")))
                 for k, v in sorted(dom.controls().items())
                 if k != "errors" and v.get("registered_control") == "error"]
        if len(hints) >= 3:
            print("--   the live hosts refused this address (%s); re-run, or run "
                  "verify.sh --offline" % ", ".join(hints[:3]))
    print("RESULT pass" if ok else "RESULT fail")
    return 0 if ok else 1


def build_ctx(args):
    cache = Cache(os.environ.get("NAMECHECK_CACHE", "~/.cache/namecheck"),
                  enabled=not args.no_cache)
    http = Http(cache, per_host=4)
    return {"http": http, "cache": cache, "tm": Trademarks(http), "domains": Domains(http),
            "sites": Sites(http), "search": Search(http), "jobs": args.jobs,
            "do_search": not args.no_search, "controls": {}}


def main(argv=None):
    ap = argparse.ArgumentParser(add_help=True, description="gather name facts, no model")
    ap.add_argument("names", nargs="*")
    ap.add_argument("--file")
    ap.add_argument("--json")
    ap.add_argument("--md")
    ap.add_argument("--jobs", type=int, default=16)
    ap.add_argument("--no-cache", action="store_true")
    ap.add_argument("--no-search", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)
    if args.selftest:
        return selftest(build_ctx(args)["http"])
    raw = list(args.names)
    if args.file:
        if args.file == "-":
            raw += sys.stdin.read().split()
        else:
            raw += Path(args.file).read_text().split()
    names, seen = [], set()
    for r in raw:
        if not safe_name(r):
            print("namecheck: skipping %r (need [A-Za-z][A-Za-z0-9-]{1,30})" % r,
                  file=sys.stderr)
            continue
        if r.lower() in seen:
            continue
        seen.add(r.lower())
        names.append(r)
    if not names:
        print("namecheck: no usable names", file=sys.stderr)
        return 2
    ctx = build_ctx(args)
    t0 = time.time()
    print("namecheck: %d names, controls running" % len(names), file=sys.stderr)
    ctx["controls"] = ctx["domains"].controls()
    t1 = time.time()
    print("namecheck: controls %.1fs" % (t1 - t0), file=sys.stderr)
    rows = []
    with ThreadPoolExecutor(max_workers=max(1, min(args.jobs, len(names)))) as pool:
        futs = {pool.submit(check_name, n, ctx): n for n in names}
        done = 0
        for f in as_completed(futs):
            try:
                rows.append(f.result())
            except Exception as e:
                print("namecheck: %s failed: %s" % (futs[f], e), file=sys.stderr)
            done += 1
            print("namecheck: %d/%d done (%s)" % (done, len(names), futs[f]),
                  file=sys.stderr)
    print("namecheck: %d names in %.1fs" % (len(names), time.time() - t0), file=sys.stderr)
    render(rows, ctx["controls"])
    if args.md:
        write_text(args.md, render_md(rows, ctx["controls"]))
    if args.json:
        write_text(args.json, json_doc(rows, ctx["controls"]))
    return 0
