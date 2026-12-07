"""Rasterize SVG/HTML files with headless Chromium (Playwright).

python rasterize.py IN.svg OUT.png [--scale 2] [--width W --height H] [--dark] [--full]
An SVG is shown through <img>, exactly as GitHub shows README images (no scripts, no web fonts).
"""
import argparse
from pathlib import Path

from playwright.sync_api import sync_playwright


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("source")
    parser.add_argument("out")
    parser.add_argument("--scale", type=float, default=2)
    parser.add_argument("--width", type=int, default=0)
    parser.add_argument("--height", type=int, default=0)
    parser.add_argument("--dark", action="store_true")
    parser.add_argument("--full", action="store_true")
    parser.add_argument("--reduced-motion", action="store_true")
    parser.add_argument("--wait", type=int, default=400, help="ms to wait before the capture")
    args = parser.parse_args()
    source = Path(args.source).resolve()
    with sync_playwright() as p:
        browser = p.chromium.launch()
        if source.suffix == ".svg":
            import re
            head = source.read_text(encoding="utf-8")[:600]
            m = re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', head)
            w, h = (float(m.group(1)), float(m.group(2))) if m else (args.width, args.height)
            width, height = args.width or int(w), args.height or int(h)
            page = browser.new_page(viewport={"width": width, "height": height}, device_scale_factor=args.scale,
                                    color_scheme="dark" if args.dark else "light",
                                    reduced_motion="reduce" if args.reduced_motion else "no-preference")
            import tempfile
            wrapper = Path(tempfile.gettempdir()) / f"rasterize-{source.stem}.html"
            wrapper.write_text(f'<html><body style="margin:0;background:transparent">'
                               f'<img src="{source.as_uri()}" style="display:block;width:{width}px;height:{height}px">'
                               f'</body></html>', encoding="utf-8")
            page.goto(wrapper.as_uri())
        else:
            page = browser.new_page(viewport={"width": args.width or 1280, "height": args.height or 900},
                                    device_scale_factor=args.scale,
                                    color_scheme="dark" if args.dark else "light",
                                    reduced_motion="reduce" if args.reduced_motion else "no-preference")
            page.goto(source.as_uri())
        page.wait_for_timeout(args.wait)
        page.screenshot(path=args.out, full_page=args.full, omit_background=True)
        browser.close()


if __name__ == "__main__":
    main()
