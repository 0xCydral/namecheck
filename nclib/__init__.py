"""namecheck's package: one module per seam, no language model anywhere.

The executable `namecheck` next to this folder puts this folder's parent on `sys.path` and
calls `nclib.cli.main`.  Modules:

  util      small helpers (names, edit distance, class codes, HTML text)
  config    constants and the word lists that decide what a page is
  httpcache the one HTTP client, its host limiter and the on-disk cache
  uspto     US trademark search
  domains   domain candidates, RDAP and WHOIS
  sites     reading a registered domain's page and classifying it
  handles   GitHub, npm, PyPI, crates and the App Store
  search    the web search engines and their result parsers
  verdict   the rules that turn evidence into TAKEN / RISKY / CLEAR
  check     one name: every lookup and the row it produces
  report    the plain table, the Markdown and the JSON document
  tui       the rich terminal view, used only when stdout is a terminal
  cli       the command line, the live progress and the self-test
"""
