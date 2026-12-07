"""Activity — a year of GitHub contributions drawn as a ridgeline terrain (SVG).

Data mapping (recorded in design/concept.md):
  week of the year   -> x (left = oldest)
  weekday            -> depth (Sunday at the back, Saturday at the front)
  daily count        -> height. h = sqrt(count / max_count) * RIDGE_HEIGHT.
                        The square root keeps quiet days visible next to a 90-contribution day.
  each day           -> one pulse: a narrow bell curve (sigma = 0.32 week) centred on its own week.
                        Pulses are combined with max(), never summed, so no peak is taller than its day.
  intensity          -> colour of the surface and ridge line, dim crimson to white-hot (same sqrt scale)
Mesh: each weekday row is joined to the next by one patch per week, so back and front ridges form one surface
(the surface between two weekdays is a straight interpolation, a drawing aid, not data).
Motion (one 6 s loop, CSS only): a beam sweeps the year in 2.5 s; every patch with activity rises to its
height as the beam passes, active days light up with a ripple, and the mesh settles before the next sweep.
prefers-reduced-motion shows the still terrain.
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
             "mid": "#E8203A", "high": "#FF5367", "fill": "#0A0A0C", "guide": "#1E1E24",
             # colour by intensity (0 = no activity, 1 = the busiest day): crimson to white-hot
             "ramp": [(0.0, "#3A1820"), (0.3, "#A8102A"), (0.6, "#E8203A"), (0.85, "#FF5367"), (1.0, "#FFC9D0")],
             "line": [(0.0, "#5A2A33"), (0.3, "#E0283E"), (0.6, "#FF5A6E"), (1.0, "#FFE6EA")],
             "surface_min": 0.28, "surface_gain": 0.55, "glow": 0.9, "floor": 0.16},
    "light": {"bg": "#FFFFFF", "panel": "#FFFFFF", "ink": "#0A0A0C", "muted": "#6B6A67", "faint": "#DCDCDF",
              "mid": "#E01E36", "high": "#C81A2C", "fill": "#FFFFFF", "guide": "#EDEDF0",
              "ramp": [(0.0, "#F6D9DE"), (0.3, "#F58A98"), (0.6, "#F0283F"), (0.85, "#D2162E"), (1.0, "#9E0C22")],
              "line": [(0.0, "#E9B9C1"), (0.3, "#F04A5E"), (0.6, "#E01E36"), (1.0, "#8E0A20")],
              "surface_min": 0.22, "surface_gain": 0.5, "glow": 0.35, "floor": 0.07},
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


def ramp(stops: list[tuple[float, str]], t: float) -> str:
    """Colour at position t (0..1) of a multi-stop ramp."""
    for (t0, c0), (t1, c1) in zip(stops, stops[1:]):
        if t <= t1:
            return mix(c0, c1, (t - t0) / (t1 - t0))
    return stops[-1][1]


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


def terrain(grid, max_count, theme, *, x0, y0, width, depth, ridge_h, week_range, uid, window):
    """One terrain block as a mesh: every weekday row is joined to the next by one patch per week, so the
    ridges of the back and the front rows are connected into a single surface. Patches are drawn back to
    front (painter's order). A patch that holds any activity rises to its height as the beam passes it."""
    w_from, w_to = week_range
    weeks = grid[w_from:w_to]
    n_weeks = len(weeks)
    project = projector(x0, y0, width, depth, n_weeks)
    profiles = [ridge([week[row] for week in weeks], max_count, ridge_h) for row in range(7)]
    intensity = [[math.sqrt((week[row] or 0) / max_count) for week in weeks] for row in range(7)]
    x_start, x_end = project(-0.5, 6)[0], project(n_weeks - 0.5, 6)[0]
    span = max(x_end - x_start, 1)
    floor, cells, peaks = [], [], []
    for row in range(7):  # the flat floor grid: base lines and one line per week
        a, b = project(-0.5, row), project(n_weeks - 0.5, row)
        floor.append(f"M{a[0]:.1f},{a[1]:.1f}L{b[0]:.1f},{b[1]:.1f}")
    for w in range(n_weeks + 1):
        a, b = project(w - 0.5, 0), project(w - 0.5, 6)
        floor.append(f"M{a[0]:.1f},{a[1]:.1f}L{b[0]:.1f},{b[1]:.1f}")
    for gap in range(6):
        back, front = gap, gap + 1
        for w in range(n_weeks):
            samples = range(w * SAMPLES_PER_WEEK, (w + 1) * SAMPLES_PER_WEEK + 1)
            back_edge = [project(profiles[back][k][0], back, profiles[back][k][1])[:2] for k in samples]
            front_edge = [project(profiles[front][k][0], front, profiles[front][k][1])[:2] for k in samples]
            heights = [profiles[back][k][1] for k in samples] + [profiles[front][k][1] for k in samples]
            if max(heights) < 0.5:
                continue  # nothing happened here: the floor grid shows through
            level = max(intensity[back][w], intensity[front][w])
            points = back_edge + front_edge[::-1]
            d = "M" + "L".join(f"{x:.1f},{y:.1f}" for x, y in points) + "Z"
            fill = mix(theme["fill"], ramp(theme["ramp"], level), theme["surface_min"] + theme["surface_gain"] * level)
            stroke = ramp(theme["line"], level)
            centre = sum(x for x, _ in points) / len(points)
            at = window[0] + (centre - x_start) / span * (window[1] - window[0])
            glow = ' filter="url(#glow)"' if level > 0.55 else ""
            cells.append(f'<path class="cell" style="animation-delay:{at:.2f}s" d="{d}" fill="{fill}" '
                         f'stroke="{stroke}" stroke-width="0.7" stroke-linejoin="round"{glow}/>')
    for row in range(7):
        for w, week in enumerate(weeks):
            if week[row]:
                px, top, _ = project(w, row, math.sqrt(week[row] / max_count) * ridge_h)
                peaks.append((px, top, week[row]))
    floor_path = f'<path d="{"".join(floor)}" fill="none" stroke="{theme["guide"]}" stroke-width="0.7"/>'
    return [floor_path] + cells, peaks, project, (x_start, x_end)



def label(face, text, size, x, y, fill, tracking=0, anchor="start", opacity=1.0):
    d = ts.text_path(face, text, size, x, y, tracking=tracking, anchor=anchor)
    op = f' fill-opacity="{opacity}"' if opacity < 1 else ""
    return f'<path fill="{fill}"{op} d="{d}"/>'


LOOP_S = 6.0
SWEEP_S = (0.15, 2.65)  # the beam crosses the year between these seconds of the loop


def motion_css() -> str:
    loop = f"{LOOP_S}s"
    return ("@keyframes lift{0%{transform:scaleY(.03);opacity:.25}9%{transform:scaleY(1.08);opacity:1}"
            "13%{transform:scaleY(1)}80%{transform:scaleY(1);opacity:1}92%{transform:scaleY(.03);opacity:.25}"
            "100%{transform:scaleY(.03);opacity:.25}}"
            ".cell{transform-box:fill-box;transform-origin:50% 100%;"
            "animation:lift " + loop + " cubic-bezier(.25,.9,.3,1) infinite backwards}"
            "@keyframes ping{0%{opacity:0}2%{opacity:1}16%{opacity:0}100%{opacity:0}}"
            ".ping{opacity:0;animation:ping " + loop + " ease-out infinite}"
            "@keyframes ripple{0%{opacity:0;transform:scale(.4)}2%{opacity:.9;transform:scale(.4)}"
            "18%{opacity:0;transform:scale(3.6)}100%{opacity:0;transform:scale(3.6)}}"
            ".ripple{opacity:0;transform-box:fill-box;transform-origin:center;animation:ripple " + loop + " ease-out infinite}"
            )


STILL = (".cell,.ping,.ripple,.beam{animation:none!important}"
         ".cell{transform:none!important;opacity:1!important}.ping,.ripple,.beam{opacity:0!important}")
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


def pings(peaks, theme, x_start, x_end, window):
    """Each active day lights up, with a ripple, at the moment the beam passes it."""
    span = max(x_end - x_start, 1)
    out = []
    for cx, top, _ in peaks:
        at = window[0] + (cx - x_start) / span * (window[1] - window[0]) + 0.35  # once the mesh has risen
        out.append(f'<circle class="ping" style="animation-delay:{at:.2f}s" cx="{cx:.1f}" cy="{top:.1f}" r="2.4" '
                   f'fill="{theme["high"]}" filter="url(#glow)"/>'
                   f'<circle class="ripple" style="animation-delay:{at:.2f}s" cx="{cx:.1f}" cy="{top:.1f}" r="4" '
                   f'fill="none" stroke="{theme["high"]}" stroke-width="1"/>')
    return out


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
        blocks = [dict(x0=m + 44, y0=300, width=W - 2 * m - 60, depth=182, ridge_h=168, week_range=(0, len(grid)))]
    else:
        W, H, m = 600, 960, 32
        half = math.ceil(len(grid) / 2)
        blocks = [dict(x0=m + 30, y0=392, width=W - 2 * m - 34, depth=120, ridge_h=118, week_range=(0, half)),
                  dict(x0=m + 30, y0=726, width=W - 2 * m - 34, depth=120, ridge_h=118, week_range=(half, len(grid)))]

    body, defs, overlay, css = [], [], [], [motion_css()]
    sweep = (SWEEP_S[1] - SWEEP_S[0]) / len(blocks)
    for n, block in enumerate(blocks):
        n_weeks = block["week_range"][1] - block["week_range"][0]
        window = (SWEEP_S[0] + n * sweep, SWEEP_S[0] + (n + 1) * sweep)
        project = projector(block["x0"], block["y0"], block["width"], block["depth"], n_weeks)
        months = [(w, name) for w, name in month_ticks(days, block["week_range"][0]) if 0 <= w < n_weeks]
        floor_c, floor_y = project((n_weeks - 1) / 2, 3)[:2]
        body.append(f'<ellipse cx="{floor_c:.1f}" cy="{floor_y:.1f}" rx="{block["width"] * 0.55:.1f}" '
                    f'ry="{block["depth"] * 0.9:.1f}" fill="url(#floorglow)"/>')
        parts, peaks, _, (x_start, x_end) = terrain(grid, max_count, theme, uid=f"b{n}", window=window, **block)
        body += parts
        beam_css, beam = beam_layer(n, theme, x_start, x_end, block["y0"] - block["ridge_h"] * BACK_SCALE,
                                    project(0, 6)[1] + 4, window)
        css.append(beam_css)
        overlay.append(beam)
        overlay += pings(peaks, theme, x_start, x_end, window)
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
