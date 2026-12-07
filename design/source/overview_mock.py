"""Overview review: the README placed into the real github.com/Akabeko-1460 page, as a logged-out visitor sees it.

Nothing is written to GitHub. The live profile page is opened in headless Chromium, the README box
(GitHub's own markup) is inserted before Pinned, and every asset is inlined as a data: URI (the
page's CSP allows data: images). The README body is GitHub's own rendering of README.md from the
Markdown API (design/mockups/readme-rendered.html). Avatar, name, bio, pinned cards, contribution
graph and activity overview are the real, current ones.

python overview_mock.py            -> design/previews/overview-{before,after}-{desktop,mobile}-{dark,light}.png
"""
import base64
import mimetypes
import re
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
PREVIEWS = ROOT / "design" / "previews"
URL = "https://github.com/Akabeko-1460"

BOX = """<div class="Box tmp-mt-4 profile-readme" id="crimson-signal-readme"><div class="Box-body tmp-p-4">
<div class="d-flex flex-justify-between"><div class="text-mono text-small tmp-mb-3">
<a href="/Akabeko-1460/Akabeko-1460" class="no-underline Link--primary">Akabeko-1460</a><span class="color-fg-muted d-inline-block" style="padding:0px 2px;">/</span>README<span class="color-fg-muted">.md</span>
</div></div>
<article class="markdown-body entry-content container-lg f5" itemprop="text">{readme}</article></div></div>"""

DEVICES = {
    "desktop": dict(viewport={"width": 1280, "height": 900}, device_scale_factor=1),
    "mobile": dict(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True),
}


def inline_assets(html: str) -> str:
    def data_uri(path: str) -> str:
        file = ROOT / path
        mime = mimetypes.guess_type(file.name)[0] or ("image/webp" if file.suffix == ".webp" else "image/svg+xml")
        return f"data:{mime};base64," + base64.b64encode(file.read_bytes()).decode()
    return re.sub(r'(src|srcset)="(assets/[^"]+)"', lambda m: f'{m.group(1)}="{data_uri(m.group(2))}"', html)


def main():
    readme = inline_assets((ROOT / "design" / "mockups" / "readme-rendered.html").read_text(encoding="utf-8"))
    PREVIEWS.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for device, options in DEVICES.items():
            for theme in ("dark", "light"):
                context = browser.new_context(color_scheme=theme, **options)
                page = context.new_page()
                page.goto(URL, wait_until="networkidle")
                page.screenshot(path=str(PREVIEWS / f"overview-before-{device}-{theme}.png"), full_page=True)
                result = page.evaluate("""(box) => {
                    const holder = document.querySelector('turbo-frame#user-profile-frame > div.position-relative');
                    if (!holder) return {error: 'profile frame not found'};
                    holder.insertAdjacentHTML('afterbegin', box);
                    return {inserted: true};
                }""", BOX.format(readme=readme))
                if "error" in result:
                    raise SystemExit(result["error"])
                page.wait_for_timeout(2500)
                info = page.evaluate("""() => {
                    const a = document.querySelector('#crimson-signal-readme article').getBoundingClientRect();
                    const pinned = [...document.querySelectorAll('h2')].find(h => h.textContent.includes('Pinned'));
                    const graph = [...document.querySelectorAll('h2')].find(h => /contributions in the last year/.test(h.textContent));
                    const broken = [...document.querySelectorAll('#crimson-signal-readme img')].filter(i => i.offsetParent && !(i.complete && i.naturalWidth)).length;
                    return {readmeWidth: Math.round(a.width), readmeHeight: Math.round(a.height),
                            pinnedY: pinned ? Math.round(pinned.getBoundingClientRect().top + scrollY) : null,
                            graphY: graph ? Math.round(graph.getBoundingClientRect().top + scrollY) : null,
                            pageHeight: document.documentElement.scrollHeight, brokenImages: broken,
                            overflow: document.documentElement.scrollWidth > document.documentElement.clientWidth};
                }""")
                page.screenshot(path=str(PREVIEWS / f"overview-after-{device}-{theme}.png"), full_page=True)
                print(device, theme, info)
                context.close()
        browser.close()


if __name__ == "__main__":
    main()
