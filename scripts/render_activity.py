"""Activity — a year of GitHub contributions drawn as one 3D terrain (SVG).

Data mapping (recorded in design/concept.md):
  week of the year   -> x (left = oldest)
  weekday            -> depth (Sunday at the back, Saturday at the front)
  daily count        -> a hill. Each day adds a smooth bump sqrt(count / max_count) at its (week, weekday),
                        spread by a Gaussian (sigma 1.5 weeks across, 1.4 days in depth); the bumps add up into
                        one surface, which is scaled so the highest point reaches the full height. Around the year
                        the ground runs on for two weeks on each side and one day at the back and front, where
                        the hills fall smoothly to the floor. The terrain therefore shows where activity
                        concentrates; it is smoothed, not a bar per day.
  height             -> colour (dim crimson to white-hot) and light: every facet is shaded by its slope.
  total, active days, busiest day, period -> numeric labels (exact values, no smoothing)
Motion (one 6 s loop, CSS only): a beam sweeps the year in 2.5 s and the terrain rises behind it, two weeks
at a time, to its full height; it settles before the next sweep. Reduced motion (or #still) shows it still.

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
    "dark": {"panel": "#0A0A0C", "ink": "#EDECE8", "muted": "#8E8D8A", "mid": "#E8203A", "high": "#FF5367",
             "brighter": 1,  # up the ramp is brighter
             # colour by height (0 = flat, 1 = the highest point): crimson to white-hot
             "ramp": [(0.0, "#1A0E12"), (0.2, "#5A0A18"), (0.45, "#B0122A"), (0.7, "#F0304A"), (0.88, "#FF7486"),
                      (1.0, "#FFD9DE")],
             "line": [(0.0, "#2A1C22"), (0.2, "#6E1626"), (0.45, "#D82840"), (0.7, "#FF6074"), (1.0, "#FFF0F2")],
             "glow": 0.9, "floor": 0.16},
    "light": {"panel": "#FFFFFF", "ink": "#0A0A0C", "muted": "#6B6A67", "mid": "#E01E36", "high": "#C81A2C",
              "brighter": -1,  # down the ramp is brighter
              "ramp": [(0.0, "#FDF5F6"), (0.2, "#F9C4CB"), (0.45, "#F2687A"), (0.7, "#DE1F38"), (1.0, "#930B22")],
              "line": [(0.0, "#F0E2E5"), (0.2, "#EFA0AB"), (0.45, "#E2425A"), (0.7, "#B3122A"), (1.0, "#66061A")],
              "glow": 0.35, "floor": 0.07},
}
SIGMA_X_WEEKS = 1.5   # how far one day's hill spreads across weeks
SIGMA_Y_DAYS = 1.4    # and across weekdays (depth)
PAD_WEEKS = 2         # ground beyond the year on the left and right ...
PAD_DAYS = 1          # ... and behind Sunday and in front of Saturday, where the hills fall to the floor
X_STEP = 1 / 2        # surface sampling: two facets per week ...
Y_STEP = 1 / 2        # ... and two per weekday
CHUNK_WEEKS = 2       # the terrain rises in slices of this many weeks
LIGHT = (-0.6, 0.5, 0.62)  # light from the upper left, in front of the terrain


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


def smoothstep(t: float) -> float:
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)


def heightfield(weeks: list[list[int | None]], max_count: int):
    """Sample points (xs in weeks, ys in weekdays, both with the padding) and the normalised height H[y][x]."""
    n_weeks = len(weeks)
    x_lo, x_hi = -0.5 - PAD_WEEKS, n_weeks - 0.5 + PAD_WEEKS
    y_lo, y_hi = -PAD_DAYS, 6 + PAD_DAYS
    xs = [x_lo + k * X_STEP for k in range(round((x_hi - x_lo) / X_STEP) + 1)]
    ys = [y_lo + j * Y_STEP for j in range(round((y_hi - y_lo) / Y_STEP) + 1)]
    height = [[0.0] * len(xs) for _ in ys]
    for w, week in enumerate(weeks):
        for d, count in enumerate(week):
            if not count:
                continue
            amp = math.sqrt(count / max_count)
            across = [(ix, math.exp(-0.5 * ((x - w) / SIGMA_X_WEEKS) ** 2)) for ix, x in enumerate(xs)
                      if abs(x - w) <= 3.5 * SIGMA_X_WEEKS]
            deep = [(iy, math.exp(-0.5 * ((y - d) / SIGMA_Y_DAYS) ** 2)) for iy, y in enumerate(ys)
                    if abs(y - d) <= 3.5 * SIGMA_Y_DAYS]
            for iy, wy in deep:
                row = height[iy]
                for ix, wx in across:
                    row[ix] += amp * wx * wy
    top = max(max(row) for row in height) or 1.0

    def taper(v, lo, hi, pad):  # 1 over the year, easing to 0 at the outer edge of the padding
        outside = max(lo - v, v - hi, 0.0)
        return smoothstep(1 - outside / pad)

    tx = [taper(x, -0.5, n_weeks - 0.5, PAD_WEEKS) for x in xs]
    ty = [taper(y, 0, 6, PAD_DAYS) for y in ys]
    return xs, ys, [[h / top * tx[ix] * ty[iy] for ix, h in enumerate(row)] for iy, row in enumerate(height)]


def mix(a: str, b: str, t: float) -> str:
    ca = [int(a[i:i + 2], 16) for i in (1, 3, 5)]
    cb = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * t):02X}" for x, y in zip(ca, cb))


def ramp(stops: list[tuple[float, str]], t: float) -> str:
    """Colour at position t of a multi-stop ramp (t is clamped to 0..1)."""
    t = min(max(t, stops[0][0]), stops[-1][0])
    for (t0, c0), (t1, c1) in zip(stops, stops[1:]):
        if t <= t1:
            return mix(c0, c1, (t - t0) / (t1 - t0))
    return stops[-1][1]


BACK_SCALE = 0.5  # a row at the back is drawn at half the front row's size


def projector(x0, y0, width, depth, n_weeks):
    """Perspective for one terrain block: (week position, row, height) -> screen (x, y, scale).
    The ground (the year plus PAD_WEEKS / PAD_DAYS) fills x0 .. x0 + width at the front; its back edge is on y0
    and its front edge on y0 + depth. Row 0 is Sunday, row 6 Saturday."""
    distance = depth / (1 - BACK_SCALE)
    horizon = y0 + depth - distance
    cx = x0 + width / 2
    x_lo, x_hi = -0.5 - PAD_WEEKS, n_weeks - 0.5 + PAD_WEEKS
    y_lo, y_hi = -PAD_DAYS, 6 + PAD_DAYS

    def project(week_pos, row, height=0.0):
        z_back, z_front = 1 / BACK_SCALE, 1.0
        z = z_back + (z_front - z_back) * (row - y_lo) / (y_hi - y_lo)
        scale = 1 / z
        base_y = horizon + distance * scale
        x_flat = x0 + (week_pos - x_lo) / (x_hi - x_lo) * width
        return cx + (x_flat - cx) * scale, base_y - height * scale, scale

    return project


FRONT_ROW = 6 + PAD_DAYS  # the front edge of the ground
BACK_ROW = -PAD_DAYS


def shade(height, iy, ix, relief_x, relief_y):
    """Light on the facet at (iy, ix) relative to flat ground: 1 when flat, up to 1.4 facing the light,
    down to 0.35 facing away. (Lambert's cosine divided by the flat ground's, so |LIGHT| cancels out.)"""
    nx = -(height[iy][ix + 1] - height[iy][ix]) * relief_x
    ny = -(height[iy + 1][ix] - height[iy][ix]) * relief_y
    lx, ly, lz = LIGHT
    facing = (nx * lx + ny * ly + lz) / math.sqrt(nx * nx + ny * ny + 1)
    return min(max(facing / lz, 0.35), 1.4)


def facet_colour(theme, level, light):
    """Light moves the colour along the theme's own ramp (brighter or darker red), so shade never greys it."""
    return ramp(theme["ramp"], level + theme["brighter"] * (light - 1) * 0.45)


def terrain(grid, max_count, theme, *, x0, y0, width, depth, ridge_h, week_range, window):
    """One terrain block as a single 3D surface. The heightfield is cut into facets (two per week, two per
    weekday), each coloured by its height and lit by its slope, with mesh lines along every weekday and every
    week. Facets are drawn back to front; slices of CHUNK_WEEKS weeks are drawn from the outside in, which
    keeps the painter's order right under the perspective. Each slice rises as the beam passes (class "rise",
    scaled up from the front edge of the ground; scaling each strip about its own floor line left gaps between
    the strips while they moved)."""
    weeks = grid[week_range[0]:week_range[1]]
    n_weeks = len(weeks)
    project = projector(x0, y0, width, depth, n_weeks)
    xs, ys, height = heightfield(weeks, max_count)
    point = [[project(x, y, height[iy][ix] * ridge_h)[:2] for ix, x in enumerate(xs)] for iy, y in enumerate(ys)]
    x_start, x_end = project(xs[0], FRONT_ROW)[0], project(xs[-1], FRONT_ROW)[0]
    span = max(x_end - x_start, 1)
    week_px = width / (xs[-1] - xs[0])
    relief_x = ridge_h / (X_STEP * week_px)        # height 1 = ridge_h px, a week = week_px px
    relief_y = ridge_h / (Y_STEP * week_px * 1.6)  # a weekday is about 1.6 weeks deep on the ground
    per_week = round(1 / X_STEP)
    per_day = round(1 / Y_STEP)

    floor = []
    for d in range(BACK_ROW, FRONT_ROW + 1):
        a, b = project(xs[0], d), project(xs[-1], d)
        floor.append(f"M{a[0]:.1f},{a[1]:.1f}L{b[0]:.1f},{b[1]:.1f}")
    for ix in range(0, len(xs), per_week):
        a, b = project(xs[ix], BACK_ROW), project(xs[ix], FRONT_ROW)
        floor.append(f"M{a[0]:.1f},{a[1]:.1f}L{b[0]:.1f},{b[1]:.1f}")
    parts = [f'<path d="{"".join(floor)}" fill="none" stroke="{ramp(theme["line"], 0)}" stroke-width="0.6"/>']

    columns = len(xs) - 1
    size = CHUNK_WEEKS * per_week
    chunks = [(c, min(c + size, columns)) for c in range(0, columns, size)]
    middle = columns / 2
    chunks.sort(key=lambda c: -abs((c[0] + c[1]) / 2 - middle))  # outside in
    for c0, c1 in chunks:
        slice_parts = []
        for iy in range(len(ys) - 1):  # back to front
            body = []
            for ix in range(c0, c1):
                level = max(height[iy][ix], height[iy][ix + 1], height[iy + 1][ix], height[iy + 1][ix + 1])
                colour = facet_colour(theme, level, shade(height, iy, ix, relief_x, relief_y))
                quad = (point[iy][ix], point[iy][ix + 1], point[iy + 1][ix + 1], point[iy + 1][ix])
                d = "M" + "L".join(f"{x:.1f},{y:.1f}" for x, y in quad) + "Z"
                body.append(f'<path d="{d}" fill="{colour}" stroke="{colour}"/>')
            lines = []
            if iy % per_day == 0:  # the weekday line on the back edge of this strip
                lines.append("M" + "L".join(f"{x:.1f},{y:.1f}" for x, y in point[iy][c0:c1 + 1]))
            if iy == len(ys) - 2:  # and the front edge of the ground
                lines.append("M" + "L".join(f"{x:.1f},{y:.1f}" for x, y in point[-1][c0:c1 + 1]))
            for ix in range(c0, c1 + 1):  # week lines across the strip
                if ix % per_week == 0:
                    (ax, ay), (bx, by) = point[iy][ix], point[iy + 1][ix]
                    lines.append(f"M{ax:.1f},{ay:.1f}L{bx:.1f},{by:.1f}")
            level = max(max(height[iy][c0:c1 + 1]), max(height[iy + 1][c0:c1 + 1]))
            body.append(f'<path d="{"".join(lines)}" fill="none" stroke="{ramp(theme["line"], level)}" '
                        f'stroke-width="0.8" stroke-linejoin="round"/>')
            slice_parts += body
        centre = (point[-1][c0][0] + point[-1][c1][0]) / 2
        at = window[0] + (centre - x_start) / span * (window[1] - window[0])
        parts.append(f'<g class="rise" style="animation-delay:{at:.2f}s" stroke-width="0.4">{"".join(slice_parts)}</g>')
    return parts, project, (x_start, x_end)


def label(face, text, size, x, y, fill, tracking=0, anchor="start", opacity=1.0):
    d = ts.text_path(face, text, size, x, y, tracking=tracking, anchor=anchor)
    op = f' fill-opacity="{opacity}"' if opacity < 1 else ""
    return f'<path fill="{fill}"{op} d="{d}"/>'


LOOP_S = 6.0
SWEEP_S = (0.15, 2.65)  # the beam crosses the year between these seconds of the loop


def motion_css() -> str:
    loop = f"{LOOP_S}s"
    return ("@keyframes lift{0%{transform:scaleY(.02);opacity:0}10%{transform:scaleY(1.05);opacity:1}"
            "14%{transform:scaleY(1)}82%{transform:scaleY(1);opacity:1}94%{transform:scaleY(.02);opacity:0}"
            "100%{transform:scaleY(.02);opacity:0}}"
            ".rise{transform-box:fill-box;transform-origin:50% 100%;"
            "animation:lift " + loop + " cubic-bezier(.25,.9,.3,1) infinite backwards}")


STILL = (".rise,.beam{animation:none!important}"
         ".rise{transform:none!important;opacity:1!important}.beam{opacity:0!important}")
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
    return ('<filter id="glow" x="-20%" y="-60%" width="140%" height="220%"><feGaussianBlur stdDeviation="2.6" result="b"/>'
            f'<feComponentTransfer in="b" result="g"><feFuncA type="linear" slope="{theme["glow"]}"/></feComponentTransfer>'
            '<feMerge><feMergeNode in="g"/><feMergeNode in="SourceGraphic"/></feMerge></filter>'
            f'<linearGradient id="beamhalo" x1="0" x2="1" y1="0" y2="0"><stop offset="0" stop-color="{theme["high"]}" stop-opacity="0"/>'
            f'<stop offset="1" stop-color="{theme["high"]}" stop-opacity="0.28"/></linearGradient>'
            f'<linearGradient id="beamcore" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="{theme["high"]}" stop-opacity="0"/>'
            f'<stop offset="0.25" stop-color="{theme["high"]}"/><stop offset="0.75" stop-color="{theme["high"]}"/>'
            f'<stop offset="1" stop-color="{theme["high"]}" stop-opacity="0"/></linearGradient>'
            f'<radialGradient id="floorglow"><stop offset="0" stop-color="{theme["mid"]}" stop-opacity="{theme["floor"]}"/>'
            f'<stop offset="1" stop-color="{theme["mid"]}" stop-opacity="0"/></radialGradient>')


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
        blocks = [dict(x0=m + 20, y0=288, width=W - 2 * m - 40, depth=196, ridge_h=150, week_range=(0, len(grid)))]
    else:
        W, H, m = 600, 960, 32
        half = math.ceil(len(grid) / 2)
        blocks = [dict(x0=m + 10, y0=336, width=W - 2 * m - 20, depth=132, ridge_h=128, week_range=(0, half)),
                  dict(x0=m + 10, y0=676, width=W - 2 * m - 20, depth=132, ridge_h=128, week_range=(half, len(grid)))]

    body, defs, overlay, css = [], [], [], [motion_css()]
    sweep = (SWEEP_S[1] - SWEEP_S[0]) / len(blocks)
    for n, block in enumerate(blocks):
        n_weeks = block["week_range"][1] - block["week_range"][0]
        window = (SWEEP_S[0] + n * sweep, SWEEP_S[0] + (n + 1) * sweep)
        months = [(w, name) for w, name in month_ticks(days, block["week_range"][0]) if 0 <= w < n_weeks]
        parts, project, (x_start, x_end) = terrain(grid, max_count, theme, window=window, **block)
        floor_c, floor_y = project((n_weeks - 1) / 2, 3)[:2]
        body.append(f'<ellipse cx="{floor_c:.1f}" cy="{floor_y:.1f}" rx="{block["width"] * 0.55:.1f}" '
                    f'ry="{block["depth"] * 0.9:.1f}" fill="url(#floorglow)"/>')
        body += parts
        beam_css, beam = beam_layer(n, theme, x_start, x_end, block["y0"] - block["ridge_h"] * BACK_SCALE,
                                    project(0, FRONT_ROW)[1] + 4, window)
        css.append(beam_css)
        overlay.append(beam)
        front_y = project(0, FRONT_ROW)[1] + 22
        for week, name in months:
            body.append(label(mono, name, 10 if not mobile else 11, project(week - 0.5, FRONT_ROW)[0] + 4, front_y,
                              muted, 80))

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
