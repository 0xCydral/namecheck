"""Domain candidates, RDAP and WHOIS, and the DNS probe for endings with no registry here.

`resolving_sites` is the only function in namecheck that calls `socket.getaddrinfo`, so a
test that fakes DNS patches `nclib.domains.socket.getaddrinfo`.
"""
import re
import socket
import time
from concurrent.futures import ThreadPoolExecutor

from . import config
from .util import label


def rdap_status(res):
    """'registered' | 'free' | 'error' from one RDAP answer."""
    if res["http"] == 200:
        return "registered"
    if res["http"] == 404:
        return "free"
    return "error"


WHOIS_FREE_STRONG = [
    "domain not found", "no object found", "object does not exist", "no entries found",
    "no match for", "not found in database", "the queried object does not exist",
    "status: available", "is available for registration", "no data found",
]
WHOIS_REGISTERED = ["domain name:", "registrar:", "creation date", "registry domain id"]


def whois_read(text):
    """'registered' | 'free' | 'error' from a WHOIS reply's text.

    Boilerplate decides nothing: a registered .io/.co reply ends with a Terms of Use block
    that contains "available", so evidence of a registration is checked before any weak
    "is free" phrasing, and only a strong not-found sentence means unregistered.
    """
    low = (text or "").lower()
    if any(m in low for m in WHOIS_FREE_STRONG):
        return "free"
    if any(m in low for m in WHOIS_REGISTERED):
        return "registered"
    if re.search(r"(domain|object)[^\n]{0,40}(is free|not registered)", low):
        return "free"
    return "error"


def whois_query(server, q, timeout=12):
    """Query WHOIS under one deadline covering connect, send and every read."""
    deadline = time.monotonic() + timeout
    s = socket.create_connection((server, 43), timeout=timeout)
    try:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise socket.timeout("WHOIS deadline exceeded")
        s.settimeout(remaining)
        s.sendall((q + chr(13) + chr(10)).encode())
        buf = b""
        while len(buf) < config.MAX_BODY:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise socket.timeout("WHOIS deadline exceeded")
            s.settimeout(remaining)
            chunk = s.recv(min(4096, config.MAX_BODY - len(buf)))
            if not chunk:
                break
            buf += chunk
        return buf.decode("utf-8", "replace")
    finally:
        s.close()


def domain_list(name):
    """The domains worth probing for a name, cheapest registry first."""
    n = label(name).lower()
    out = [(f.format(n=n), "com") for f in config.COM_PREFIXES]
    for tld in ("app", "dev", "ai"):
        out.append((f"{n}.{tld}", tld))
    for tld in ("io", "co"):
        out.append((f"{n}.{tld}", tld))
    return out


# Endings with no registry lookup here. A company on one of them (oviro.vn, modulyx.nl) is
# invisible to the .com checks, and web search is often refused, so a name that resolves in DNS
# gets its home page read like any registered domain.
EXTRA_SITE_TLDS = ("net", "org", "tech", "cloud", "software", "so", "nl", "de", "es", "fr", "it",
                   "co.uk", "com.br", "com.co", "com.ve", "com.mx", "mx", "in", "id", "vn")


def resolving_sites(name):
    """NAME.<ending> hosts that resolve in DNS, for the endings in EXTRA_SITE_TLDS."""
    def resolves(dom):
        try:
            socket.getaddrinfo(dom, 443)
            return True
        except OSError:
            return False

    doms = ["%s.%s" % (label(name).lower(), t) for t in EXTRA_SITE_TLDS]
    with ThreadPoolExecutor(max_workers=len(doms)) as pool:
        return [d for d, ok in zip(doms, pool.map(resolves, doms)) if ok]


class Domains:
    def __init__(self, http):
        self.http = http

    def rdap(self, domain, tld):
        base = config.RDAP_BASES.get(tld, config.RDAP_BASES["com"])
        res = self.http.fetch(base + "domain/" + domain, timeout=20,
                              headers={"Accept": "application/rdap+json,application/json"})
        status = rdap_status(res)
        if status == "error":
            # A TLS failure on RDAP is a transport fact, not an answer.
            return {"domain": domain, "tld": tld, "status": "error", "http": res["http"],
                    "error": res.get("error"), "tls_error": res.get("tls_error")}
        return {"domain": domain, "tld": tld, "status": status, "http": res["http"]}

    def whois(self, domain, tld):
        server = config.WHOIS_REGISTRY.get(tld, "")
        try:
            text = whois_query(server, domain)
        except Exception as e:
            return {"domain": domain, "tld": tld, "status": "error", "error": str(e)[:120]}
        status = whois_read(text)
        return {"domain": domain, "tld": tld, "status": status}

    def lookup(self, domain, tld):
        if tld in config.WHOIS_REGISTRY:
            return self.whois(domain, tld)
        return self.rdap(domain, tld)

    # --- controls, one per registry
    def controls(self):
        checks = {}
        for tld in ("com", "app", "dev", "ai"):
            base = config.RDAP_BASES[tld]
            reg = self.http.fetch(base + "domain/google." + tld, timeout=20,
                                  headers={"Accept": "application/rdap+json,application/json"})
            nul = self.http.fetch(base + "domain/zzzqxvqnotaname." + tld, timeout=20,
                                  headers={"Accept": "application/rdap+json,application/json"})
            ok = rdap_status(reg) == "registered" and rdap_status(nul) == "free"
            checks[tld] = {"registered_control": rdap_status(reg),
                           "free_control": rdap_status(nul), "ok": ok}
        for tld in ("io", "co"):
            server = config.WHOIS_REGISTRY[tld]
            try:
                r = whois_read(whois_query(server, "google." + tld))
                f = whois_read(whois_query(server, "zzzqxvqnotaname." + tld))
                ok = r == "registered" and f == "free"
            except Exception as e:
                r, f, ok = "error", "error", False
                checks.setdefault("errors", {})[tld] = str(e)[:80]
            checks[tld + "-whois"] = {"registered_control": r, "free_control": f, "ok": ok}
        return checks
