"""Activity — a year of GitHub contributions drawn as a ridgeline terrain (SVG).

Data mapping (recorded in design/concept.md):
  week of the year   -> x (left = oldest)
  weekday            -> depth (Sunday at the back, Saturday at the front), one ridge line per weekday
  daily count        -> height. h = sqrt(count / max_count) * ridge height.
                        The square root keeps quiet days visible next to a 90-contribution day.
  each day           -> one pulse: a narrow bell curve (sigma = 0.32 week) centred on its own week.
                        Pulses are combined with max(), never summed, so no peak is taller than its day.
  intensity          -> colour from graphite to crimson to signal red along each ridge (same sqrt scale)
  total, active days, busiest day, period -> numeric labels (exact values, no smoothing)
No value is invented: an empty day is a flat line, and the labels state the source and period.
Motion (one 6 s loop, CSS only): a beam sweeps the year in 2.5 s; the ridges rise behind it, about a week at a
time, from their base lines to their full height, and the peak of every active day flashes as a point just
behind the beam (0.3 s). The ridges ease back down before the next sweep. The floor (base lines, day ticks, month
guides) stays still. Reduced motion (or #still) shows the still terrain without the lights.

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
    "dark": {"panel": "#0A0A0C", "ink": "#EDECE8", "muted": "#8E8D8A", "faint": "#2A2A31", "low": "#3A3A42",
             "mid": "#C81A2C", "high": "#FF5367", "fill": "#0A0A0C", "guide": "#24242B",
             "beam": "#FF5367", "glow": 0.9, "tip_core": "#FFE6EA", "tip_glow": "#FF5367"},
    "light": {"panel": "#FFFFFF", "ink": "#0A0A0C", "muted": "#6B6A67", "faint": "#DCDCDF", "low": "#B9B9BE",
              "mid": "#C81A2C", "high": "#8E1220", "fill": "#FFFFFF", "guide": "#E8E8EB",
              "beam": "#C81A2C", "glow": 0.35, "tip_core": "#E8203A", "tip_glow": "#FF4D63"},
}
SIGMA_WEEKS = 0.32
SAMPLES_PER_WEEK = 8
TIP_DELAY_S = 0.04  # a peak lights up just behind the beam ...
TIP_GLOW_S = 0.3    # ... and is dark again this many seconds later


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
    """Perspective for one terrain block: (week position, row, height) -> screen (x, y, scale).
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


def cuts(heights: list[float]) -> list[int]:
    """Where to cut one ridge into slices: about once a week, at the lowest sample within 3/8 week of each week
    boundary, so neighbouring slices (which move a moment apart) meet where the line is low or flat."""
    out = [0]
    reach = 3 * SAMPLES_PER_WEEK // 8
    for b in range(SAMPLES_PER_WEEK, len(heights) - 1, SAMPLES_PER_WEEK):
        window = range(max(b - reach, out[-1] + 1), min(b + reach, len(heights) - 2) + 1)
        out.append(min(window, key=lambda k: (heights[k], abs(k - b))))
    return out + [len(heights) - 1]


def terrain(grid, max_count, theme, *, x0, y0, width, depth, ridge_h, week_range, uid, window):
    """SVG elements for one terrain block. Rows are drawn back (Sunday) to front (Saturday) so each ridge's
    fill hides the rows behind it. Each ridge is cut into slices of about a week (fill and line apart, so the
    day ticks sit between them) that rise from the base line when the beam reaches them; each active day's
    peak then lights up (drawn with its row, so the ridges in front hide the lights behind them)."""
    w_from, w_to = week_range
    weeks = grid[w_from:w_to]
    n_weeks = len(weeks)
    project = projector(x0, y0, width, depth, n_weeks)
    x_start, x_end = project(-0.5, 6)[0], project(n_weeks - 0.5, 6)[0]
    span = max(x_end - x_start, 1)
    parts, defs, origins = [], [], []

    def arrival(x):  # when the beam reaches screen x
        return window[0] + (x - x_start) / span * (window[1] - window[0])

    for row in range(7):
        values = [week[row] for week in weeks]
        samples = ridge(values, max_count, ridge_h)
        pts = [project(x, row, h)[:2] for x, h in samples]
        base_y = project(0, row)[1]
        grad = f"g{uid}{row}"
        stops = []
        for i, v in enumerate(values):
            t = math.sqrt((v or 0) / max_count)
            stops.append(f'<stop offset="{(i + 0.5) / len(values):.4f}" stop-color="{ramp(theme, t)}"/>')
        x_left, x_right = project(-0.5, row)[0], project(len(values) - 0.5, row)[0]
        defs.append(f'<linearGradient id="{grad}" gradientUnits="userSpaceOnUse" x1="{x_left:.1f}" x2="{x_right:.1f}" '
                    f'y1="0" y2="0">{"".join(stops)}</linearGradient>')
        origin = f"o{uid}{row}"  # every slice of this row scales about the row's base line
        origins.append(f".{origin}{{transform-origin:0 {base_y:.1f}px}}")
        width_px = 0.9 + 0.6 * project(0, row)[2]
        # the sample at the centre of week i is the peak of that day: k = (i + 0.5) * SAMPLES_PER_WEEK
        peaks = {(2 * i + 1) * SAMPLES_PER_WEEK // 2: i for i, v in enumerate(values) if v}
        fills, lines = [], []
        bounds = cuts([h for _, h in samples])
        for a, b in zip(bounds, bounds[1:]):
            seg = pts[a:b + 1]
            at = arrival((seg[0][0] + seg[-1][0]) / 2)
            line = "M" + "L".join(f"{px:.1f},{py:.1f}" for px, py in seg)
            area = line + f"L{seg[-1][0]:.1f},{base_y + 0.5:.1f}L{seg[0][0]:.1f},{base_y + 0.5:.1f}Z"
            start = f'<g class="rise {origin}" style="animation-delay:{at:.2f}s">'
            fills.append(f'{start}<path d="{area}" fill="{theme["fill"]}"/></g>')
            # the lights ride on their slice, so they stay on the peak while it moves
            tips = "".join(f'<circle class="tip" style="animation-delay:{arrival(pts[k][0]) + TIP_DELAY_S:.2f}s" '
                           f'cx="{pts[k][0]:.1f}" cy="{pts[k][1]:.1f}" r="4" fill="url(#tip)"/>'
                           for k in sorted(peaks) if a <= k < b)
            lines.append(f'{start}<path d="{line}" fill="none" stroke="url(#{grad})" stroke-width="{width_px:.2f}" '
                         f'stroke-linejoin="round" stroke-linecap="round"/>{tips}</g>')
        parts += fills
        # the floor of this row stays still: its base line, and day ticks that keep the calendar readable
        parts.append(f'<path d="M{pts[0][0]:.1f},{base_y:.1f}L{pts[-1][0]:.1f},{base_y:.1f}" stroke="{theme["guide"]}" '
                     f'stroke-width="{width_px:.2f}"/>')
        for i, v in enumerate(values):
            if v is None:
                continue
            px, py, scale = project(i, row)
            parts.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="{0.6 + 0.5 * scale:.2f}" fill="{theme["faint"]}"/>')
        parts += lines
    return parts, defs, "".join(origins), project, (x_start, x_end)


def label(face, text, size, x, y, fill, tracking=0, anchor="start", opacity=1.0):
    d = ts.text_path(face, text, size, x, y, tracking=tracking, anchor=anchor)
    op = f' fill-opacity="{opacity}"' if opacity < 1 else ""
    return f'<path fill="{fill}"{op} d="{d}"/>'


LOOP_S = 6.0
SWEEP_S = (0.15, 2.65)  # the beam crosses the year between these seconds of the loop


# Each step of a keyframe set has its own easing: the rise decelerates into a slight overshoot and settles;
# the return accelerates and decelerates (ease-in-out) over a longer time, so neither end starts abruptly.
EASE_OUT = "cubic-bezier(.22,.8,.32,1)"
EASE_IN_OUT = "cubic-bezier(.45,0,.55,1)"


def motion_css() -> str:
    loop = f"{LOOP_S}s"
    return ("@keyframes lift{"
            f"0%{{transform:scaleY(.02);opacity:0;animation-timing-function:{EASE_OUT}}}"
            "4%{opacity:1}"  # fully visible early, so a light that rides on the slice is not dimmed
            f"11%{{transform:scaleY(1.03);opacity:1;animation-timing-function:{EASE_IN_OUT}}}"
            "17%{transform:scaleY(1)}"
            f"76%{{transform:scaleY(1);opacity:1;animation-timing-function:{EASE_IN_OUT}}}"
            "96%,100%{transform:scaleY(.02);opacity:0}}"
            ".rise{transform-box:view-box;animation:lift " + loop + " linear infinite backwards}"
            "@keyframes tip{"  # a quick flash: bright within a quarter of TIP_GLOW_S, then fading out
            f"0%{{opacity:0;transform:scale(.5);animation-timing-function:{EASE_OUT}}}"
            f"{TIP_GLOW_S / 4 / LOOP_S * 100:.2f}%{{opacity:1;transform:scale(1);animation-timing-function:{EASE_IN_OUT}}}"
            f"{TIP_GLOW_S / LOOP_S * 100:.2f}%,100%{{opacity:0;transform:scale(.7)}}}}"
            ".tip{opacity:0;transform-box:fill-box;transform-origin:50% 50%;animation:tip " + loop
            + " linear infinite backwards}")


STILL = (".rise,.beam,.tip{animation:none!important}"
         ".rise{transform:none!important;opacity:1!important}.beam,.tip{opacity:0!important}")
# Two ways to get the still image: the viewer's reduced-motion setting (honoured when the SVG is a document),
# and the URL fragment #still (honoured in <img> too), which the README uses for reduced motion.
REDUCED_MOTION_CSS = ("@media (prefers-reduced-motion:reduce){" + STILL + "}"
                      + "svg:target " + STILL.replace(",.", ",svg:target .").replace("}.", "}svg:target ."))


def beam_layer(index, theme, x_start, x_end, y_top, y_bottom, window):
    """A glowing beam that sweeps one terrain block during `window` (seconds of the loop)."""
    span = x_end - x_start
    w0, w1 = (w / LOOP_S * 100 for w in window)
    name = f"beam{index}"
    css = (f"@keyframes {name}{{0%,{w0:.2f}%{{opacity:0;transform:translateX(0)}}{w0 + 0.6:.2f}%{{opacity:1}}"
           f"{w1 - 0.6:.2f}%{{opacity:1}}{w1:.2f}%,100%{{opacity:0;transform:translateX({span:.0f}px)}}}}"
           f".{name}{{opacity:0;animation:{name} {LOOP_S}s linear infinite}}")
    group = (f'<g class="beam {name}"><rect x="{x_start - 70:.1f}" y="{y_top:.1f}" width="72" height="{y_bottom - y_top:.1f}" '
             f'fill="url(#beamhalo)"/><rect x="{x_start - 1:.1f}" y="{y_top:.1f}" width="2" height="{y_bottom - y_top:.1f}" '
             f'fill="url(#beamcore)" filter="url(#glow)"/></g>')
    return css, group


def shared_defs(theme) -> str:
    beam = theme["beam"]
    return ('<filter id="glow" x="-20%" y="-60%" width="140%" height="220%"><feGaussianBlur stdDeviation="2.6" result="b"/>'
            f'<feComponentTransfer in="b" result="g"><feFuncA type="linear" slope="{theme["glow"]}"/></feComponentTransfer>'
            '<feMerge><feMergeNode in="g"/><feMergeNode in="SourceGraphic"/></feMerge></filter>'
            f'<linearGradient id="beamhalo" x1="0" x2="1" y1="0" y2="0"><stop offset="0" stop-color="{beam}" stop-opacity="0"/>'
            f'<stop offset="1" stop-color="{beam}" stop-opacity="0.28"/></linearGradient>'
            f'<linearGradient id="beamcore" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="{beam}" stop-opacity="0"/>'
            f'<stop offset="0.25" stop-color="{beam}"/><stop offset="0.75" stop-color="{beam}"/>'
            f'<stop offset="1" stop-color="{beam}" stop-opacity="0"/></linearGradient>'
            # a peak's light: a bright point with a soft halo
            f'<radialGradient id="tip"><stop offset="0" stop-color="{theme["tip_core"]}"/>'
            f'<stop offset="0.3" stop-color="{theme["tip_core"]}"/>'
            f'<stop offset="0.45" stop-color="{theme["tip_glow"]}" stop-opacity="0.75"/>'
            f'<stop offset="1" stop-color="{theme["tip_glow"]}" stop-opacity="0"/></radialGradient>')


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
    ink, muted = theme["ink"], theme["muted"]

    if not mobile:
        W, H, m = 1200, 600, 64
        blocks = [dict(x0=m + 44, y0=300, width=W - 2 * m - 60, depth=182, ridge_h=168, week_range=(0, len(grid)))]
    else:
        W, H, m = 600, 960, 32
        half = math.ceil(len(grid) / 2)
        blocks = [dict(x0=m + 30, y0=340, width=W - 2 * m - 34, depth=128, ridge_h=124, week_range=(0, half)),
                  dict(x0=m + 30, y0=680, width=W - 2 * m - 34, depth=128, ridge_h=124, week_range=(half, len(grid)))]

    body, defs, overlay, css = [], [], [], [motion_css()]
    sweep = (SWEEP_S[1] - SWEEP_S[0]) / len(blocks)
    for n, block in enumerate(blocks):
        n_weeks = block["week_range"][1] - block["week_range"][0]
        window = (SWEEP_S[0] + n * sweep, SWEEP_S[0] + (n + 1) * sweep)
        project = projector(block["x0"], block["y0"], block["width"], block["depth"], n_weeks)
        months = [(w, name) for w, name in month_ticks(days, block["week_range"][0]) if 0 <= w < n_weeks]
        # month guides run from the front row to the back row and converge with the perspective
        for week, _ in months:
            (fx, fy, _), (bx, by, _) = project(week - 0.5, 6), project(week - 0.5, 0)
            body.append(f'<line x1="{fx:.1f}" y1="{fy:.1f}" x2="{bx:.1f}" y2="{by:.1f}" stroke="{theme["guide"]}" stroke-width="0.8"/>')
        parts, d, origins, _, (x_start, x_end) = terrain(grid, max_count, theme, uid=f"b{n}", window=window, **block)
        body += parts
        defs += d
        css.append(origins)
        beam_css, beam = beam_layer(n, theme, x_start, x_end, block["y0"] - block["ridge_h"] * BACK_SCALE,
                                    project(0, 6)[1] + 4, window)
        css.append(beam_css)
        overlay.append(beam)
        front_y = project(0, 6)[1] + 24
        for week, name in months:
            body.append(label(mono, name, 10 if not mobile else 11, project(week - 0.5, 6)[0] + 4, front_y, muted, 80))
        for row, name in ((0, "SUN"), (6, "SAT")):
            x, y, _ = project(-0.5, row)
            body.append(label(mono, name, 9 if not mobile else 10, x - 8, y + 3, muted, 60, anchor="end", opacity=0.8))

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

    return (f'<svg xmlns="http://www.w3.org/2000/svg" id="still" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img">'
            f"<title>Activity: {data['total']} contributions in the last 12 months ({period}), {active} active days, busiest day {peak['count']} on {peak['date']}</title>"
            f'<style>{"".join(css)}{REDUCED_MOTION_CSS}</style><defs>{shared_defs(theme)}{"".join(defs)}</defs>'
            f'<rect width="{W}" height="{H}" fill="{theme["panel"]}"/>'
            + "".join(head) + "".join(body) + "".join(overlay) + "</svg>")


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
