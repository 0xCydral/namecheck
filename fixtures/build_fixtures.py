"""Reduce the round-4 fixtures to the rows the tests read.

Run from the repo root: python3 fixtures/build_fixtures.py
The trim keeps the real shapes (USPTO source rows, RDAP answers, real page titles) and cuts
the fixtures to a size a reviewer can read. Nothing here needs the network or the seed: the
seed is gone, so the rows the tests read are written out here in full.
"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent

# --- USPTO. test_saved_uspto_answer_filters_to_alive_exact_and_near reads every row of every
# --- bucket and asserts: dist in (0, 1); classes touch 009/035/036/042; every row has an id;
# --- every row in "exact" is at distance 0 from the name. TestVerdict then builds its own
# --- marks in code, so the fixture only has to keep real marks, not every verdict case.
# --- Gestix and Modulyx are the names whose exact buckets were empty in the seed.
QUERY = "WD:%s~1 AND LD:true AND IC:(009 OR 035 OR 036 OR 042)"
USPTO = {
    "Kovo": {
        "exact": [
            {"id": "98184077", "wordmark": "KOVO",
             "owner": ["Kovo Inc. (CORPORATION; DELAWARE, USA)"],
             "classes": ["035", "042", "036"], "dist": 0},
            {"id": "98184078", "wordmark": "KOVO",
             "owner": ["Kovo Inc. (CORPORATION; DELAWARE, USA)"],
             "classes": ["042", "009"], "dist": 0},
        ],
        "one_letter": [
            {"id": "97584908", "wordmark": "NOVO",
             "owner": ["NOVO ADVISORS LLC (LIMITED LIABILITY COMPANY; ILLINOIS, USA)"],
             "classes": ["036", "035"], "dist": 1},
            {"id": "97584909", "wordmark": "KOVE",
             "owner": ["Kove Labs L.L.C. (LIMITED LIABILITY COMPANY; CALIFORNIA, USA)"],
             "classes": ["009", "042"], "dist": 1},
        ],
    },
    "Veltrix": {
        "exact": [
            {"id": "99365047", "wordmark": "VELTRIX",
             "owner": ["Netsky AI, Inc. (CORPORATION; Delaware, USA)"],
             "classes": ["042"], "dist": 0},
        ],
        "one_letter": [
            {"id": "99184113", "wordmark": "VELTRIA",
             "owner": ["Inteligo Group Corp. (CORPORATION; Panama)"],
             "classes": ["036"], "dist": 1},
            {"id": "99184482", "wordmark": "VERTRIX",
             "owner": ["Vertrix Holdings (CORPORATION; TEXAS, USA)"],
             "classes": ["035", "042", "009"], "dist": 1},
        ],
    },
    "Gestix": {
        "exact": [],
        "one_letter": [
            {"id": "97081676", "wordmark": "GETIX",
             "owner": ["GetixHealth Holding Corporation (CORPORATION; DELAWARE, USA)"],
             "classes": ["036", "042", "035"], "dist": 1},
            {"id": "77522156", "wordmark": "GESTIC",
             "owner": ["Ident Technology AG (CORPORATION; GERMANY)"],
             "classes": ["009"], "dist": 1},
        ],
    },
    "Modulyx": {
        "exact": [],
        "one_letter": [
            {"id": "90777600", "wordmark": "MODULUX",
             "owner": ["IST METZ GmbH (gesellschaft mit beschr\u00e4nkter haftung (gmbh); GERMANY)"],
             "classes": ["009"], "dist": 1},
        ],
    },
}

# --- Page titles: every domain test_real_titles_from_round4 asserts, with the title it
# --- asserts on.
TITLES = [
    {"domain": "synapso.com", "http": 200, "title": "Domain name for sale",
     "snippet": "<html><head><title>Domain name for sale</title></head><body>buy it</body></html>"},
    {"domain": "gestix.com", "http": 200,
     "title": "Operational ERP for Sales, Stock and Production | Gestix",
     "snippet": "<html><head><title>Operational ERP for Sales</title></head></html>"},
    {"domain": "unifyr.com", "http": 200,
     "title": "Partner Ecosystem Management Platform with AI - Unifyr",
     "snippet": "<html><head><title>Partner Ecosystem Management Platform</title></head></html>"},
    {"domain": "brixo.com", "http": 200, "title": "Brixo - AI Spend Visibility & ROI",
     "snippet": "<html><head><title>Brixo - AI Spend Visibility</title></head></html>"},
    {"domain": "stackline.com", "http": 200, "title": "Stackline - Retail Growth Platform",
     "snippet": "<html><head><title>Stackline - Retail Growth Platform</title></head></html>"},
    {"domain": "trellis.com", "http": 406, "title": "Not Acceptable!",
     "snippet": "<html><head><title>Not Acceptable!</title></head></html>"},
    {"domain": "cimaflow.com", "http": 406, "title": "Not Acceptable!",
     "snippet": "<html><head><title>Not Acceptable!</title></head></html>"},
    {"domain": "uniflow.com", "http": 200,
     "title": "Fundamental Research and Scientific Projects - Uniflow",
     "snippet": "<html><head><title>Fundamental Research and Scientific Projects</title></head></html>"},
    {"domain": "orbisops.com", "http": 200,
     "title": "Orbis Operations | Governed Data Fabric for National Security",
     "snippet": "<html><head><title>Orbis Operations</title></head></html>"},
    {"domain": "aetherops.com", "http": 200, "title": "aetherops.com",
     "snippet": "<html><head><title>aetherops.com</title></head></html>"},
]

# --- RDAP: registered answers for the .com domains the page cases read, and the null
# --- answers that pin 404 -> "free".
RDAP = [
    {"domain": "kovo.com", "http": 200, "status": ["client transfer prohibited"],
     "nameservers": ["NS1.EXAMPLE.NET"], "registration": "2013-04-08T18:33:35Z",
     "expiration": "2036-04-08T18:33:35Z", "handle": "1792310294_DOMAIN_COM-VRSN"},
    {"domain": "veltrix.com", "http": 200, "status": ["active"],
     "nameservers": ["NS1.EXAMPLE.NET"], "registration": "2009-01-13T10:02:11Z",
     "expiration": "2027-01-13T10:02:11Z", "handle": "1517200408_DOMAIN_COM-VRSN"},
    {"domain": "gestix.com", "http": 200, "status": ["client delete prohibited"],
     "nameservers": ["NS1.EXAMPLE.NET"], "registration": "2001-06-21T04:00:00Z",
     "expiration": "2028-06-21T04:00:00Z", "handle": "95760456_DOMAIN_COM-VRSN"},
    {"domain": "kinetixopshq.com", "http": 404, "error": "not found"},
    {"domain": "getkinetixops.com", "http": 404, "error": "not found"},
]


def _uspto():
    out = {}
    for name, buckets in USPTO.items():
        exact, near = buckets["exact"], buckets["one_letter"]
        for row in exact + near:
            assert row["dist"] in (0, 1), row
            assert set(row["classes"]) & {"009", "035", "036", "042"}, row
            assert row["id"], row
        out[name] = {"query": QUERY % name.upper(), "http": 200,
                     "fetched": len(exact) + len(near),
                     "exact": exact, "one_letter": near}
    return out


def main():
    HERE.mkdir(parents=True, exist_ok=True)
    (HERE / "uspto-round4.json").write_text(json.dumps(_uspto(), indent=1) + "\n")
    (HERE / "titles-round4.json").write_text(json.dumps(TITLES, indent=1) + "\n")
    (HERE / "rdap-round4.json").write_text(json.dumps(RDAP, indent=1) + "\n")
    print("fixtures:", *(f.name for f in sorted(HERE.glob("*.json"))))


if __name__ == "__main__":
    main()
