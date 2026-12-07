"""About and Tech Stack panels (dark / light, desktop / phone). Every word is an outline.

Tech icons: Simple Icons 16.40.0 (CC0-1.0), each in its official brand colour. A logo whose official colour
would vanish into the panel (black on dark, white on light) uses the panel's ink instead, as brands do with
their one-colour versions. Simple Icons has no C# or Java logo (removed at the trademark owners' request),
so Java uses the OpenJDK mark and C# / Web Audio are set as text.

python sections.py OUT_DIR
"""
from __future__ import annotations

import json
import re
import sys
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import typeset as ts  # noqa: E402

ICONS = ROOT / "design" / "source" / "icons" / "si" / "package" / "icons"
THEMES = {
    "dark": {"bg": "#0A0A0C", "ink": "#EDECE8", "muted": "#8E8D8A", "rule": "#EDECE8", "accent": "#C81A2C"},
    "light": {"bg": "#FFFFFF", "ink": "#0A0A0C", "muted": "#6B6A67", "rule": "#0A0A0C", "accent": "#C81A2C"},
}
DISPLAY = ts.WIDE.with_axes(wdth=125, wght=800)
ITEM = ts.WIDE.with_axes(wdth=100, wght=500)
MONO, MONO_M = ts.MONO, ts.MONO_MEDIUM


def p(face, text, size, x, y, fill, tracking=0, anchor="start", opacity=1.0):
    op = f' fill-opacity="{opacity}"' if opacity < 1 else ""
    return f'<path fill="{fill}"{op} d="{ts.text_path(face, text, size, x, y, tracking=tracking, anchor=anchor)}"/>'


def svg(w, h, bg, parts, title):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img">'
            f'<title>{escape(title)}</title><rect width="{w}" height="{h}" fill="{bg}"/>{"".join(parts)}</svg>')


def label_rule(t, w, m, text, y):
    return [p(MONO_M, text, 12, m, y, t["ink"], 200),
            f'<line x1="{m}" y1="{y + 16}" x2="{w - m}" y2="{y + 16}" stroke="{t["rule"]}" stroke-opacity="0.16"/>']

# ---------------------------------------------------------------- About

FIELDS = [("ENGINEERING", ["WEB APPS IN TYPESCRIPT & NEXT.JS", "RUST + WEBASSEMBLY · AI AGENTS"]),
          ("RESEARCH", ["KNOWLEDGE DISTILLATION", "× ECHO STATE NETWORKS"]),
          ("MANAGEMENT", ["PM OF A 50-PERSON PROJECT", "WITH UNIVERSITIES & COMPANIES"])]
ABOUT_TITLE = ("About — Engineering: web apps in TypeScript and Next.js, Rust and WebAssembly, AI agents. "
               "Research: knowledge distillation with echo state networks. "
               "Management: PM of a 50-person project with other universities and companies.")
FIELD_FACE = ts.WIDE.with_axes(wdth=125, wght=800)


def about(theme, mobile=False):
    """Three fields, each with two short lines. The role itself is on the cover and in the Bio."""
    t = THEMES[theme]
    if not mobile:
        w, h, m = 1200, 212, 48
        parts = label_rule(t, w, m, "ABOUT", m + 4)
        col = (w - 2 * m) / 3
        for i, (name, lines) in enumerate(FIELDS):
            x = m + i * col
            parts += [f'<rect x="{x:.1f}" y="112" width="8" height="8" fill="{t["accent"]}"/>',
                      p(FIELD_FACE, name, 22, x + 18, 122, t["ink"], 20)]
            parts += [p(MONO, line, 10.5, x + 18, 150 + k * 18, t["muted"], 60) for k, line in enumerate(lines)]
    else:
        w, h, m = 600, 420, 32
        parts = label_rule(t, w, m, "ABOUT", m + 6)
        for i, (name, lines) in enumerate(FIELDS):
            y = 128 + i * 98
            parts += [f'<rect x="{m}" y="{y - 13}" width="10" height="10" fill="{t["accent"]}"/>',
                      p(FIELD_FACE, name, 24, m + 22, y, t["ink"], 20)]
            parts += [p(MONO, line, 13, m + 22, y + 28 + k * 21, t["muted"], 30) for k, line in enumerate(lines)]
    return svg(w, h, t["bg"], parts, ABOUT_TITLE)

# ---------------------------------------------------------------- Tech stack

STACK = [("LANGUAGES", [("python", "Python"), ("typescript", "TypeScript"), ("javascript", "JavaScript"), ("rust", "Rust"),
                        ("c", "C"), (None, "C#"), ("openjdk", "Java")]),
         ("WEB", [("react", "React"), ("nextdotjs", "Next.js"), ("django", "Django"), ("tailwindcss", "Tailwind CSS")]),
         ("PLATFORM", [("github", "GitHub"), ("vercel", "Vercel"), ("firebase", "Firebase")]),
         ("3D & AUDIO", [("threedotjs", "Three.js"), ("unity", "Unity"), (None, "Web Audio")]),
         ("MACHINE LEARNING", [("pytorch", "PyTorch")])]
STACK_TITLE = "Tech stack — " + "; ".join(f"{g.title()}: {', '.join(n for _, n in items)}" for g, items in STACK)


BRAND_HEX = {item["slug"]: item["hex"] for item in json.loads(
    (ICONS.parent / "data" / "simple-icons.json").read_text(encoding="utf-8")) if "slug" in item}
# Below these ratios a logo disappears into the panel. Saturated colours stay visible on white at a low
# ratio (JavaScript yellow is ~1.35), dark ones do not on black (Django green is ~1.34), hence two limits.
MIN_LOGO_CONTRAST = {"dark": 1.6, "light": 1.25}


def luminance(hex_colour: str) -> float:
    channels = [int(hex_colour.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def contrast(a: str, b: str) -> float:
    high, low = sorted((luminance(a), luminance(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def logo_colour(slug: str, t: dict) -> str:
    brand = "#" + BRAND_HEX[slug]
    theme = "dark" if luminance(t["bg"]) < 0.5 else "light"
    return brand if contrast(brand, t["bg"]) >= MIN_LOGO_CONTRAST[theme] else t["ink"]


def icon(slug, x, y, size, fill):
    d = re.search(r'<path d="([^"]+)"', (ICONS / f"{slug}.svg").read_text(encoding="utf-8")).group(1)
    s = size / 24
    return f'<path transform="translate({x:.1f},{y:.1f}) scale({s:.4f})" fill="{fill}" d="{d}"/>'


def item(slug, name, x, y, size, t):
    """One tool: its mark (or nothing) and its name. Returns the parts and the width used."""
    parts, cursor = [], x
    if slug:
        parts.append(icon(slug, cursor, y - size + 3, size, logo_colour(slug, t)))
        cursor += size + 9
    parts.append(p(ITEM, name, size * 0.68, cursor, y, t["ink"], -5))
    return parts, cursor - x + ts.measure(ITEM, name, size * 0.68, -5)


def stack(theme, mobile=False):
    t = THEMES[theme]
    if not mobile:
        w, m, size, label_w, gap = 1200, 48, 22, 230, 30
        parts = label_rule(t, w, m, "TECH STACK", m + 4)
        y = 124
        for group, items in STACK:
            parts.append(p(MONO, group, 11, m, y - 4, t["muted"], 160))
            x = m + label_w
            for slug, name in items:
                drawn, width = item(slug, name, x, y, size, t)
                parts += drawn
                x += width + gap
            y += 48
        h = y - 8
    else:
        w, m, size, gap = 600, 32, 26, 26
        parts = label_rule(t, w, m, "TECH STACK", m + 6)
        y = 124
        for group, items in STACK:
            parts.append(p(MONO, group, 13, m, y, t["muted"], 140))
            y += 46
            x = m
            for slug, name in items:
                _, width = item(slug, name, 0, 0, size, t)
                if x + width > w - m:
                    x, y = m, y + 46
                drawn, _ = item(slug, name, x, y, size, t)
                parts += drawn
                x += width + gap
            y += 58
        h = y - 10
    return svg(w, h, t["bg"], parts, STACK_TITLE)


def main(out_dir):
    out = Path(out_dir)
    (out / "about").mkdir(parents=True, exist_ok=True)
    (out / "stack").mkdir(parents=True, exist_ok=True)
    for theme in THEMES:
        for mobile in (False, True):
            suffix = f"-{theme}{'-mobile' if mobile else ''}"
            (out / "about" / f"about{suffix}.svg").write_text(about(theme, mobile), encoding="utf-8")
            (out / "stack" / f"stack{suffix}.svg").write_text(stack(theme, mobile), encoding="utf-8")
    for f in sorted(list((out / "about").glob("*.svg")) + list((out / "stack").glob("*.svg"))):
        print(f.relative_to(out), f.stat().st_size)


if __name__ == "__main__":
    main(sys.argv[1])
