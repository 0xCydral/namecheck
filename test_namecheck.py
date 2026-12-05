#!/usr/bin/env python3
"""Unit tests for namecheck's rules and network client boundaries. No live network.

  python3 test_namecheck.py
"""
import json
import socket
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
FIX = HERE / "fixtures"
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

# The code lives in the nclib package next to this test, so each name is imported from the
# module that owns it. `domains` is kept as a module: the DNS test patches getaddrinfo there.
import nclib.domains as domains  # noqa: E402
from nclib.config import KEEP_CLASSES  # noqa: E402
from nclib.domains import rdap_status, resolving_sites, whois_query, whois_read  # noqa: E402
from nclib.httpcache import Cache, Http  # noqa: E402
from nclib.search import exact_software_hit  # noqa: E402
from nclib.sites import classify_page  # noqa: E402
from nclib.util import (classes_of, has_software_word, levenshtein,  # noqa: E402
                        label, registrable_domain, safe_name)
from nclib.uspto import core_words, merge_screens, wordmark_query  # noqa: E402
from nclib.verdict import FREE_ALTERNATIVES, verdict_for  # noqa: E402


def fixture(name):
    return json.loads((FIX / name).read_text())


class TestEditDistance(unittest.TestCase):
    def test_exact_and_one_edit(self):
        self.assertEqual(levenshtein("Kovo", "KOVO"), 0)
        self.assertEqual(levenshtein("Kovo", "Kov"), 1)
        self.assertEqual(levenshtein("Veltrix", "Veltris"), 1)
        self.assertGreater(levenshtein("Gestix", "Gestora"), 1)
        # The distance is only ever compared against 0 and 1; a length gap short-circuits
        # to the sentinel 9 rather than costing a full matrix.
        self.assertEqual(levenshtein("Kovo", "Nekovo"), 9)


class TestClassFilters(unittest.TestCase):
    def test_parses_ic_forms(self):
        self.assertEqual(classes_of(["IC 035", "042", 9]), {"035", "042", "009"})
        self.assertEqual(classes_of("IC 042"), {"042"})
        self.assertEqual(classes_of(None), set())

    def test_keeps_only_the_four_classes(self):
        self.assertEqual(classes_of(["IC 030", "IC 042"]) & KEEP_CLASSES, {"042"})
        self.assertEqual(classes_of(["IC 030"]) & KEEP_CLASSES, set())

    def test_saved_uspto_answer_filters_to_alive_exact_and_near(self):
        data = fixture("uspto-round4.json")
        self.assertIn("Kovo", data)
        for given, payload in data.items():
            for bucket in ("exact", "one_letter"):
                for row in payload[bucket]:
                    self.assertIn(row["dist"], (0, 1), given)
                    self.assertTrue(set(row["classes"]) & KEEP_CLASSES, given)
                    self.assertTrue(row["id"])
            for row in payload["exact"]:
                self.assertEqual(levenshtein(given, row["wordmark"]), 0)


class TestRdapStatus(unittest.TestCase):
    def test_reading_saved_answers(self):
        for row in fixture("rdap-round4.json"):
            http = row.get("http")
            if http == 200:
                self.assertEqual(rdap_status(row), "registered", row["domain"])
            elif http == 404:
                self.assertEqual(rdap_status(row), "free", row["domain"])
            else:
                self.assertEqual(rdap_status(row), "error", row["domain"])

    def test_whois_reply_is_not_decided_by_boilerplate(self):
        registered = ("Domain Name: GOOGLE.IO\r\nRegistrar: MarkMonitor Inc.\r\n"
                      "Creation Date: 2002-10-01T01:00:00Z\r\n\r\n"
                      "Terms of Use: Access to WHOIS information is provided to assist "
                      "persons in determining the availability of a domain name.\r\n")
        self.assertEqual(whois_read(registered), "registered")
        self.assertEqual(whois_read("Domain not found.\r\n"), "free")
        self.assertEqual(whois_read("The queried object does not exist: DOMAIN NOT FOUND"),
                         "free")
        self.assertEqual(whois_read(""), "error")


class TestPageClassifier(unittest.TestCase):
    def test_real_titles_from_round4(self):
        cases = {
            "synapso.com": ("parked", "Domain name for sale", ""),
            "gestix.com": ("software", "Operational ERP for Sales, Stock and Production | Gestix",
                           ""),
            "unifyr.com": ("software",
                           "Partner Ecosystem Management Platform with AI - Unifyr", ""),
            "brixo.com": ("software", "Brixo - AI Spend Visibility & ROI", ""),
            "stackline.com": ("software", "Stackline - Retail Growth Platform", ""),
            "uniflow.com": ("other",
                            "Fundamental Research and Scientific Projects - Uniflow", ""),
            "orbisops.com": ("other",
                             "Orbis Operations | Governed Data Fabric for National Security",
                             ""),
            "trellis.com": ("blocked", "Not Acceptable!", ""),
            "cimaflow.com": ("blocked", "Not Acceptable!", ""),
            "aetherops.com": ("other", "aetherops.com", ""),
        }
        seen = set()
        for row in fixture("titles-round4.json"):
            dom = row["domain"]
            if dom not in cases:
                continue
            want, title, desc = cases[dom]
            got = classify_page(row.get("http"), title, desc, "")
            self.assertEqual(got, want, "%s -> %s" % (dom, got))
            seen.add(dom)
        self.assertGreaterEqual(len(seen), 10)

    def test_all_five_classes_are_reachable(self):
        self.assertEqual(classify_page(0, "", "", ""), "none")
        self.assertEqual(classify_page(200, "Just a moment...", "", ""), "blocked")
        self.assertEqual(classify_page(200, "HugeDomains", "", ""), "parked")
        self.assertEqual(classify_page(200, "Plataforma de facturación", "", ""), "software")
        self.assertEqual(classify_page(200, "A bakery in Caracas", "", ""), "other")
        self.assertEqual(classify_page(200, "", "", "<html>hi</html>"), "parked")


class TestExactSoftwareHit(unittest.TestCase):
    def test_whole_word_only(self):
        hit = lambda t, u, s="": exact_software_hit(
            "Kovo", {"title": t, "url": u, "snippet": s})
        self.assertTrue(hit("Kovo Cloud | Total Practice Efficiency", "https://kovocloud.com/"))
        self.assertFalse(hit("Kovoflow - logistics software", "https://kovoflow.com/"))
        self.assertFalse(hit("Nekovo - platform", "https://nekovo.com/"))
        self.assertFalse(hit("Something else", "https://nekovo.com/"))

    def test_software_word_required(self):
        self.assertFalse(exact_software_hit(
            "Kovo", {"title": "Kovo - a bakery", "url": "https://kovobake.com/", "snippet": ""}))
        self.assertTrue(exact_software_hit(
            "Kovo", {"title": "Kovo", "url": "https://kovo.com/",
                     "snippet": "an ERP for shops"}))
        self.assertTrue(exact_software_hit(
            "Gestix", {"title": "Gestix", "url": "https://gestix.nl/",
                       "snippet": "software de gestión"}))


def mk(name="Kovo", tm=None, domains=None, sites=None, handles=None, apps=None, search=None):
    tm = tm or {"exact": [], "near": [], "unverified": False, "http": 200}
    domains = domains or {}
    return verdict_for(name, tm, domains, sites or {}, handles or {}, apps or {},
                          search or {"results": []})


def free_domains(name, free=2):
    """All six alternatives registered except `free` of them.

    The baseline leaves 2 free, so tests isolate the rule under test instead of tripping
    the "fewer than 2 free alternatives" rule by accident.
    """
    out = {}
    for i, f in enumerate(FREE_ALTERNATIVES):
        out[f.format(n=name.lower())] = {
            "status": "free" if i < free else "registered"}
    return out


def mark(word, cls, dist=0):
    return {"serial": "79453752", "wordmark": word, "owner": "Test Owner",
            "classes": cls, "dist": dist, "url": "https://tsdr.uspto.gov/#caseNumber=79453752"}


class TestVerdict(unittest.TestCase):
    def setUp(self):
        self.base = free_domains("Kovo")

    def test_taken_exact_class_9_or_42(self):
        v = mk(tm={"exact": [mark("KOVO", ["042"])], "near": [], "http": 200},
               domains=dict(self.base))
        self.assertEqual(v["verdict"], "TAKEN")
        self.assertTrue(any("trademark_exact_9_42" == r["weight"] for r in v["reasons"]))

    def test_taken_software_page_on_com(self):
        v = mk(domains=dict(self.base),
               sites={"kovo.com": {"class": "software", "title": "ERP", "final_url": "https://kovo.com/"}})
        self.assertEqual(v["verdict"], "TAKEN")

    def test_taken_software_page_on_another_tld(self):
        v = mk(domains=dict(self.base),
               sites={"kovo.app": {"class": "software", "title": "ERP", "final_url": "https://kovo.app/"}})
        self.assertEqual(v["verdict"], "TAKEN")

    def test_taken_two_search_hits(self):
        hits = [{"title": "Kovo ERP", "url": "https://kovo.com/", "snippet": ""},
                {"title": "Kovo software", "url": "https://kovo.io/", "snippet": ""}]
        v = mk(domains=dict(self.base), search={"results": hits})
        self.assertEqual(v["verdict"], "TAKEN")

    def test_risky_exact_35_only(self):
        v = mk(tm={"exact": [mark("KOVO", ["035"])], "near": [], "http": 200},
               domains=dict(self.base))
        self.assertEqual(v["verdict"], "RISKY")

    def test_risky_near_mark_in_9_or_42(self):
        v = mk(tm={"exact": [], "near": [mark("KOVE", ["009"], 1)], "http": 200},
               domains=dict(self.base))
        self.assertEqual(v["verdict"], "RISKY")

    def test_risky_one_search_hit(self):
        hits = [{"title": "Kovo ERP", "url": "https://kovo.com/", "snippet": ""}]
        v = mk(domains=dict(self.base), search={"results": hits})
        self.assertEqual(v["verdict"], "RISKY")

    def test_risky_other_page_on_com(self):
        v = mk(domains=dict(self.base),
               sites={"kovo.com": {"class": "other", "title": "Bakery", "final_url": "https://kovo.com/"}})
        self.assertEqual(v["verdict"], "RISKY")

    def test_risky_blocked_page_on_com(self):
        v = mk(domains=dict(self.base),
               sites={"kovo.com": {"class": "blocked", "title": "Just a moment...",
                                   "final_url": "https://kovo.com/"}})
        self.assertEqual(v["verdict"], "RISKY")

    def test_risky_github_org(self):
        v = mk(domains=dict(self.base),
               handles={"github": {"exists": True, "login": "Kovo", "type": "Organization",
                                   "url": "https://github.com/Kovo"}})
        self.assertEqual(v["verdict"], "RISKY")

    def test_risky_each_package(self):
        for kind in ("npm", "pypi", "crates"):
            v = mk(domains=dict(self.base), handles={kind: {"exists": True, "url": "u"}})
            self.assertEqual(v["verdict"], "RISKY", kind)

    def test_risky_exact_app(self):
        v = mk(domains=dict(self.base),
               apps={"hits": [{"trackName": "Kovo", "seller": "Kovo Inc", "url": "u"}]})
        self.assertEqual(v["verdict"], "RISKY")

    def test_risky_too_few_free_alternatives(self):
        few = free_domains("Kovo", free=1)
        v = mk(domains=few)
        self.assertEqual(v["verdict"], "RISKY")
        self.assertLess(v["free_alternatives"], 2)

    def test_two_free_alternatives_are_enough(self):
        v = mk(domains=free_domains("Kovo", free=2))
        self.assertEqual(v["verdict"], "CLEAR")
        self.assertEqual(v["free_alternatives"], 2)

    def test_clear_when_nothing_found(self):
        v = mk(domains=dict(self.base))
        self.assertEqual(v["verdict"], "CLEAR")
        self.assertTrue(v["reasons"])

    def test_unverified_lookups_are_counted_and_named(self):
        # The score is a documented sum, so an unverified answer costs 2 each and never
        # reads as "nothing found": it is listed by the register that could not answer.
        v = mk(tm={"exact": [], "near": [], "unverified": True, "http": 429},
               domains=dict(self.base))
        self.assertEqual(v["verdict"], "CLEAR")
        self.assertEqual(v["unverified"], ["USPTO (HTTP 429)"])
        self.assertEqual(v["score"], 2)
        self.assertEqual([r["weight"] for r in v["reasons"]], ["none"])


class TestHostileInput(unittest.TestCase):
    def test_rejects_names_that_are_not_labels(self):
        for bad in ["", "a", "Kovo; rm -rf /", "kovo.com", "-Kovo", " Kovo", "Kovo ",
                    "Kovo  Co", "Kovo\tCo", "K" * 40, "Kovo$(id)", "../etc/passwd",
                    "Kovo\nVeltrix", "A B C D E F G H I J K L M N O P Q R S T U"]:
            self.assertFalse(safe_name(bad), repr(bad))
        for good in ["Kovo", "Gestix", "Zzzqxvq", "Nexora", "A1", "X-y", "K" * 31,
                     "AC Software", "Kovo Co"]:
            self.assertTrue(safe_name(good), repr(good))

    def test_a_name_with_spaces_probes_its_joined_label(self):
        self.assertEqual(label("AC Software"), "ACSoftware")
        self.assertEqual(label("Kovo"), "Kovo")
        doms = [d for d, _ in domains.domain_list("AC Software")]
        self.assertIn("acsoftware.com", doms)
        self.assertIn("getacsoftware.com", doms)
        self.assertFalse([d for d in doms if " " in d], doms)

    def test_a_name_with_spaces_searches_marks_as_a_phrase(self):
        self.assertEqual(wordmark_query("Kovo"), "WD:KOVO~1")
        self.assertEqual(wordmark_query("AC Software"), 'WD:"AC SOFTWARE"')

    def test_core_words_drop_generic_words(self):
        self.assertEqual(core_words("Handful Software"), "Handful")
        self.assertEqual(core_words("Pilot Light Labs"), "Pilot Light")
        self.assertEqual(core_words("Square Deal Software"), "Square Deal")
        self.assertEqual(core_words("Kovo"), "Kovo")
        self.assertEqual(core_words("Software Labs"), "Software Labs")

    def test_a_mark_on_the_core_word_reaches_the_phrase(self):
        phrase = {"query": 'WD:"HANDFUL SOFTWARE"', "http": 200, "total": 0,
                  "exact": [], "near": [], "unverified": False}
        core = {"query": "WD:HANDFUL~1", "http": 200, "total": 2,
                "exact": [{"serial": "1", "wordmark": "HANDFUL"}],
                "near": [{"serial": "2", "wordmark": "HANDEFUL"}], "unverified": False}
        m = merge_screens(phrase, core)
        self.assertEqual([x["serial"] for x in m["exact"]], ["1"])
        self.assertEqual([x["serial"] for x in m["near"]], ["2"])
        self.assertIn("HANDFUL~1", m["query"])
        self.assertEqual(merge_screens(phrase, dict(core, unverified=True))["unverified"],
                         True)

    def test_a_name_with_spaces_offers_joined_alternatives(self):
        v = mk(name="AC Software", domains=free_domains("ACSoftware", free=2))
        self.assertEqual(v["free_alternatives"], 2)
        self.assertEqual(v["verdict"], "CLEAR")

    def test_registrable_domain(self):
        self.assertEqual(registrable_domain("https://www.kovo.com/about"), "kovo.com")
        self.assertEqual(registrable_domain("https://modulyx.nl/"), "modulyx.nl")
        self.assertEqual(registrable_domain("https://kovo.co.uk/"), "kovo.co.uk")


class TestSoftwareWords(unittest.TestCase):
    def test_a_domain_echo_or_scaffold_text_is_not_a_trade(self):
        for text in ["fluvia.app", "nexari.ai", "Fluxora Generated by create next app",
                     "ordexa.ai"]:
            self.assertFalse(has_software_word(text), text)
        for text in ["Unified Commerce System", "Operational ERP for Sales",
                     "Costco for your API spend", "nexelo.ai — AI-powered obsługa klienta"]:
            self.assertTrue(has_software_word(text), text)


class TestResolvingSites(unittest.TestCase):
    def test_only_endings_that_resolve_are_read(self):
        def fake(host, port):
            if host not in ("oviro.vn", "oviro.nl"):
                raise OSError("no such host")
            return [object()]

        real = domains.socket.getaddrinfo
        domains.socket.getaddrinfo = fake
        try:
            self.assertEqual(resolving_sites("Oviro"), ["oviro.nl", "oviro.vn"])
        finally:
            domains.socket.getaddrinfo = real


class TestNetworkClients(unittest.TestCase):
    def test_http_identifies_the_tool_and_applies_the_default_timeout(self):
        seen = {}

        def fake_request(req, ctx, res, limit):
            seen["user_agent"] = req.get_header("User-agent")
            seen["limit"] = limit
            res.update({"http": 200, "body": ""})
            return res

        with tempfile.TemporaryDirectory() as root:
            client = Http(Cache(root, enabled=False))
            with mock.patch.object(client, "_request", side_effect=fake_request):
                result = client.fetch("https://example.com/", no_cache=True)
        self.assertEqual(result["http"], 200)
        self.assertEqual(seen["user_agent"], "namecheck/1.0.0")
        self.assertEqual(seen["limit"], 20)

    def test_whois_has_a_whole_query_deadline(self):
        class SlowSocket:
            def settimeout(self, timeout):
                pass

            def sendall(self, data):
                pass

            def recv(self, size):
                raise AssertionError("WHOIS read started after the deadline")

            def close(self):
                pass

        with mock.patch("nclib.domains.socket.create_connection", return_value=SlowSocket()):
            with self.assertRaises(socket.timeout):
                whois_query("whois.example", "example.com", timeout=0)


try:
    from rich.console import Console
    from nclib.tui import render_rich
except ImportError:  # the plain report covers this case; there is nothing to skip-test
    Console = None


def _row(name, verdict, score, reasons, **extra):
    row = {"name": name, "verdict": verdict, "score": score, "free_alternatives": 5,
           "reasons": [{"kind": k, "weight": "x", "text": t, "serial": None, "url": u}
                       for k, t, u in reasons],
           "domains": {}, "sites": {}, "handles": {}, "apps": {}, "uspto": {},
           "search": {"results": []}, "unverified": []}
    row.update(extra)
    return row


RICH_ROWS = [
    _row("Stripe", "TAKEN", 180, [("taken", "stripe.com is a software site: Stripe", None)],
         sites={"stripe.com": {"class": "software", "title": "Stripe"}}),
    _row("Lumen", "RISKY", 55, [("risky", "GitHub Organization/lumen exists",
                                 "https://github.com/lumen")],
         domains={"lumen.app": {"status": "free"}, "lumen.dev": {"status": "registered"}},
         sites={"lumen.dev": {"class": "parked", "title": "For sale"}},
         search={"results": [{"title": "Lumen hit", "url": "https://example.com/lumen"}]},
         unverified=["itunes"]),
    _row("Veltrio", "CLEAR", 0, [("clear", "No mark, site, handle or search hit found", None)],
         domains={"veltrio.com": {"status": "free"}}),
]


if Console is not None:
    class TestRichUi(unittest.TestCase):
        def render(self, width):
            console = Console(record=True, width=width, force_terminal=True)
            render_rich(RICH_ROWS, {"com": {"ok": True}, "io-whois": {"ok": False}}, console)
            return console.export_text()

        def test_every_verdict_and_the_taken_reason_show(self):
            out = self.render(100)
            for word in ("TAKEN", "RISKY", "CLEAR", "stripe.com is a software site"):
                self.assertIn(word, out)
            self.assertIn("io-whois FAIL", out)

        def test_links_unverified_and_disclaimer_keep_their_text(self):
            out = self.render(100)
            self.assertIn("tmdn.org/tmview", out)
            self.assertIn("branddb.wipo.int", out)
            self.assertIn("veltrio.com", out)
            self.assertIn("itunes", out)
            self.assertIn("Use the manual links, then a lawyer", out.replace("\n", " "))

        def test_it_still_renders_at_80_columns(self):
            out = self.render(80)
            self.assertIn("Veltrio", out)
            self.assertTrue(all(len(line) <= 80 for line in out.splitlines()))


def run():
    """Run every test, print one `ok`/`FAIL` line per case, and fail on a skipped case.

    verify.sh counts the `ok` lines, so a case that unittest would quietly mark skipped must
    never pass for a case that ran: a skipped class is a failure here.
    """
    import io
    import inspect
    classes = sorted((n, v) for n, v in list(globals().items())
                     if n.startswith("Test") and inspect.isclass(v)
                     and issubclass(v, unittest.TestCase))
    suite = unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromTestCase(c)
                               for _, c in classes)
    stream = io.StringIO()
    result = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)
    skipped = [str(test) for test, _ in result.skipped]
    if skipped:
        stream.write("FAILED (skipped cases are not passing cases)\n")
        for name in skipped:
            stream.write("SKIPPED %s\n" % name)
    sys.stdout.write(stream.getvalue())
    return 0 if result.wasSuccessful() and not skipped else 1


if __name__ == "__main__":
    sys.exit(run())
