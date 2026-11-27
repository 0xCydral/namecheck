"""The terminal UI: the same facts as report.render, drawn with rich.

Imported only when stdout is a TTY and rich is installed (see cli.py); otherwise the plain
report.render runs, so pipes, CI and tests never depend on rich.
"""
from rich import box
from rich.columns import Columns
from rich.console import Group
from rich.markup import escape
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from .report import com_status, manual_links, sorted_rows, top_reason
from .util import now_iso

# Three colours with a meaning: red = taken, yellow = risky, green = clear.
STYLE = {"TAKEN": "red", "RISKY": "yellow", "CLEAR": "green"}
DISCLAIMER = ("A CLEAR verdict means no check here found anything. Registers not scraped: "
              "TMview, WIPO, EUIPO and every national office; a search engine can miss a "
              "company. Use the manual links, then a lawyer, before committing to a name.")


def _cut(s, n):
    return s if len(s) <= n else s[:n - 1] + "…"


def _badge(verdict):
    return Text(" %s " % verdict, style="bold black on %s" % STYLE.get(verdict, "white"))


def _score(score):
    """The number plus a ten-cell bar that fills at 100, the weight of an exact mark."""
    cells = min(10, round(min(score, 100) / 10))
    bar = Text("━" * cells, style="red" if score >= 100 else "yellow")
    bar.append("━" * (10 - cells), style="grey35")
    return Text.assemble("%3d " % score, bar)


def _header(controls):
    line = Text.assemble(("namecheck", "bold"), "  ", (now_iso(), "dim"))
    line.append("\n")
    if not controls:
        line.append("controls: -", style="dim")
    for k, v in (controls or {}).items():
        ok = v.get("ok")
        line.append("%s " % k, style="dim")
        line.append("ok" if ok else "FAIL", style="green" if ok else "bold red")
        line.append("  ")
    return line


def _summary(rows, width):
    t = Table(box=box.SIMPLE_HEAD, header_style="bold dim", pad_edge=False)
    # The fixed columns never shrink; TOP REASON takes what is left and ends in an ellipsis.
    fixed = max([len(r["name"]) for r in rows] + [4]) + 9 + 14 + 8 + 4 + 6 * 3 + 2
    for col, kw in (("NAME", {"style": "bold", "no_wrap": True}),
                    ("VERDICT", {"no_wrap": True, "min_width": 9}),
                    ("SCORE", {"no_wrap": True, "min_width": 14}),
                    ("NAME.COM", {"no_wrap": True, "min_width": 8}),
                    ("FREE", {"justify": "right", "min_width": 4}),
                    ("TOP REASON", {"overflow": "ellipsis", "no_wrap": True,
                                    "max_width": max(20, width - fixed)})):
        t.add_column(col, **kw)
    for r in rows:
        com = com_status(r)
        t.add_row(r["name"], _badge(r["verdict"]), _score(r["score"]),
                  Text(com, style="green" if com == "free" else "default"),
                  str(r["free_alternatives"]), top_reason(r))
    return t


def _panel(r):
    """One panel per non-TAKEN name: reasons, domains, search hits, manual links."""
    style = STYLE.get(r["verdict"], "white")
    body = []
    for x in r["reasons"]:
        line = Text("• " + x["text"])
        if x.get("url"):
            line.append("  " + x["url"], style="dim")
        body.append(line)
    free = sorted(d for d, s in r["domains"].items() if s.get("status") == "free")
    body.append(Text())
    body.append(Text("free domains", style="bold"))
    body.append(Columns([Text(d, style="green") for d in free], padding=(0, 2), expand=False)
                if free else Text("none", style="dim"))
    taken = [(d, r["sites"].get(d) or {}) for d, s in sorted(r["domains"].items())
             if s.get("status") == "registered"]
    if taken:
        body.append(Text())
        body.append(Text("taken domains", style="bold"))
        grid = Table.grid(padding=(0, 2))
        for d, site in taken:
            kind = site.get("class")
            grid.add_row(Text(d, style="red"),
                         Text("no site" if kind in (None, "none") else kind, style="dim"),
                         Text((site.get("title") or "")[:52]))
        body.append(grid)
    hits = (r["search"] or {}).get("results") or []
    if hits:
        body.append(Text())
        body.append(Text("search", style="bold"))
        for h in hits[:3]:
            body.append(Text.assemble(_cut(h["title"], 50), "  ", (_cut(h["url"], 62), "dim"),
                                      no_wrap=True, overflow="ellipsis"))
    body.append(Text())
    body.append(Text("manual trademark search", style="bold"))
    for k, u in manual_links(r["name"]).items():
        body.append(Text.from_markup("[link=%s]%s[/link]\n[dim]%s[/dim]" % (
            escape(u), escape(k), escape(u))))
    title = Text.assemble((r["name"], "bold"), "  ", _badge(r["verdict"]), "  score %d" % r["score"])
    return Panel(Group(*body), title=title, title_align="left", border_style=style,
                 box=box.ROUNDED, padding=(0, 1))


def _taken_line(r):
    out = [Text.assemble((r["name"], "bold"), "  ", _badge("TAKEN"))]
    for x in r["reasons"][:3]:
        out.append(Text("  • " + x["text"], style="dim", no_wrap=True, overflow="ellipsis"))
    if len(r["reasons"]) > 3:
        out.append(Text("  + %d more in --json / --md" % (len(r["reasons"]) - 3), style="dim"))
    return Group(*out)


def render_rich(rows, controls, console):
    rows = sorted_rows(rows)
    console.print(_header(controls))
    console.print()
    console.print(_summary(rows, console.width))
    for r in rows:
        if r["verdict"] != "TAKEN":
            console.print(_panel(r))
    taken = [r for r in rows if r["verdict"] == "TAKEN"]
    if taken:
        console.print(Text("why taken", style="bold dim"))
        for r in taken:
            console.print(_taken_line(r))
        console.print()
    console.print(Text("unverified", style="bold dim"))
    unv = [r for r in rows if r["unverified"]]
    for r in unv:
        console.print(Text.assemble("  %-12s " % r["name"], (", ".join(r["unverified"]), "yellow")))
    if not unv:
        console.print(Text("  none", style="dim"))
    console.print()
    console.print(Text(DISCLAIMER, style="dim"))
