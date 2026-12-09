"""About and Tech Stack panels (dark / light, desktop / phone). Every word is an outline.

Tech logos: devicon 2.18.0 (MIT), embedded as nested SVG. Full-colour logos are drawn exactly as published in
both themes. One-colour marks (ONE_COLOUR) are drawn as published on light and in the panel's ink on dark, with
their cut-outs in the panel colour, as these brands show their marks on dark backgrounds. Every listed tool has its
real logo; tools without one are left out.

python sections.py OUT_DIR
"""
from __future__ import annotations

import math
import re
import sys
import xml.etree.ElementTree as ET
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import typeset as ts  # noqa: E402

DEVICON = ROOT / "design" / "source" / "icons" / "devicon" / "package" / "icons"
SVG_NS, XLINK_NS = "http://www.w3.org/2000/svg", "http://www.w3.org/1999/xlink"
ET.register_namespace("", SVG_NS)
ET.register_namespace("xlink", XLINK_NS)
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

STACK = [("LANGUAGES", [("python/python-original", "Python"), ("typescript/typescript-original", "TypeScript"),
                        ("javascript/javascript-original", "JavaScript"), ("html5/html5-original", "HTML"),
                        ("css3/css3-original", "CSS"), ("rust/rust-original", "Rust"),
                        ("extra/c-hexagon", "C"), ("csharp/csharp-original", "C#"), ("java/java-original", "Java"),
                        ("kotlin/kotlin-original", "Kotlin"), ("dart/dart-original", "Dart")]),
         ("WEB & MOBILE", [("react/react-original", "React"), ("nextjs/nextjs-original", "Next.js"),
                           ("vuejs/vuejs-original", "Vue.js"), ("vitejs/vitejs-original", "Vite"),
                           ("django/django-plain", "Django"), ("bootstrap/bootstrap-original", "Bootstrap"),
                           ("tailwindcss/tailwindcss-original", "Tailwind CSS"), ("flutter/flutter-original", "Flutter"),
                           ("reactnative/reactnative-original", "React Native")]),
         ("PLATFORM", [("github/github-original", "GitHub"), ("vercel/vercel-original", "Vercel"),
                       ("firebase/firebase-original", "Firebase")]),
         ("3D", [("threejs/threejs-original", "Three.js"), ("unity/unity-plain", "Unity"), ("blender/blender-original", "Blender")]),
         ("MACHINE LEARNING", [("pytorch/pytorch-original", "PyTorch"), ("tensorflow/tensorflow-original", "TensorFlow")])]
STACK_TITLE = "Tech stack — " + "; ".join(f"{g.title()}: {', '.join(n for _, n in items)}" for g, items in STACK)
# One-colour marks: black (Django: its dark green) with white cut-outs. Drawn as published on light; on dark the
# dark colour becomes the ink and the cut-outs the panel. Every other logo is full colour and is never recoloured.
ONE_COLOUR = {"rust/rust-original", "nextjs/nextjs-original", "django/django-plain", "github/github-original",
              "vercel/vercel-original", "threejs/threejs-original", "unity/unity-plain"}
NAMED = {"black": "#000000", "white": "#FFFFFF"}


def luminance(hex_colour: str) -> float:
    value = hex_colour.lstrip("#")
    value = "".join(c * 2 for c in value) if len(value) == 3 else value[:6]
    channels = [int(value[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


EXTRA = ROOT / "design" / "source" / "icons" / "extra"  # logos devicon lacks (see THIRD_PARTY_NOTICES.md)
COLOUR_KEYS = ("fill", "stroke", "stop-color", "color")


def on_dark(value: str, t: dict) -> str:
    """A one-colour mark's colour on the dark panel: its dark colour becomes the ink, its cut-outs the panel."""
    hex_colour = NAMED.get(value.lower(), value)
    if not re.fullmatch(r"#[0-9A-Fa-f]{3}(?:[0-9A-Fa-f]{3})?", hex_colour):
        return value  # gradients (url(#…)), none, currentColor: keep
    return t["ink"] if luminance(hex_colour) < 0.5 else t["bg"]


def strip_foreign(root) -> None:
    """Keep SVG elements only (drops editor metadata such as Inkscape's) and foreign attributes."""
    for parent in list(root.iter()):
        for child in list(parent):
            is_svg = str(child.tag).startswith("{" + SVG_NS + "}")
            if not is_svg or child.tag.endswith(("}metadata", "}title")):
                parent.remove(child)
    for el in root.iter():
        foreign = [k for k in el.attrib if k.startswith("{") and not k.startswith("{" + XLINK_NS + "}")]
        for key in foreign:
            el.attrib.pop(key)


def logo(name: str, x: float, y: float, size: float, t: dict, uid: str) -> str:
    """A logo as a nested <svg> with unique ids. Colours change only for a one-colour mark on the dark panel."""
    if name.startswith("extra/"):
        source = EXTRA / (name.removeprefix("extra/") + ".svg")
    else:
        source = DEVICON / (name + ".svg")
    root = ET.fromstring(source.read_text(encoding="utf-8"))
    strip_foreign(root)
    invert = name in ONE_COLOUR and luminance(t["bg"]) < 0.5
    ids = {el.get("id") for el in root.iter() if el.get("id")}
    for el in root.iter():
        if el.get("id"):
            el.set("id", f"{uid}-{el.get('id')}")
        for key, value in list(el.attrib.items()):
            for old in ids:
                value = value.replace(f"url(#{old})", f"url(#{uid}-{old})")
                if value == f"#{old}":
                    value = f"#{uid}-{old}"
            if invert and key in COLOUR_KEYS:
                value = on_dark(value, t)
            elif invert and key == "style":
                value = re.sub(r"(fill|stroke|stop-color)\s*:\s*([^;]+)",
                               lambda m: f"{m.group(1)}:{on_dark(m.group(2).strip(), t)}", value)
            el.set(key, value)
    if "viewBox" not in root.attrib:
        root.set("viewBox", f"0 0 {root.get('width', 128)} {root.get('height', 128)}")
    kept = {k: v for k, v in root.attrib.items() if k in ("viewBox", "preserveAspectRatio")}
    root.attrib.clear()
    root.attrib.update(kept)
    root.set("x", f"{x:.1f}")
    root.set("y", f"{y:.1f}")
    root.set("width", f"{size:.1f}")
    root.set("height", f"{size:.1f}")
    if invert:
        root.set("fill", t["ink"])  # paths without a fill are black by default
    return ET.tostring(root, encoding="unicode")


def item(name, label_text, x, y, size, t, uid):
    """One tool: its logo and its name. Returns the parts and the width used."""
    parts = [logo(name, x, y - size + 3, size, t, uid)]
    text_x = x + size + 9
    parts.append(p(ITEM, label_text, size * 0.7, text_x, y, t["ink"], -5))
    return parts, text_x - x + ts.measure(ITEM, label_text, size * 0.7, -5)


def balanced_lines(widths: list[float], gap: float, room: float) -> list[range]:
    """Split a group into the fewest lines that fit in `room`, with the same number of items on every line
    (the last may have fewer), so a wrapped group never leaves one or two items alone on its last line."""
    for lines in range(1, len(widths) + 1):
        per_line = math.ceil(len(widths) / lines)
        chunks = [range(s, min(s + per_line, len(widths))) for s in range(0, len(widths), per_line)]
        if all(sum(widths[i] for i in c) + gap * (len(c) - 1) <= room for c in chunks):
            return chunks
    return [range(i, i + 1) for i in range(len(widths))]


def stack(theme, mobile=False):
    t = THEMES[theme]
    if not mobile:
        w, m, size, gap, row_h = 1200, 48, 24, 30, 52
        parts = label_rule(t, w, m, "TECH STACK", m + 4)
        label_w, y = 230, 124
    else:
        w, m, size, gap, row_h = 600, 32, 28, 24, 50
        parts = label_rule(t, w, m, "TECH STACK", m + 6)
        label_w, y = 0, 124
    count = 0
    for group, items in STACK:
        if mobile:
            parts.append(p(MONO, group, 14, m, y, t["muted"], 140))
            y += 46
        else:
            parts.append(p(MONO, group, 12, m, y - 4, t["muted"], 160))
        widths = [item(name, label_text, 0, 0, size, t, "probe")[1] for name, label_text in items]
        for n, line in enumerate(balanced_lines(widths, gap, w - 2 * m - label_w)):
            x = m + label_w
            y += row_h if n else 0
            for i in line:
                name, label_text = items[i]
                drawn, _ = item(name, label_text, x, y, size, t, f"i{count}")
                parts += drawn
                x += widths[i] + gap
                count += 1
        y += row_h + (12 if mobile else 0)
    h = y - (8 if not mobile else 10)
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
