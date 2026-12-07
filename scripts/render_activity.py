"""Activity — a year of GitHub contributions drawn as a ridgeline terrain (SVG).

Data mapping (recorded in design/concept.md):
  week of the year   -> x (left = oldest)
  weekday            -> depth (Sunday at the back, Saturday at the front)
  daily count        -> height. h = sqrt(count / max_count) * RIDGE_HEIGHT.
                        The square root keeps quiet days visible next to a 90-contribution day.
  each day           -> one pulse: a narrow bell curve (sigma = 0.32 week) centred on its own week.
                        Pulses are combined with max(), never summed, so no peak is taller than its day.
  intensity          -> colour from graphite to crimson to signal red along each ridge (same sqrt scale)
  total, active days, peak, period -> numeric labels (exact values, no smoothing)
No value is invented: an empty day is a flat line, and the labels state the source and period.

python render_activity.py DATA.json OUT_DIR [--updated YYYY-MM-DD]   (the daily job uses update_activity.py)
writes activity-dark.svg, activity-light.svg, activity-dark-mobile.svg, activity-light-mobile.svg
"""
from __future__ import annotations

import argparse
import json
import math
from datetime import date
from pathlib import Path

import typeset as ts
from validate import validate_activity

THEMES = {
    "dark": {"bg": "#0A0A0C", "panel": "#0A0A0C", "ink": "#EDECE8", "muted": "#8E8D8A", "faint": "#2A2A31",
             "low": "#3A3A42", "mid": "#C81A2C", "high": "#FF5367", "fill": "#0A0A0C", "guide": "#24242B"},
    "light": {"bg": "#FFFFFF", "panel": "#FFFFFF", "ink": "#0A0A0C", "muted": "#6B6A67", "faint": "#DCDCDF",
              "low": "#B9B9BE", "mid": "#C81A2C", "high": "#8E1220", "fill": "#FFFFFF", "guide": "#E8E8EB"},
}
SIGMA_WEEKS = 0.32
SAMPLES_PER_WEEK = 8


def load(path: Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    validate_activity(data)
    return data


def weeks_grid(days: list[dict]) -> list[list[int | None]]:
    """53-ish columns of 7 weekdays; None where the calendar has no day (first/last partial week)."""
    first = date.fromisoformat(days[0]["date"])
    offset = days[0]["weekday"]
    n_weeks = math.ceil((offset + len(days)) / 7)
    grid = [[None] * 7 for _ in range(n_weeks)]
    for d in days:
        index = (date.fromisoformat(d["date"]) - first).days + offset
        grid[index // 7][index % 7] = d["count"]
    return grid


def ridge(values: list[int | None], max_count: int, height: float) -> list[tuple[float, float]]:
    """(week position, height) samples of one weekday row: max of one bell pulse per day."""
    n = len(values)
    out = []
    for k in range(n * SAMPLES_PER_WEEK + 1):
        x = k / SAMPLES_PER_WEEK - 0.5
        h = 0.0
        for i, v in enumerate(values):
            if not v:
                continue
            amp = math.sqrt(v / max_count) * height
            h = max(h, amp * math.exp(-0.5 * ((x - i) / SIGMA_WEEKS) ** 2))
        out.append((x, h))
    return out


def mix(a: str, b: str, t: float) -> str:
    ca = [int(a[i:i + 2], 16) for i in (1, 3, 5)]
    cb = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * t):02X}" for x, y in zip(ca, cb))


def ramp(theme: dict, t: float) -> str:
    return mix(theme["low"], theme["mid"], t / 0.6) if t < 0.6 else mix(theme["mid"], theme["high"], (t - 0.6) / 0.4)


BACK_SCALE = 0.5  # a row at the back is drawn at half the front row's size


def projector(x0, y0, width, depth, n_weeks):
    """Perspective for one terrain block: (week position, row, height) -> screen (x, y).
    Row 0 (Sunday) is at the back on y0, row 6 (Saturday) at the front on y0 + depth."""
    distance = depth / (1 - BACK_SCALE)
    horizon = y0 + depth - distance
    cx = x0 + width / 2
    dx = width / n_weeks

    def project(week_pos, row, height=0.0):
        z_back, z_front = 1 / BACK_SCALE, 1.0
        z = z_back + (z_front - z_back) * row / 6
        scale = 1 / z
        base_y = horizon + distance * scale
        x_flat = x0 + (week_pos + 0.5) * dx
        return cx + (x_flat - cx) * scale, base_y - height * scale, scale

    return project


def terrain(grid, max_count, theme, *, x0, y0, width, depth, ridge_h, week_range, uid):
    """SVG elements for one terrain block. Rows are drawn back (Sunday) to front (Saturday) so each
    ridge's fill hides the rows behind it."""
    w_from, w_to = week_range
    weeks = grid[w_from:w_to]
    project = projector(x0, y0, width, depth, len(weeks))
    parts, defs, peaks = [], [], []
    for row in range(7):
        values = [week[row] for week in weeks]
        pts = [project(x, row, h)[:2] for x, h in ridge(values, max_count, ridge_h)]
        base_y = project(0, row)[1]
        line = "M" + " L".join(f"{px:.1f},{py:.1f}" for px, py in pts)
        area = line + f" L{pts[-1][0]:.1f},{base_y + 0.5:.1f} L{pts[0][0]:.1f},{base_y + 0.5:.1f} Z"
        grad = f"g{uid}{row}"
        stops = []
        for i, v in enumerate(values):
            t = math.sqrt((v or 0) / max_count)
            stops.append(f'<stop offset="{(i + 0.5) / len(values):.4f}" stop-color="{ramp(theme, t)}"/>')
        x_left, x_right = project(-0.5, row)[0], project(len(values) - 0.5, row)[0]
        defs.append(f'<linearGradient id="{grad}" gradientUnits="userSpaceOnUse" x1="{x_left:.1f}" x2="{x_right:.1f}" '
                    f'y1="0" y2="0">{"".join(stops)}</linearGradient>')
        parts.append(f'<path d="{area}" fill="{theme["fill"]}"/>')
        # day ticks on the base line: the calendar stays readable where nothing happened
        for i, v in enumerate(values):
            if v is None:
                continue
            px, py, scale = project(i, row)
            parts.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="{0.6 + 0.5 * scale:.2f}" fill="{theme["faint"]}"/>')
            if v:
                peaks.append((px, project(i, row, math.sqrt(v / max_count) * ridge_h)[1], v))
        width_px = 0.9 + 0.6 * project(0, row)[2]
        parts.append(f'<path d="{line}" fill="none" stroke="url(#{grad})" stroke-width="{width_px:.2f}" stroke-linejoin="round"/>')
    return parts, defs, peaks, project


def label(face, text, size, x, y, fill, tracking=0, anchor="start", opacity=1.0):
    d = ts.text_path(face, text, size, x, y, tracking=tracking, anchor=anchor)
    op = f' fill-opacity="{opacity}"' if opacity < 1 else ""
    return f'<path fill="{fill}"{op} d="{d}"/>'


def scan_layer(peaks, theme, x_start, x_end, y_top, y_bottom, duration=9.0):
    """A vertical scan line sweeps the year; each active day flashes as the line passes it."""
    span = x_end - x_start
    css = (f"@keyframes scan{{from{{transform:translateX(0)}}to{{transform:translateX({span:.0f}px)}}}}"
           f"@keyframes ping{{0%,100%{{opacity:0}}2%{{opacity:1}}14%{{opacity:0}}}}"
           f".scan{{animation:scan {duration}s linear infinite}}"
           f".ping{{opacity:0;animation:ping {duration}s linear infinite}}"
           "@media (prefers-reduced-motion:reduce){.scan,.ping{animation:none}.scan{opacity:0}}")
    parts = [f'<g class="scan"><line x1="{x_start:.1f}" y1="{y_top:.1f}" x2="{x_start:.1f}" y2="{y_bottom:.1f}" '
             f'stroke="{theme["high"]}" stroke-width="1" stroke-opacity="0.85"/>'
             f'<rect x="{x_start - 24:.1f}" y="{y_top:.1f}" width="24" height="{y_bottom - y_top:.1f}" fill="url(#scanfade)"/></g>']
    for cx, top, _ in peaks:
        delay = (cx - x_start) / span * duration
        parts.append(f'<circle class="ping" style="animation-delay:{delay:.2f}s" cx="{cx:.1f}" cy="{top:.1f}" r="2.2" fill="{theme["high"]}"/>')
    defs = (f'<linearGradient id="scanfade" x1="0" x2="1" y1="0" y2="0"><stop offset="0" stop-color="{theme["high"]}" stop-opacity="0"/>'
            f'<stop offset="1" stop-color="{theme["high"]}" stop-opacity="0.18"/></linearGradient>')
    return css, parts, defs


def month_ticks(days, grid_offset_weeks=0):
    first = date.fromisoformat(days[0]["date"])
    offset = days[0]["weekday"]
    ticks, seen = [], set()
    for d in days:
        day = date.fromisoformat(d["date"])
        if day.day <= 7 and (day.year, day.month) not in seen:
            seen.add((day.year, day.month))
            week = ((day - first).days + offset) // 7 - grid_offset_weeks
            ticks.append((week, day.strftime("%b").upper()))
    return ticks


def render(data: dict, theme_name: str, updated: str, mobile: bool) -> str:
    theme = THEMES[theme_name]
    days = data["days"]
    grid = weeks_grid(days)
    counts = [d["count"] for d in days]
    max_count = max(max(counts), 1)
    active = sum(1 for c in counts if c)
    peak = max(days, key=lambda d: d["count"])
    period = f'{days[0]["date"]} — {days[-1]["date"]}'
    mono, mono_m = ts.MONO, ts.MONO_MEDIUM
    display = ts.WIDE.with_axes(wdth=125, wght=800)
    title_face = ts.WIDE.with_axes(wdth=112, wght=600)
    ink, muted = theme["ink"], theme["muted"]

    if not mobile:
        W, H, m = 1200, 600, 64
        blocks = [dict(x0=m + 44, y0=300, width=W - 2 * m - 60, depth=182, ridge_h=168, week_range=(0, len(grid)))]
    else:
        W, H, m = 600, 960, 32
        half = math.ceil(len(grid) / 2)
        blocks = [dict(x0=m + 30, y0=392, width=W - 2 * m - 34, depth=120, ridge_h=118, week_range=(0, half)),
                  dict(x0=m + 30, y0=726, width=W - 2 * m - 34, depth=120, ridge_h=118, week_range=(half, len(grid)))]

    body, defs, all_peaks = [], [], []
    x_min, x_max = 1e9, -1e9
    for n, block in enumerate(blocks):
        n_weeks = block["week_range"][1] - block["week_range"][0]
        project = projector(block["x0"], block["y0"], block["width"], block["depth"], n_weeks)
        months = [(w, name) for w, name in month_ticks(days, block["week_range"][0]) if 0 <= w < n_weeks]
        # month guides run from the front row to the back row and converge with the perspective
        for week, _ in months:
            (fx, fy, _), (bx, by, _) = project(week - 0.5, 6), project(week - 0.5, 0)
            body.append(f'<line x1="{fx:.1f}" y1="{fy:.1f}" x2="{bx:.1f}" y2="{by:.1f}" stroke="{theme["guide"]}" stroke-width="0.8"/>')
        parts, d, peaks, _ = terrain(grid, max_count, theme, uid=f"b{n}", **block)
        body += parts
        defs += d
        all_peaks += peaks
        front_y = project(0, 6)[1] + 24
        for week, name in months:
            body.append(label(mono, name, 10 if not mobile else 11, project(week - 0.5, 6)[0] + 4, front_y, muted, 80))
        for row, name in ((0, "SUN"), (6, "SAT")):
            x, y, _ = project(-0.5, row)
            body.append(label(mono, name, 9 if not mobile else 10, x - 8, y + 3, muted, 60, anchor="end", opacity=0.8))
        x_min, x_max = min(x_min, project(-0.5, 6)[0]), max(x_max, project(n_weeks - 0.5, 6)[0])
    top = blocks[0]["y0"] - blocks[0]["ridge_h"] * BACK_SCALE
    bottom = projector(blocks[-1]["x0"], blocks[-1]["y0"], blocks[-1]["width"], blocks[-1]["depth"], 1)(0, 6)[1] + 4
    scan_css, scan_parts, scan_defs = scan_layer(all_peaks, theme, x_min, x_max, top, bottom)
    if mobile:
        scan_parts = []  # two stacked blocks: a single sweep would read as noise on a phone
        scan_css = ""

    head = []
    head.append(label(mono_m, "ACTIVITY", 12, m, m + 4, ink, 200))
    head.append(label(mono, "LAST 12 MONTHS", 11, W - m, m + 4, muted, 160, anchor="end"))
    head.append(f'<line x1="{m}" y1="{m + 18}" x2="{W - m}" y2="{m + 18}" stroke="{ink}" stroke-opacity="0.16"/>')
    big = 64 if not mobile else 60
    head.append(label(display, f"{data['total']:,}", big, m - 3, m + 96, ink, 0))
    head.append(label(mono_m, "CONTRIBUTIONS", 12 if not mobile else 14, m, m + 122 + (0 if not mobile else 4), theme["mid"], 200))
    if not mobile:
        head.append(label(mono, f"{active} ACTIVE DAYS", 11, W - m, m + 78, ink, 160, anchor="end"))
        head.append(label(mono, f"BUSIEST DAY  {peak['count']}  ·  {peak['date']}", 11, W - m, m + 98, muted, 120, anchor="end"))
    else:
        head.append(label(mono, f"{active} ACTIVE DAYS  ·  BUSIEST DAY {peak['count']} ({peak['date']})", 12, m, m + 156, muted, 40))
    foot_y = H - m + 10
    head.append(label(mono, f"{period}  ·  UPDATED {updated}", 9.5 if not mobile else 11, m, foot_y, muted, 90))

    style = f"<style>{scan_css}</style>" if scan_css else ""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img">'
            f"<title>Activity: {data['total']} contributions in the last 12 months ({period}), {active} active days, busiest day {peak['count']} on {peak['date']}</title>"
            f'{style}<defs>{"".join(defs)}{scan_defs}</defs>'
            f'<rect width="{W}" height="{H}" fill="{theme["panel"]}"/>'
            + "".join(head) + "".join(body) + "".join(scan_parts) + "</svg>")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("data", type=Path)
    parser.add_argument("out_dir", type=Path)
    parser.add_argument("--updated", help="date shown as UPDATED (default: the last day in the data)")
    args = parser.parse_args()
    data = load(args.data)
    args.updated = args.updated or data["days"][-1]["date"]
    args.out_dir.mkdir(parents=True, exist_ok=True)
    for theme in THEMES:
        for mobile in (False, True):
            name = f"activity-{theme}{'-mobile' if mobile else ''}.svg"
            (args.out_dir / name).write_text(render(data, theme, args.updated, mobile), encoding="utf-8")
            print(name, (args.out_dir / name).stat().st_size)


if __name__ == "__main__":
    main()
