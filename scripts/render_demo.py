#!/usr/bin/env python3
"""Render docs/assets/demo.gif from the recorded namecheck run.

    python3 scripts/render_demo.py          # rebuild docs/assets/demo.gif
    python3 scripts/render_demo.py --check  # decode every frame and prove the GIF is current

The input is scripts/demo_transcript.json, which holds the real stdout of one live
namecheck run. Rendering executes no namecheck code and makes no network or model call;
it only draws that recorded text. Needs Pillow and an installed monospace font. Set
NAMECHECK_DEMO_FONT to a font file to override the monospace font.
"""

import argparse
import io
import json
import os
import re
import sys
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageSequence

ROOT = Path(__file__).resolve().parents[1]
TRANSCRIPT = ROOT / "scripts" / "demo_transcript.json"
GIF = ROOT / "docs" / "assets" / "demo.gif"
POSTER = ROOT / "docs" / "assets" / "demo-poster.png"
README = ROOT / "README.md"

W, H = 1000, 640
M = 48
CW = W - 2 * M
STEP = 100
TOTAL = 10000
MIN_TOTAL, MAX_TOTAL = 9000, 11000
MIN_FINAL_HOLD = 2500
MAX_BYTES = 3 * 1024 * 1024
PALETTE_COLORS = 128

GROUND = (250, 247, 241)
PANEL = (255, 254, 251)
INK = (24, 22, 20)
MUTED = (112, 106, 98)
RULE = (212, 205, 194)
GREEN = (24, 121, 66)
GREEN_TINT = (226, 240, 230)

# Millisecond timeline: type the command, resolve controls, land the verdict,
# populate domains, show manual links, show the caveat, then hold the final frame.
T_TYPE = (200, 1400)
T_META = 1500
T_CONTROLS = 1800
T_RESOLVE0, T_RESOLVE_GAP = 2300, 250
T_CARD = 3900
T_STAMP = 4300
T_CHIP0, T_CHIP_GAP = 4800, 110
T_MANUAL = (6000, 6200)
T_LEGAL = 6400

LIB = "/usr/share/fonts/truetype/"
FONT_FILES = {
    "mono": [LIB + "liberation/LiberationMono-Regular.ttf", LIB + "dejavu/DejaVuSansMono.ttf",
             LIB + "noto/NotoSansMono-Regular.ttf", LIB + "freefont/FreeMono.ttf"],
    "mono_bold": [LIB + "liberation/LiberationMono-Bold.ttf", LIB + "dejavu/DejaVuSansMono-Bold.ttf",
                  LIB + "noto/NotoSansMono-Bold.ttf", LIB + "freefont/FreeMonoBold.ttf"],
    "serif": [LIB + "liberation/LiberationSerif-Regular.ttf", LIB + "dejavu/DejaVuSerif.ttf"],
    "serif_bold": [LIB + "liberation/LiberationSerif-Bold.ttf", LIB + "dejavu/DejaVuSerif-Bold.ttf"],
    "serif_italic": [LIB + "liberation/LiberationSerif-Italic.ttf", LIB + "dejavu/DejaVuSerif-Italic.ttf",
                     LIB + "liberation/LiberationSerif-Regular.ttf"],
}


class DemoError(Exception):
    pass


@lru_cache(maxsize=None)
def font(kind, size):
    paths = list(FONT_FILES[kind])
    override = os.environ.get("NAMECHECK_DEMO_FONT")
    if override and kind.startswith("mono"):
        paths.insert(0, override)
    for path in paths:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    try:
        return ImageFont.load_default(size)
    except TypeError:  # Pillow older than 10.1 cannot size its fallback font
        return ImageFont.load_default()


def fit(kind, text, max_width, size, min_size=10):
    while size > min_size and font(kind, size).getlength(text) > max_width:
        size -= 1
    if font(kind, size).getlength(text) > max_width:
        raise DemoError("text does not fit: " + text[:40])
    return font(kind, size)


def wrap(text, f, max_width):
    lines, line = [], ""
    for word in text.split():
        trial = (line + " " + word).strip()
        if line and f.getlength(trial) > max_width:
            lines.append(line)
            line = word
        else:
            line = trial
    return lines + [line]


# ---- transcript ---------------------------------------------------------------

REQUIRED = {"schema_version": int, "captured_at": str, "command": str, "exit_code": int,
            "stdout": str, "stderr": str, "network": dict, "provenance": str,
            "rebuild_command": str}


def load_transcript():
    data = json.loads(TRANSCRIPT.read_text(encoding="utf-8"))
    for key, kind in REQUIRED.items():
        if not isinstance(data.get(key), kind):
            raise DemoError(f"transcript field {key!r} is missing or not {kind.__name__}")
    if data["schema_version"] != 1:
        raise DemoError("unsupported transcript schema_version")
    return data


def parse(data):
    """Split the recorded stdout into the parts the GIF shows. Fails if the shape differs."""
    blocks = data["stdout"].rstrip("\n").split("\n\n")
    if len(blocks) != 5:
        raise DemoError(f"expected 5 stdout blocks, found {len(blocks)}")
    head = re.fullmatch(r"namecheck (\S+)\s+controls: (.+)", blocks[0])
    if not head or head.group(1) != data["captured_at"]:
        raise DemoError("stdout header does not match captured_at")
    controls = [tuple(c.split("=", 1)) for c in head.group(2).split()]
    table = blocks[1].split("\n")
    row = re.fullmatch(r"(\S+)\s+(CLEAR|RISKY|TAKEN)\s+(\d+)\s+(\S+)\s+(\d+)\s+(.+)", table[-1])
    if len(table) != 3 or not row:
        raise DemoError("stdout table row not recognised")
    name, verdict, score, dotcom, free, reason = row.groups()
    detail = blocks[2].split("\n")
    if detail[0] != f"== {name}: {verdict} (score {score})":
        raise DemoError("detail heading disagrees with table row")
    domains = [d for line in detail if line.startswith("   free domains: ")
               for d in line.split(": ", 1)[1].split(", ")]
    manual = [m.groups() for line in detail for m in [re.fullmatch(r"   manual: (.+?) (https?://\S+)", line)] if m]
    if not domains or not manual or detail[1] != f"   - {reason}":
        raise DemoError("stdout detail block not recognised")
    unverified = blocks[3].split("\n")
    if unverified[0] != "== unverified" or len(unverified) != 2:
        raise DemoError("unverified block not recognised")
    stderr = [ln for ln in data["stderr"].split("\n") if ln.strip()]
    return {"timestamp": head.group(1), "controls": controls, "name": name, "verdict": verdict,
            "score": score, "dotcom": dotcom, "free": free, "reason": reason, "domains": domains,
            "manual": manual, "unverified": unverified[1].strip(), "caveat": " ".join(blocks[4].split()),
            "last_stderr": stderr[-1] if stderr else "", "command": data["command"],
            "exit_code": data["exit_code"]}


# ---- drawing ------------------------------------------------------------------

def clamp(x):
    return min(1.0, max(0.0, x))


def ease(p):
    return 1 - (1 - clamp(p)) ** 3


def elem(w, h, draw_fn, bg=GROUND):
    im = Image.new("RGB", (w, h), bg)
    draw_fn(ImageDraw.Draw(im))
    return im


def put(base, im, x, y, p, dy=12, bg=GROUND):
    """Paste im faded in from bg and risen dy pixels; nothing before p > 0."""
    if p <= 0:
        return
    p = ease(p)
    if p < 1:
        im = Image.blend(Image.new("RGB", im.size, bg), im, p)
        y += round((1 - p) * dy)
    base.paste(im, (x, y))


def label(d, xy, s):
    d.text(xy, s, font=font("serif_italic", 15), fill=MUTED, anchor="ls")


def build(v):
    e = {}
    # command line is drawn per frame; header strip fades in after it
    def strip(d):
        d.text((0, 14), "namecheck " + v["timestamp"], font=font("mono", 13), fill=MUTED, anchor="ls")
        d.text((CW, 14), f"exit {v['exit_code']} · {v['last_stderr']}", font=font("mono", 13),
               fill=MUTED, anchor="rs")
        d.line((0, 26, CW, 26), fill=RULE, width=1)
    e["strip"] = elem(CW, 28, strip)

    e["controls_label"] = elem(200, 22, lambda d: label(d, (0, 16), "controls"))
    cell_w, cell_h = 140, 48
    e["cells"] = []
    for i, (key, status) in enumerate(v["controls"]):
        def cell(d, key=key, status=status, ok=None):
            d.rectangle((0, 0, cell_w - 1, cell_h - 1), fill=PANEL, outline=RULE)
            if ok:
                d.ellipse((13, 19, 23, 29), fill=GREEN)
                d.text((cell_w - 12, 29), status, font=font("mono_bold", 14), fill=GREEN, anchor="rs")
            else:
                d.ellipse((13, 19, 23, 29), outline=MUTED, width=2)
                d.text((cell_w - 12, 29), "...", font=font("mono", 14), fill=MUTED, anchor="rs")
            d.text((32, 29), key, font=font("mono", 14), fill=INK, anchor="ls")
        x = M + round(i * (CW - cell_w) / (len(v["controls"]) - 1))
        e["cells"].append((x, elem(cell_w, cell_h, lambda d, c=cell: c(d, ok=False)),
                           elem(cell_w, cell_h, lambda d, c=cell: c(d, ok=True))))

    card_h = 136

    def card(d):
        d.rectangle((0, 0, CW - 1, card_h - 1), fill=PANEL, outline=INK, width=2)
        d.text((26, 30), "VERDICT", font=font("mono", 11), fill=MUTED, anchor="ls")
        d.text((26, 78), v["name"], font=font("serif_bold", 42), fill=INK, anchor="ls")
        d.text((26, 106), v["reason"], font=fit("serif", v["reason"], 420, 17), fill=INK, anchor="ls")
        d.text((26, 124), f"NAME.COM {v['dotcom']}   FREE {v['free']}", font=font("mono", 12),
               fill=MUTED, anchor="ls")
        d.line((700, 20, 700, card_h - 20), fill=RULE, width=1)
        d.text((730, 30), "SCORE", font=font("mono", 11), fill=MUTED, anchor="ls")
        d.text((730, 108), v["score"], font=font("serif_bold", 80), fill=INK, anchor="ls")
    e["card"] = elem(CW, card_h, card, bg=GROUND)

    def stamp(d):
        d.rounded_rectangle((1, 1, 188, 70), radius=6, fill=GREEN_TINT, outline=GREEN, width=3)
        d.text((95, 52), v["verdict"], font=font("serif_bold", 40), fill=GREEN, anchor="ms")
    e["stamp"] = elem(190, 72, stamp, bg=PANEL)

    e["domains_label"] = elem(200, 22, lambda d: label(d, (0, 16), "free domains"))
    e["chips"], x, y = [], M, 0
    cf = font("mono", 14)
    for dom in v["domains"]:
        w = int(cf.getlength(dom)) + 26
        if x + w > M + CW:
            x, y = M, y + 38
        def chip(d, dom=dom, w=w):
            d.rounded_rectangle((0, 0, w - 1, 29), radius=15, fill=GREEN_TINT, outline=GREEN, width=1)
            d.text((w // 2, 20), dom, font=cf, fill=INK, anchor="ms")
        e["chips"].append((x, y, elem(w, 30, chip)))
        x += w + 10

    e["manual_label"] = elem(CW, 22, lambda d: (label(d, (0, 16), "manual"),
                                                d.text((CW, 16), "unverified  " + v["unverified"],
                                                       font=font("mono", 12), fill=MUTED, anchor="rs")))
    e["manual"] = []
    for name, url in v["manual"]:
        def line(d, name=name, url=url):
            d.text((0, 16), name, font=font("mono_bold", 13), fill=INK, anchor="ls")
            uf = fit("mono", url, CW - 250, 13)
            d.text((250, 16), url, font=uf, fill=INK, anchor="ls")
            d.line((250, 19, 250 + uf.getlength(url), 19), fill=MUTED, width=1)
        e["manual"].append(elem(CW, 24, line))

    cav = font("serif", 15)
    lines = wrap(v["caveat"], cav, CW)

    def legal(d):
        d.line((0, 1, CW, 1), fill=INK, width=2)
        d.text((0, 32), f"{v['verdict']} is not legal clearance.", font=font("serif_bold", 21),
               fill=INK, anchor="ls")
        for i, ln in enumerate(lines):
            d.text((0, 56 + 19 * i), ln, font=cav, fill=INK, anchor="ls")
    e["legal"] = elem(CW, 62 + 19 * len(lines), legal)
    return e


def render_frame(t, v, e):
    im = Image.new("RGB", (W, H), GROUND)
    d = ImageDraw.Draw(im)

    # command line, typed
    cmd, cf = v["command"], font("mono", 16)
    n = round(len(cmd) * clamp((t - T_TYPE[0]) / (T_TYPE[1] - T_TYPE[0])))
    d.text((M, 52), "$", font=font("mono_bold", 16), fill=MUTED, anchor="ls")
    d.text((M + 22, 52), cmd[:n], font=cf, fill=INK, anchor="ls")
    if t < T_META:
        cx = M + 22 + cf.getlength(cmd[:n])
        d.rectangle((cx + 1, 38, cx + 9, 56), fill=INK)
    put(im, e["strip"], M, 62, (t - T_META) / 300, dy=0)

    put(im, e["controls_label"], M, 98, (t - T_CONTROLS) / 300)
    for i, (x, pending, ok) in enumerate(e["cells"]):
        shown = (t - T_CONTROLS) / 300
        if shown <= 0:
            continue
        done = clamp((t - (T_RESOLVE0 + i * T_RESOLVE_GAP)) / 200)
        put(im, Image.blend(pending, ok, done), x, 126, shown)

    put(im, e["card"], M, 192, (t - T_CARD) / 500, dy=16)
    sp = (t - T_STAMP) / 350
    if sp > 0:
        k = 1.25 - 0.25 * ease(sp)
        s = e["stamp"].resize((round(190 * k), round(72 * k)), Image.Resampling.LANCZOS)
        s = Image.blend(Image.new("RGB", s.size, PANEL), s, ease(sp))
        im.paste(s, (M + 470 + 95 - s.width // 2, 192 + 66 - s.height // 2))

    put(im, e["domains_label"], M, 340, (t - T_CHIP0 + 200) / 300)
    for i, (x, y, chip) in enumerate(e["chips"]):
        put(im, chip, x, 366 + y, (t - (T_CHIP0 + i * T_CHIP_GAP)) / 250, dy=8)

    put(im, e["manual_label"], M, 446, (t - T_MANUAL[0]) / 300)
    for i, ln in enumerate(e["manual"]):
        put(im, ln, M, 472 + 26 * i, (t - T_MANUAL[0] - 200 - 200 * i) / 300, dy=8)

    put(im, e["legal"], M, 536, (t - T_LEGAL) / 400, dy=10)
    return im


# ---- GIF ----------------------------------------------------------------------

def build_gif(v):
    """Return (gif bytes, expected RGB frames, durations) for the transcript."""
    e = build(v)
    rgb = [render_frame(t, v, e) for t in range(0, TOTAL, STEP)]
    sample = rgb[::4] + [rgb[-1]]
    mosaic = Image.new("RGB", (W, H * len(sample)))
    for i, im in enumerate(sample):
        mosaic.paste(im, (0, i * H))
    pal = mosaic.quantize(colors=PALETTE_COLORS, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    frames, durations = [], []
    for im in rgb:
        q = im.quantize(palette=pal, dither=Image.Dither.NONE)
        if frames and q.tobytes() == frames[-1].tobytes():
            durations[-1] += STEP
        else:
            frames.append(q)
            durations.append(STEP)
    buf = io.BytesIO()
    frames[0].save(buf, format="GIF", save_all=True, append_images=frames[1:],
                   duration=durations, loop=0, optimize=False)
    return buf.getvalue(), [f.convert("RGB") for f in frames], durations


def write_poster():
    with Image.open(GIF) as gif:
        gif.seek(gif.n_frames - 1)
        gif.convert("RGB").save(POSTER, optimize=True)


def check_poster(expected):
    if not POSTER.exists():
        raise DemoError("docs/assets/demo-poster.png is missing; run python3 scripts/render_demo.py")
    with Image.open(POSTER) as poster:
        if poster.convert("RGB").tobytes() != expected.tobytes():
            raise DemoError("demo-poster.png differs from the GIF's final frame")


def check(v):
    data, expected, durations = build_gif(v)
    problems = []
    if not GIF.exists():
        raise DemoError(f"{GIF.relative_to(ROOT)} is missing; run python3 scripts/render_demo.py")
    on_disk = GIF.read_bytes()
    if on_disk != data:
        problems.append("docs/assets/demo.gif differs from a fresh in-memory render")
    if len(on_disk) >= MAX_BYTES:
        problems.append(f"GIF is {len(on_disk)} bytes, limit {MAX_BYTES}")
    with Image.open(io.BytesIO(on_disk)) as gif:
        if gif.size != (W, H):
            problems.append(f"GIF size {gif.size}, expected {(W, H)}")
        if gif.info.get("loop") != 0:
            problems.append("GIF does not loop")
        decoded = [(f.convert("RGB"), f.info.get("duration", 0)) for f in ImageSequence.Iterator(gif)]
    if len(decoded) != len(expected):
        problems.append(f"decoded {len(decoded)} frames, expected {len(expected)}")
    for i, ((got, _), want) in enumerate(zip(decoded, expected)):
        if got.size != (W, H) or got.tobytes() != want.tobytes():
            problems.append(f"frame {i} pixels differ from the render")
            break
    total = sum(ms for _, ms in decoded)
    if not MIN_TOTAL <= total <= MAX_TOTAL:
        problems.append(f"duration {total} ms outside {MIN_TOTAL}-{MAX_TOTAL} ms")
    if decoded[-1][1] < MIN_FINAL_HOLD:
        problems.append(f"final hold {decoded[-1][1]} ms, need at least {MIN_FINAL_HOLD} ms")
    if [ms for _, ms in decoded] != durations:
        problems.append("decoded frame durations differ from the render")
    check_poster(expected[-1])

    readme = README.read_text(encoding="utf-8")
    stdout = json.loads(TRANSCRIPT.read_text(encoding="utf-8"))["stdout"]
    for need, why in ((stdout, "README text equivalent lacks the exact stdout"),
                      ("docs/assets/demo.gif", "README does not link docs/assets/demo.gif"),
                       ("demo-poster.png", "README does not provide the reduced-motion poster"),
                      ("<details>", "README has no <details> block"),
                      ("2026-11-25", "README does not name the capture date")):
        if need not in readme:
            problems.append(why)
    if problems:
        raise DemoError("; ".join(problems))
    return len(on_disk), len(decoded), total, decoded[-1][1]


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--check", action="store_true", help="verify docs/assets/demo.gif without writing")
    args = ap.parse_args(argv)
    try:
        v = parse(load_transcript())
        if args.check:
            size, frames, total, hold = check(v)
            print(f"checked {frames} frames, {total} ms, final hold {hold} ms, {size} bytes, "
                  f"{W}x{H}, byte-identical to a fresh render")
            print("RESULT pass")
        else:
            data, frames, durations = build_gif(v)
            GIF.parent.mkdir(parents=True, exist_ok=True)
            GIF.write_bytes(data)
            write_poster()
            print(f"wrote {GIF.relative_to(ROOT)}: {len(frames)} frames, {sum(durations)} ms, {len(data)} bytes")
    except (DemoError, OSError, ValueError, KeyError) as err:
        print(f"RESULT fail: {err}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
