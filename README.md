<div align="center">

<h1><picture>
  <source media="(prefers-color-scheme: dark) and (max-width: 600px)" srcset="docs/assets/banner-mobile-dark.svg">
  <source media="(max-width: 600px)" srcset="docs/assets/banner-mobile.svg">
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/banner-dark.svg">
  <img src="docs/assets/banner.svg" alt="namecheck banner with CLEAR, RISKY and TAKEN verdict rows, with CLEAR selected" width="1600" style="width:100%;max-width:1600px;height:auto">
</picture></h1>

**Public facts about a brand name, ranked `TAKEN`, `RISKY` or `CLEAR`, with the evidence behind each verdict and no language model.**

<a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-blue?style=for-the-badge" alt="License MIT"></a>
<img src="https://img.shields.io/badge/Python-3.11%2B-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.11 or newer">
<a href="https://github.com/0xCydral/namecheck/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/0xCydral/namecheck/ci.yml?style=for-the-badge&label=CI" alt="CI status"></a>
<img src="https://img.shields.io/badge/version-1.0.0-blue?style=for-the-badge" alt="Version 1.0.0">

</div>

**Users:** [What this is](#what-this-is) · [Status](#status) · [How it works](#how-it-works) · [What the verdicts mean](#what-the-verdicts-mean) · [What you need](#what-you-need) · [Install](#install) · [Run it](#run-it) · [Troubleshooting and FAQ](#troubleshooting-and-faq) · [Contributing](#contributing) · [Legal](#legal)

**Developers:** [For developers](#for-developers)

## What this is

You give namecheck one or more candidate names. It checks each one against public sources: US trademarks, domains, the websites on those domains, developer handles, packages, app store titles and web search results. It sorts every name into `TAKEN`, `RISKY` or `CLEAR` and shows the evidence behind the verdict.

Fixed rules decide the verdict, and no model is involved. The rules are listed under [What the verdicts mean](#what-the-verdicts-mean). A service that could not answer goes to an `unverified` list and is never read as free. Each report links to manual trademark searches, and the same findings export as JSON or Markdown.

> [!IMPORTANT]
> **`CLEAR` is not legal clearance.** It means these checks found nothing. A trademark lawyer still needs to review the relevant markets, goods, services and unsearched registers. See [Legal](#legal).

<p align="center"><a href="docs/assets/demo.gif"><picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/assets/demo-poster.png">
  <img src="docs/assets/demo.gif" alt="Terminal recording of namecheck notion fernwick gemvari: a progress bar, then a table with gemvari CLEAR, fernwick RISKY and notion TAKEN, a detail panel for each non-taken name with free domains, search hits and trademark links, and the closing note that CLEAR is not legal clearance" width="1000">
</picture></a></p>

The recording runs `namecheck notion fernwick gemvari` and ends with `gemvari` CLEAR, `fernwick` RISKY and `notion` TAKEN. It is a [vhs](https://github.com/charmbracelet/vhs) recording of a live run, made with `vhs docs/demo.tape` on 2026-11-27. The run took 112.7 s, mostly the 57 USPTO records for `notion`. [`docs/cut_demo.sh`](docs/cut_demo.sh) cuts that wait down to its first seconds, the way asciinema's idle-time limit does, and the on-screen timer shows the real time. Results can change, because the checks query public services.

## Status

Version 1.0.0. The tool runs end to end and its rules are covered by offline tests, but the sources it reads can change without notice. The checks use public services whose APIs and pages can change. Treat the output as a research shortlist, not a legal opinion.

In one session on 2026-11-27, 13 invented brand-style names came back `TAKEN` and 2 came back `RISKY`. Only 1 probed name came back `CLEAR`. That is one session, not a statistic. It is why every verdict lists its evidence.

| Source | How it is checked | Coverage |
|---|---|---|
| US trademarks | USPTO public search: live marks in classes 9, 35, 36 and 42, exact or one edit away | Automatic, first 300 rows per name |
| TMview and WIPO | Manual search links in the report | Manual link only |
| EUIPO and national registers | Not checked | Not queried |
| Domains | RDAP for the `.com` variants, `.app`, `.dev` and `.ai`; WHOIS for `.io` and `.co` | Automatic |
| Websites | The homepage of each registered domain, plus DNS and HTTP checks on extra endings | Heuristic |
| Handles, packages, apps | GitHub, npm, PyPI, crates.io and iOS App Store titles | Automatic |
| Web search | Up to eight DuckDuckGo results, with Bing as a fallback | Heuristic |

Heuristic means a keyword rule classifies a page or a search result. Read the linked evidence before you rely on it.

## How it works

<p align="center"><img src="docs/how-it-works.svg" alt="Flow diagram: names go through five public checks, fixed weighted rules score the facts, and the result is a TAKEN, RISKY or CLEAR verdict with its evidence, written as a table, JSON or Markdown. Services that cannot answer go to an unverified list." width="880"></p>

1. **Search trademarks.** Query alive USPTO marks in classes 9, 35, 36 and 42. Keep exact matches and marks one edit away.
2. **Check domains.** Query RDAP or WHOIS for `.app`, `.dev`, `.ai`, `.io` and `.co`. The `.com` variants are `NAME`, `getNAME`, `useNAME`, `tryNAME`, `NAMEhq` and `NAMEapp`.
3. **Read sites.** Classify registered homepages as software, parked, other, blocked or unavailable. Also check a fixed set of extra endings through DNS and HTTP.
4. **Check names in use.** Look up GitHub, npm, PyPI, crates.io and iOS App Store titles that match the name alone or add a space, dash or colon.
5. **Search the web.** Read up to eight DuckDuckGo results, with Bing as a fallback.
6. **Score and explain.** Apply fixed rules and list any service that could not answer.

## What the verdicts mean

- **`TAKEN`**: An exact live USPTO mark in class 9 or 42, a software website on the name's `.com` or checked TLD, or at least two exact software search hits.
- **`RISKY`**: An exact mark in class 35 or 36 only, a near mark in class 9 or 42, one exact software search hit, an `other` or `blocked` page on `NAME.com`, an exact GitHub account or package name, a matching App Store title, or fewer than two free alternative domains.
- **`CLEAR`**: None of those rules matched. Read the `unverified` list before you rely on this result.

`TAKEN` takes precedence over `RISKY`, which takes precedence over `CLEAR`.

The score is a weighted sum, not a probability:

| Evidence | Points |
|---|---:|
| Exact live mark in class 9 or 42 | 100 |
| Software website | 80 |
| Exact mark in class 35 or 36 | 35 |
| Near mark in class 9 or 42 | 25 |
| Exact handle, package or app | 20 each |
| Exact software search hit | 15 each |
| Other or blocked `NAME.com` page | 10 |
| Fewer than two free alternatives | 10 |
| Each unverified lookup | 2 |

The table sorts `CLEAR`, then `RISKY`, then `TAKEN`, with lower scores first inside each verdict.

## What you need

| | |
|---|---|
| **Python** | 3.11 or newer. CI runs 3.11, 3.12, 3.13 and 3.14. |
| **OS** | Linux. CI runs on Ubuntu only, so macOS and Windows are not covered. |
| **Network** | Internet access for live checks. `./verify.sh --offline` needs none. |
| **Terminal UI** | `rich` 13 or newer, installed with the package. Without it, output is plain text. |
| **Optional** | The GitHub CLI (`gh`) for authenticated GitHub lookups. Without it, or when it cannot answer, the unauthenticated API is used. |
| **Names** | Letters, digits and hyphens, starting with a letter, 2 to 31 characters long. |
| **Disk** | A cache folder, `~/.cache/namecheck` by default. Entries last seven days. |

## Install

There is no release yet. Install from a source checkout:

```bash
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install .
namecheck -h
```

To run the source entry point without installing:

```bash
python3 namecheck -h
```

## Run it

```bash
namecheck Kovo Gestix Modulyx
namecheck --file names.txt --json names.json --md names.md
printf 'Kovo Gestix\n' | namecheck --file -
namecheck --no-search Kovo
namecheck --selftest
```

- A run prints a table, then one panel per name that is not `TAKEN`. In a terminal, a short "why taken" list covers the `TAKEN` names. `--json` holds every reason.
- `--file -` reads names from standard input, one per line.
- A name may hold spaces: `namecheck "AC Software"`. Trademarks, the App Store and web search take it as written; a multi-word name is matched as an exact phrase on the USPTO, and its core words are screened too, after generic words such as Labs, Software and Studio are dropped: `Handful Software` is checked against marks on `HANDFUL`. Domains and GitHub, npm, PyPI and crates handles take the words joined, so `AC Software` is probed as `acsoftware.com`.
- Invalid names are skipped with a message on standard error. A name repeated in another case runs once.
- Progress goes to standard error, as plain lines when standard error is not a terminal. When standard output is not a terminal, the report is plain text.
- `--selftest` runs every live control, one line each, and exits nonzero if one fails.

### Settings

| Setting | Default | Meaning |
|---|---|---|
| `--file PATH` | None | Read names from a file. Use `-` for standard input. |
| `--json PATH` | None | Write a JSON report. |
| `--md PATH` | None | Write a Markdown report. |
| `--jobs N` | `16` | Maximum names processed in parallel. |
| `--no-cache` | Off | Do not read or write cached responses. |
| `--no-search` | Off | Skip web search and mark that step as skipped. |
| `--selftest` | Off | Run the live controls and exit. |
| `NAMECHECK_CACHE` | `~/.cache/namecheck` | Directory for cached responses. |

## Troubleshooting and FAQ

> [!TIP]
> When a verdict looks wrong, run `namecheck NAME --json out.json` and keep `out.json`. It holds every reason, domain, page and search hit behind the verdict, and the [wrong verdict form](https://github.com/0xCydral/namecheck/issues/new?template=wrong-verdict.yml) asks for it.

<details>
<summary><b>Names show up under <code>unverified</code>, or a service answered with an error.</b></summary>

A public service refused or timed out. The USPTO is limited to three requests per second, and DuckDuckGo and Bing searches are paced. A connection error or HTTP 429 is retried once. Wait a minute and run again: real answers are cached for seven days, so the second run repeats only the lookups that failed. A refused search is not cached.

</details>

<details>
<summary><b>The <code>controls:</code> line shows <code>FAIL</code> for a registry.</b></summary>

Before it checks any name, namecheck asks each registry about a domain that must exist and one that must not. `FAIL` means a registry did not answer as expected. Its non-registered answers then change to `unverified`, never `free`. Run `namecheck --selftest` to see every control, and run again later if the hosts refused your address.

</details>

<details>
<summary><b>A run is slow for one name.</b></summary>

Names with many trademark records take longest. The USPTO returns 100 rows per page, up to 300 rows, and requests are limited to three per second. In the demo, `notion` took most of 112.7 s because of its 57 USPTO records. Let the run finish. Repeat runs read the cache. `--no-search` skips the web search step.

</details>

<details>
<summary><b>The output has no colors or panels.</b></summary>

The terminal UI only runs when standard output is a terminal. In a pipe or a redirect, you get the plain-text report. To get the plain report in a terminal, pipe the run through `cat`. For scripts, use `--json` or `--md`.

</details>

<details>
<summary><b>It says <code>skipping 'x'</code>.</b></summary>

A name is one or more words of ASCII letters, digits and hyphens, one space apart, starting with a letter. Joined without spaces it must be 2 to 31 characters. Names with underscores, dots or non-ASCII letters are skipped. If no usable name is left, the run exits with code 2.

</details>

<details>
<summary><b>GitHub lookups are unverified.</b></summary>

namecheck uses the GitHub CLI when `gh` is on your `PATH`, and the unauthenticated API otherwise. Either route can fail, for example with HTTP 403 when rate limited, and the lookup is then listed as unverified. Sign in with `gh auth login`, or run again later.

</details>

<details>
<summary><b>It says <code>namecheck: NAME failed</code>.</b></summary>

One name raised an error. The other names still finish, and the failed name is missing from the report. Run it alone with `--no-cache` and attach the message to a [bug report](https://github.com/0xCydral/namecheck/issues/new?template=bug-report.yml).

</details>

<details>
<summary><b>Does <code>CLEAR</code> mean I can use the name?</b></summary>

No. It means none of the rules matched. TMview, WIPO, EUIPO and national registers are not queried, and a search engine can miss a company. Use the manual links in the report, then ask a trademark lawyer.

</details>

<details>
<summary><b>What leaves my machine?</b></summary>

The names you check. They go to the public services listed under [Status](#status): the USPTO, domain registries, the websites themselves, GitHub, npm, PyPI, crates.io, the App Store, DuckDuckGo and Bing. Requests carry the user agent `namecheck/1.0.0`.

</details>

## Contributing

The most useful help is a report on a verdict you think is wrong. Use the [wrong verdict form](https://github.com/0xCydral/namecheck/issues/new?template=wrong-verdict.yml) for that and the [bug report form](https://github.com/0xCydral/namecheck/issues/new?template=bug-report.yml) for crashes and errors.

For code changes, read [CONTRIBUTING.md](CONTRIBUTING.md). In short: keep a pull request to one change, add or update a test, run `./verify.sh --offline`, and use Conventional Commits.

## Legal

namecheck is not legal advice. `CLEAR` is not trademark clearance, and a `TAKEN` or `RISKY` verdict is not a finding that a name infringes anything. Ask a trademark lawyer before you commit to a name.

namecheck is not affiliated with the USPTO, TMview, WIPO or any other service it queries. Names, marks and logos in a report belong to their owners. It sends the names you check to those services, as described in the FAQ above.

namecheck is licensed under the MIT license. See [LICENSE](LICENSE).

---

## For developers

Everything below is reference material: the repository layout, the report format, the network behavior, the tests and the known limits. Users do not need it.

### Repository layout

| Path | What it holds |
|---|---|
| `namecheck` | The source-tree entry point. It puts its own folder on `sys.path` and calls `nclib.cli.main`. |
| `nclib/cli.py` | The command line, the progress display and the live `--selftest` controls. |
| `nclib/check.py` | One name: every lookup and the row it produces. |
| `nclib/uspto.py` | US trademark search. |
| `nclib/domains.py` | Domain candidates, RDAP, WHOIS and the DNS probe. |
| `nclib/sites.py` | Reading a registered domain's page and classifying it. |
| `nclib/handles.py` | GitHub, npm, PyPI, crates.io and the App Store. |
| `nclib/search.py` | The web search engines and their result parsers. |
| `nclib/verdict.py` | The rules that turn evidence into `TAKEN`, `RISKY` or `CLEAR`. |
| `nclib/report.py` | The plain table, the Markdown report and the JSON document. |
| `nclib/tui.py` | The `rich` terminal UI, loaded only when standard output is a terminal. |
| `nclib/httpcache.py` | The one HTTP client, its host limiter and the on-disk cache. |
| `nclib/config.py`, `nclib/util.py` | Constants and word lists, and small helpers. |
| `test_namecheck.py`, `fixtures/` | Unit tests and the recorded data they use. |
| `verify.sh` | The offline and live verifier. |
| `docs/` | The banners, the how-it-works diagram, and the demo's tape and cut script. |

### Report format

`--json` writes one document: `generated`, `controls` and `names`. Each entry in `names` is keyed by the name and holds `verdict`, `score`, `reasons`, `uspto`, `domains`, `sites`, `handles`, `apps`, `search`, `unverified`, `free_alternatives` and `manual`. `--md` writes the same findings as a Markdown report.

A run exits with code 0, even when every name is `TAKEN`. It exits with code 2 when no usable name is left. `--selftest` exits with code 1 when a live control fails.

### Cache and network behavior

Responses are cached for seven days. Cache writes use unique temporary files and atomic replacement. A corrupt entry is treated as a miss. If the cache directory cannot be created, the run continues without caching.

- HTTP requests send `User-Agent: namecheck/1.0.0` and verify TLS certificates.
- The default HTTP timeout is 20 seconds, with a whole-request deadline two seconds later. Site reads use 8 seconds, search requests use 8 or 12 seconds, and USPTO requests use 25 seconds.
- WHOIS uses one 12-second deadline for connection, sending and reading. Extra-domain DNS checks use the operating system resolver.
- The client allows four requests in flight per host. USPTO is limited to three requests per second. DuckDuckGo and Bing searches are paced.
- A connection error or HTTP 429 is retried once. A response that exceeds its deadline is not retried.
- HTTP 200, HTTP 404, GET HTTP 403 and transport errors are cached. Search refusals are not cached as results.
- A failed registry control changes that registry's non-registered answers to `unverified`, never `free`.
- Other service failures appear in the report's `unverified` list. `--selftest` exits nonzero when a live control fails.

### Development

The `nclib` package holds the checks, scoring, reports and command line. The `namecheck` file is the source-tree entry point.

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

The full verifier also calls live registry, package, app and search controls. Those services can rate-limit or refuse requests.

[CI](.github/workflows/ci.yml) runs the offline tests, installs the package and checks `namecheck -h` on Python 3.11, 3.12, 3.13 and 3.14.

### Rebuilding the demo

The demo needs [vhs](https://github.com/charmbracelet/vhs) and `ffmpeg`. Run these from the repository root:

```bash
vhs docs/demo.tape
sh docs/cut_demo.sh <seconds where the result appears>
```

`vhs` writes `docs/assets/demo.gif` and `docs/assets/demo-poster.png`. The cut script then trims the network wait, keeps the first 7 seconds, and holds the final frame for 5 seconds. See [`docs/demo.tape`](docs/demo.tape) for the recording settings.

### Known limits

- Only the USPTO is queried automatically. TMview, WIPO, EUIPO and national registers are not queried. Reports include manual TMview and WIPO links.
- USPTO results stop at 300 rows per name. The check uses fixed class codes and does not interpret the legal scope of goods or services.
- Domain coverage is limited to the endings in `nclib/config.py` and `nclib/domains.py`. Extra endings get DNS and homepage checks, not a registry availability result.
- Search reads only the first parsed results and uses keyword heuristics. It can miss a company or misclassify a page.
- Public services can change their response format, block automated access or return incomplete data.
- Homepage and search classifications are heuristics. Review the linked evidence.

### Credits and licenses

namecheck is MIT licensed. See [LICENSE](LICENSE). The only runtime dependency is `rich`, used for the terminal UI. The checks themselves use the standard library, and package builds use `setuptools`.
