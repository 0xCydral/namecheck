"""One name: every lookup, in parallel, and the row the report renders."""
from concurrent.futures import ThreadPoolExecutor

from .domains import domain_list, resolving_sites
from .handles import github_lookup, itunes_lookup, package_lookup
from .util import label
from .verdict import verdict_for


def check_name(name, ctx):
    # Trademarks, App Store and web search take the name as written; domains and handles
    # take its joined label.
    lab = label(name)
    n = lab.lower()
    tm = ctx["tm"].screen_all(name)
    dlist = domain_list(name)
    domains = {}

    def one(dt):
        dom, tld = dt
        return dom, ctx["domains"].lookup(dom, tld)

    with ThreadPoolExecutor(max_workers=min(ctx["jobs"], len(dlist) * 2)) as pool:
        for dom, st in pool.map(one, dlist):
            domains[dom] = st

    # One failed registry answer makes every answer from it unverified.
    for tld, ctl in (ctx.get("controls") or {}).items():
        if ctl.get("ok"):
            continue
        for dom, st in domains.items():
            if st.get("tld") == tld and st.get("status") != "registered":
                st["status"] = "unverified"
    sites = {}
    registered = [d for d, s in domains.items() if s.get("status") == "registered"]
    registered += resolving_sites(name)
    if registered:
        # Sites are independent hosts, so they read in parallel: done serially, one dead
        # host per name held every other name's slot.
        with ThreadPoolExecutor(max_workers=min(8, len(registered))) as pool:
            for dom, info in zip(registered, pool.map(ctx["sites"].read, registered)):
                sites[dom] = info

    handles = {}
    apps = {}
    jobs = {
        "github": lambda: github_lookup(lab, ctx["http"]),
        "npm": lambda: package_lookup("npm", n, ctx["http"]),
        "pypi": lambda: package_lookup("pypi", n, ctx["http"]),
        "crates": lambda: package_lookup("crates", n, ctx["http"]),
        "itunes": lambda: itunes_lookup(name, ctx["http"]),
    }
    with ThreadPoolExecutor(max_workers=len(jobs)) as pool:
        futs = {k: pool.submit(v) for k, v in jobs.items()}
        for k, f in futs.items():
            try:
                val = f.result()
            except Exception as e:
                val = {"unverified": True, "error": str(e)[:120]}
            if k == "itunes":
                apps = val
            else:
                handles[k] = val

    search = ctx["search"].run(name) if ctx.get("do_search") else {
        "query": '"%s" software' % name, "results": [], "unverified": False,
        "skipped": True}
    if not ctx.get("do_search"):
        search["skipped"] = True

    v = verdict_for(name, tm, domains, sites, handles, apps, search)
    return {
        "name": name,
        "verdict": v["verdict"],
        "score": v["score"],
        "reasons": v["reasons"],
        "free_alternatives": v["free_alternatives"],
        "uspto": {k: tm.get(k) for k in ("query", "http", "total", "exact", "near",
                                         "unverified")},
        "domains": {d: {k: s.get(k) for k in ("tld", "status", "http")}
                    for d, s in domains.items()},
        "sites": sites,
        "handles": handles,
        "apps": apps,
        "search": search,
        "unverified": v["unverified"],
    }
