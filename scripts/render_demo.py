#!/usr/bin/env python3
"""Capture and render the offline namecheck workflow shown in the README.

    python3 scripts/render_demo.py --capture  # recapture the transcript and rebuild the GIF
    python3 scripts/render_demo.py            # rebuild docs/assets/demo.gif from the transcript
    python3 scripts/render_demo.py --check    # decode and verify the complete GIF
    python3 scripts/render_demo.py --selftest # check capture, timing, and deterministic rendering

The capture uses the repository's offline test seam and real verdict/report modules. It
never opens a network connection. Rendering needs Pillow and a monospace font; set
NAMECHECK_DEMO_FONT to a font file when the usual system fonts are unavailable.
"""

import argparse
import io
import json
import re
import sys
from functools import lru_cache
from pathlib import Path
from unittest import mock

from PIL import Image, ImageDraw, ImageFont, ImageSequence

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

TRANSCRIPT = ROOT / "scripts" / "demo_transcript.json"
GIF = ROOT / "docs" / "assets" / "demo.gif"
NAME = "Qyzvora"
COMMAND = "python3 scripts/render_demo.py --capture"

WIDTH = 920
HEIGHT = 556
BAR = 36
PAD = 20
LINE = 24
ROWS = 20
FONT_SIZE = 16
FINAL_HOLD_MS = 2500
BG = (13, 17, 23)
CHROME = (22, 27, 34)
TEXT = (201, 209, 217)
MUTED = (125, 133, 144)
GREEN = (63, 185, 80)
AMBER = (210, 153, 34)
BLUE = (88, 166, 255)
TONES = {"body": TEXT, "muted": MUTED, "command": GREEN,
         "heading": BLUE, "warning": AMBER, "result": AMBER}

FORBIDDEN = (
    re.compile(r"(?i)/home/|/users/|[a-z]:\\users\\|~/"),
    re.compile(r"(?i)github_pat_|ghp_|sk-[a-z0-9]|bearer\s+[a-z0-9]|api[_-]?key\s*="),
    re.compile(r"@[a-z0-9_-]+"),
)


@lru_cache(maxsize=1)
def font():
    candidates = [
        "DejaVuSansMono.ttf",
        "LiberationMono-Regular.ttf",
        "NotoSansMono-Regular.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
        "/System/Library/Fonts/Menlo.ttc",
        "C:/Windows/Fonts/consola.ttf",
    ]
    import os
    if os.environ.get("NAMECHECK_DEMO_FONT"):
        candidates.insert(0, os.environ["NAMECHECK_DEMO_FONT"])
    for candidate in candidates:
        try:
            loaded = ImageFont.truetype(candidate, FONT_SIZE)
        except OSError:
            continue
        if loaded.getlength("M") == loaded.getlength("i"):
            return loaded
    raise RuntimeError("install a monospace font or set NAMECHECK_DEMO_FONT")


def offline_fixture():
    """Run the same verdict seam as the unit tests on wholly invented evidence."""
    import test_namecheck as tests

    tm = {
        "exact": [{"wordmark": "QYZVORA", "owner": "Fixture Owner",
                   "classes": ["035"], "serial": "00000000"}],
        "near": [], "http": 200,
    }
    domains = tests.free_domains(NAME, free=2)
    domains[NAME.lower() + ".com"] = {"status": "registered"}
    sites = {NAME.lower() + ".com": {
        "class": "blocked", "title": "Example access challenge",
        "final_url": "https://" + NAME.lower() + ".com/",
    }}
    handles = {
        "github": {"exists": False}, "npm": {"exists": False},
        "pypi": {"exists": False, "unverified": True}, "crates": {"exists": False},
    }
    apps = {"hits": []}
    search = {"query": '"%s" software' % NAME, "results": [],
              "unverified": False, "skipped": True}
    verdict = tests.mk(NAME, tm, domains, sites, handles, apps, search)
    return {"name": NAME, **verdict, "uspto": tm, "domains": domains,
            "sites": sites, "handles": handles, "apps": apps, "search": search}


def report_output(row):
    from nclib.report import render

    out = io.StringIO()
    with mock.patch("nclib.report.now_iso", return_value="offline fixture"):
        render([row], {}, out=out)
    result = "RESULT %s: %s | score %d | unverified: %s" % (
        row["name"], row["verdict"], row["score"], ", ".join(row["unverified"]) or "none")
    return out.getvalue() + result + "\n"


def sanitize(text):
    for pattern in FORBIDDEN:
        if pattern.search(text):
            raise AssertionError("transcript contains a path, account, or credential-like value")
    return text


def capture():
    row = offline_fixture()
    assert row["verdict"] == "RISKY", row
    assert row["score"] == 47, row
    assert row["unverified"] == ["pypi"], row
    output = sanitize(report_output(row))
    lines = output.splitlines()
    unverified = lines.index("== unverified")
    wanted = [
        ("muted", lines[0]),
        ("muted", ""),
        ("muted", lines[2]),
        ("warning", lines[4]),
        ("muted", ""),
        ("heading", lines[6]),
        ("body", lines[7]),
        ("body", lines[8]),
        ("body", lines[9]),
        ("muted", ""),
        ("heading", lines[unverified]),
        ("warning", lines[unverified + 1]),
        ("muted", ""),
        ("result", lines[-1]),
    ]
    assert lines[unverified + 1].split() == [NAME, "pypi"], lines[unverified + 1]
    for _, text in wanted:
        assert text in lines, text
    transcript = {
        "schema_version": 1,
        "capture": {
            "command": COMMAND,
            "action": "Build invented evidence with test_namecheck.mk, then render it with nclib.report.render.",
            "source": "test_namecheck.mk -> nclib.verdict.verdict_for -> nclib.report.render",
            "rebuild_command": COMMAND,
            "network": False,
        },
        "demo": {
            "name": NAME,
            "invented": True,
            "output": output,
            "display": [{"tone": tone, "text": text} for tone, text in wanted],
            "result": {"verdict": row["verdict"], "score": row["score"],
                       "free_alternatives": row["free_alternatives"],
                       "unverified": row["unverified"]},
        },
        "render": {"width": WIDTH, "height": HEIGHT, "font_size": FONT_SIZE,
                   "line_height": LINE, "rows": ROWS, "final_hold_ms": FINAL_HOLD_MS},
    }
    TRANSCRIPT.write_text(json.dumps(transcript, indent=2) + "\n")
    GIF.parent.mkdir(parents=True, exist_ok=True)
    GIF.write_bytes(render_gif(transcript))
    print(lines[-1])
    print("wrote scripts/demo_transcript.json and docs/assets/demo.gif")


def load_transcript():
    data = json.loads(TRANSCRIPT.read_text())
    assert data["schema_version"] == 1, data
    assert data["capture"]["command"] == COMMAND, data["capture"]
    assert data["capture"]["rebuild_command"] == COMMAND, data["capture"]
    assert data["capture"]["network"] is False, data["capture"]
    assert data["demo"]["name"] == NAME and data["demo"]["invented"] is True, data["demo"]
    sanitize(json.dumps(data))
    for item in data["demo"]["display"]:
        assert item["text"] in data["demo"]["output"], item
        assert item["tone"] in TONES, item
    return data


def wrapped(lines, face):
    max_columns = int((WIDTH - 2 * PAD) // face.getlength("M"))
    visible = []
    for tone, text in lines:
        chunks = [text[i:i + max_columns] for i in range(0, len(text), max_columns)] or [""]
        visible.extend((tone, chunk) for chunk in chunks)
    return visible[-ROWS:]


def draw_frame(lines, cursor=False):
    face = font()
    image = Image.new("RGB", (WIDTH, HEIGHT), BG)
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, WIDTH, BAR), fill=CHROME)
    for i, color in enumerate(((255, 95, 86), (255, 189, 46), (39, 201, 63))):
        x = 16 + i * 21
        draw.ellipse((x, 11, x + 12, 23), fill=color)
    draw.text((WIDTH / 2, BAR / 2), "namecheck | offline fixture", font=face,
              fill=MUTED, anchor="mm")
    draw.text((WIDTH - PAD, BAR / 2), "NO NETWORK", font=face, fill=GREEN, anchor="rm")
    visible = wrapped(lines, face)
    for i, (tone, text) in enumerate(visible):
        y = BAR + PAD + i * LINE
        draw.text((PAD, y), text, font=face, fill=TONES[tone])
    if cursor and visible:
        tone, text = visible[-1]
        x = PAD + face.getlength(text) + 2
        y = BAR + PAD + (len(visible) - 1) * LINE
        draw.rectangle((x, y + 2, x + max(2, face.getlength("M") - 2), y + 19),
                       fill=TONES[tone])
    return image


def timeline(data):
    command = data["capture"]["command"]
    frames = []
    lines = []
    for end in range(3, len(command) + 1, 3):
        lines[:] = [("command", "$ " + command[:end])]
        frames.append((list(lines), 55, True))
    lines[:] = [("command", "$ " + command)]
    frames.append((list(lines), 260, True))
    lines.append(("muted", "invented fixture: %s | live services: none" % NAME))
    frames.append((list(lines), 260, False))
    lines.append(("muted", "test seam -> verdict_for -> report.render"))
    frames.append((list(lines), 300, False))
    display = [(item["tone"], item["text"]) for item in data["demo"]["display"]]
    for tone, text in display[:-1]:
        lines.append((tone, text))
        frames.append((list(lines), 100 if not text else 150, False))
    tone, text = display[-1]
    lines.append((tone, text))
    frames.append((list(lines), data["render"]["final_hold_ms"], False))
    return frames


def render_gif(data):
    frames, durations = [], []
    for lines, duration, cursor in timeline(data):
        frames.append(draw_frame(lines, cursor))
        durations.append(duration)
    palette = frames[-1].convert("P", palette=Image.Palette.ADAPTIVE, colors=64)
    quantized = [frame.quantize(palette=palette, dither=Image.Dither.NONE) for frame in frames]
    out = io.BytesIO()
    quantized[0].save(out, format="GIF", save_all=True, append_images=quantized[1:],
                      duration=durations, loop=0, optimize=True, disposal=2)
    return out.getvalue()


def inspect_gif(payload, final_hold_ms):
    assert payload[:6] in (b"GIF87a", b"GIF89a"), "not a GIF"
    assert len(payload) < 2 * 1024 * 1024, "GIF exceeds 2 MiB"
    count = total = last_duration = 0
    with Image.open(io.BytesIO(payload)) as image:
        assert 800 <= image.width <= 1000, image.width
        assert image.height == HEIGHT, image.height
        for frame in ImageSequence.Iterator(image):
            frame.load()
            count += 1
            last_duration = frame.info.get("duration", 0)
            total += last_duration
    assert 5000 <= total <= 15000, total
    assert 2000 <= final_hold_ms <= 3000, final_hold_ms
    assert last_duration == final_hold_ms, (last_duration, final_hold_ms)
    return {"width": image.width, "height": image.height, "frames": count,
            "duration_ms": total, "final_hold_ms": last_duration, "bytes": len(payload)}


def check():
    data = load_transcript()
    payload = GIF.read_bytes()
    assert payload == render_gif(data), "GIF is stale; run %s" % COMMAND
    stats = inspect_gif(payload, data["render"]["final_hold_ms"])
    print("ok demo.gif: %dx%d, %.1fs, %d frames, %.1fs final hold, %d KiB; full decode passed" %
          (stats["width"], stats["height"], stats["duration_ms"] / 1000,
           stats["frames"], stats["final_hold_ms"] / 1000, stats["bytes"] // 1024))


def selftest():
    row = offline_fixture()
    assert row["verdict"] == "RISKY" and row["score"] == 47, row
    assert [reason["weight"] for reason in row["reasons"]] == [
        "trademark_exact_35_36", "blocked_or_other_site"], row
    assert row["unverified"] == ["pypi"] and row["free_alternatives"] == 2, row
    data = load_transcript()
    payload = render_gif(data)
    assert payload == render_gif(data), "renderer is not deterministic"
    stats = inspect_gif(payload, FINAL_HOLD_MS)
    print("ok renderer selftest: verdict, sanitization, %.1fs timing, deterministic GIF" %
          (stats["duration_ms"] / 1000))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--capture", action="store_true", help="recapture real offline output and rebuild")
    mode.add_argument("--check", action="store_true", help="verify the checked-in GIF against its transcript")
    mode.add_argument("--selftest", action="store_true", help="run plain renderer assertions")
    args = parser.parse_args()
    if args.capture:
        capture()
    elif args.check:
        check()
    elif args.selftest:
        selftest()
    else:
        data = load_transcript()
        GIF.parent.mkdir(parents=True, exist_ok=True)
        GIF.write_bytes(render_gif(data))
        print("rebuilt docs/assets/demo.gif from scripts/demo_transcript.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
