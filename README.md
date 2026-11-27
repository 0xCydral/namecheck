# namecheck

<p align="center"><picture>
  <source media="(prefers-color-scheme: dark) and (max-width: 600px)" srcset="docs/assets/banner-mobile-dark.svg">
  <source media="(max-width: 600px)" srcset="docs/assets/banner-mobile.svg">
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/banner-dark.svg">
  <img src="docs/assets/banner.svg" alt="namecheck banner with CLEAR, RISKY and TAKEN verdict rows, with CLEAR selected" width="1600" style="width:100%;max-width:1600px;height:auto">
</picture></p>

Collect public facts about brand names, then rank them as `TAKEN`, `RISKY`, or `CLEAR` without a language model.

**Status: alpha.** The checks use public services whose APIs and pages can change. Treat the output as a research shortlist, not a legal opinion.

## What it does

- Checks US trademarks, domains, websites, developer handles, packages, apps, and web search results.
- Shows the evidence behind each verdict and links to manual trademark searches.
- Exports the same findings as JSON or Markdown for further review.
- Uses only the Python standard library at runtime.

<p align="center"><a href="docs/assets/demo.gif"><picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/assets/demo-poster.png">
  <img src="docs/assets/demo.gif" alt="Animated recording of a real namecheck run for the name Qyzvora: six registry controls resolve ok, the verdict card lands on CLEAR with score 0, eleven free domains appear, then the TMview and WIPO manual search links and the note that CLEAR is not legal clearance" width="1000">
</picture></a></p>

The animation replays the real output of one live run, captured on 2026-11-25. It executes no namecheck code when it is rendered. Live results can change, because the checks query public services.

**Outcome:** Qyzvora came back `CLEAR` with score 0, eleven free domains, and two manual trademark searches. [Open the full-size demo](docs/assets/demo.gif). [Read the text equivalent](#text-equivalent). [See verdict limits](#what-each-verdict-means).

<details>
<summary>Text equivalent</summary>

Real stdout of `python3 namecheck --no-cache Qyzvora --json demo-result.json`, captured 2026-11-25T05:58:11Z (exit code 0):

```text
namecheck 2026-11-25T05:58:11Z   controls: com=ok app=ok dev=ok ai=ok io-whois=ok co-whois=ok

NAME     VERDICT   SCORE  NAME.COM         FREE  TOP REASON
--------------------------------------------------------------------------------------
Qyzvora  CLEAR        0  free                6  No mark, site, handle or search hit found

== Qyzvora: CLEAR (score 0)
   - No mark, site, handle or search hit found
   free domains: getqyzvora.com, qyzvora.ai, qyzvora.app, qyzvora.co, qyzvora.com, qyzvora.dev, qyzvora.io, qyzvoraapp.com, qyzvorahq.com, tryqyzvora.com, useqyzvora.com
   manual: TMview https://www.tmdn.org/tmview/#/tmview/results?page=1&pageSize=30&criteria=C&basicSearch=Qyzvora
   manual: WIPO Global Brand Database https://branddb.wipo.int/en/similarname?sort=score%20desc&start=0&searchType=business&q=Qyzvora

== unverified
   none

A CLEAR verdict means no check here found anything. Registers not scraped: TMview,
WIPO, EUIPO and every national office; a search engine can miss a company. Use the
manual links, then a lawyer, before committing to a name.
```

The full capture (stdout, stderr, exit code) is in [`scripts/demo_transcript.json`](scripts/demo_transcript.json). Rebuild the GIF with `python3 scripts/render_demo.py` and verify it with `python3 scripts/render_demo.py --check`. Rebuilding needs Pillow and an installed monospace font; `NAMECHECK_DEMO_FONT` can select another font file.

</details>

## How a name is checked

1. **Search trademarks.** Query alive USPTO marks in classes 9, 35, 36, and 42. Keep exact matches and marks one edit away.
2. **Check domains.** Query RDAP or WHOIS for `.app`, `.dev`, `.ai`, `.io`, and `.co`. The `.com` variants are `NAME`, `getNAME`, `useNAME`, `tryNAME`, `NAMEhq`, and `NAMEapp`.
3. **Read sites.** Classify registered homepages as software, parked, other, blocked, or unavailable. Also check a fixed set of extra endings through DNS and HTTP.
4. **Check names in use.** Look up GitHub, npm, PyPI, crates.io, and iOS App Store titles that match the name alone or add a space, dash, or colon.
5. **Search the web.** Read up to eight DuckDuckGo results, with Bing as a fallback.
6. **Score and explain.** Apply fixed rules and list any service that could not answer.

## What each verdict means

- **TAKEN**: An exact live USPTO mark in class 9 or 42, a software website on the name's `.com` or checked TLD, or at least two exact software search hits.
- **RISKY**: An exact mark in class 35 or 36 only, a near mark in class 9 or 42, one exact software search hit, an `other` or `blocked` page on `NAME.com`, an exact GitHub account or package name, a matching App Store title, or fewer than two free alternative domains.
- **CLEAR**: None of those rules matched. Read the `unverified` list before relying on this result.

`TAKEN` takes precedence over `RISKY`, which takes precedence over `CLEAR`.

### Risk score

The score is a weighted sum, not a probability:

| Evidence | Points |
|---|---:|
| Exact live mark in class 9 or 42 | 100 |
| Software website | 80 |
| Exact mark in class 35 or 36 | 35 |
| Near mark in class 9 or 42 | 25 |
| Exact handle, package, or app | 20 each |
| Exact software search hit | 15 each |
| Other or blocked `NAME.com` page | 10 |
| Fewer than two free alternatives | 10 |
| Each unverified lookup | 2 |

The console table sorts `CLEAR`, then `RISKY`, then `TAKEN`, with lower scores first inside each verdict.

**`CLEAR` is not legal clearance.** It means these checks found nothing. A trademark lawyer still needs to review the relevant markets, goods, services, and unsearched registers.

## For developers

### Requirements

- Python 3.11 or newer.
- Internet access for live checks.
- Optional: the GitHub CLI (`gh`) for authenticated GitHub lookups. The unauthenticated API is used when `gh` is unavailable or cannot answer.

There are no runtime dependencies outside the standard library. Package builds use `setuptools`.

### Install

From a source checkout:

```bash
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install .
namecheck --help
```

To run the source entry point without installing:

```bash
python3 namecheck --help
```

### Quick start

```bash
namecheck Kovo Gestix Modulyx
namecheck --file names.txt --json names.json --md names.md
namecheck --no-search Kovo
namecheck --selftest
```

`--file -` reads whitespace-separated names from standard input. Names must match `[A-Za-z][A-Za-z0-9-]{1,30}`. Invalid names are skipped with a message on standard error. Progress also goes to standard error.

### Configuration

| Setting | Default | Meaning |
|---|---|---|
| `NAMECHECK_CACHE` | `~/.cache/namecheck` | Directory for cached responses. |
| `--no-cache` | Off | Do not read or write cached responses. |
| `--no-search` | Off | Skip web search and mark that step as skipped. |
| `--jobs N` | `16` | Maximum names processed in parallel. |
| `--json PATH` | None | Write a JSON report. |
| `--md PATH` | None | Write a Markdown report. |
| `--file PATH` | None | Read names from a file. Use `-` for standard input. |

### Cache and network behavior

Responses are cached for seven days. Cache writes use unique temporary files and atomic replacement. A corrupt entry is treated as a miss. If the cache directory cannot be created, the run continues without caching.

- HTTP requests send `User-Agent: namecheck/0.1.0` and verify TLS certificates.
- The default HTTP timeout is 20 seconds, with a whole-request deadline two seconds later. Site reads use 8 seconds, search requests use 8 or 12 seconds, and USPTO requests use 25 seconds.
- WHOIS uses one 12-second deadline for connection, sending, and reading. Extra-domain DNS checks use the operating system resolver.
- The client allows four requests in flight per host. USPTO is limited to three requests per second. DuckDuckGo and Bing searches are paced.
- A connection error or HTTP 429 is retried once. A response that exceeds its deadline is not retried.
- HTTP 200, HTTP 404, GET HTTP 403, and transport errors are cached. Search refusals are not cached as results.
- A failed registry control changes that registry's non-registered answers to `unverified`, never `free`.
- Other service failures appear in the report's `unverified` list. `--selftest` exits nonzero when a live control fails.

### Development

The `nclib` package holds the checks, scoring, reports, and command line. The `namecheck` file is the source-tree entry point.

```bash
python3 test_namecheck.py
./verify.sh --offline
./verify.sh
python3 fixtures/build_fixtures.py
```

The fixture builder rewrites the checked-in test data. It does not use the network.

### Tests

```bash
./verify.sh --offline
```

Offline verification runs every `test_*.py` file without live network access. It fails if fewer than 30 cases run, any case fails, or any case is skipped.

```bash
./verify.sh
```

The full verifier also calls live registry, package, app, and search controls. Those services can rate-limit or refuse requests.

CI runs offline tests, installs the package, and checks `namecheck --help` on Python 3.11, 3.12, 3.13, and 3.14.

### Known limits

- Only the USPTO is queried automatically. TMview, WIPO, EUIPO, and national registers are not queried. Reports include manual TMview and WIPO links.
- USPTO results stop at 300 rows per name. The check uses fixed class codes and does not interpret the legal scope of goods or services.
- Domain coverage is limited to the endings in `nclib/config.py` and `nclib/domains.py`. Extra endings get DNS and homepage checks, not a registry availability result.
- Search reads only the first parsed results and uses keyword heuristics. It can miss a company or misclassify a page.
- Public services can change their response format, block automated access, or return incomplete data.
- Homepage and search classifications are heuristics. Review the linked evidence.

## License

MIT. See [LICENSE](LICENSE).
