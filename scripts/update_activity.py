"""Daily update: fetch -> validate -> render -> validate -> replace. Nothing is written unless every step passes.

python update_activity.py --login USER [--data data/activity.json] [--out assets/generated] [--input FILE]
  --input  use a saved calendar JSON (same format as data/activity.json) instead of the API, for tests

Exit status: 0 updated or unchanged, 1 failed (the previous files are left as they were).
The workflow commits only when this script changed data/ or assets/generated/.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fetch_activity import FetchError, fetch_activity  # noqa: E402
from render_activity import THEMES, render  # noqa: E402
from validate import Invalid, validate_activity, validate_svg  # noqa: E402


def same_calendar(previous: dict | None, latest: dict) -> bool:
    """Equal when the period and every daily count match; the fetch time alone is not a change."""
    return bool(previous) and previous.get("total") == latest["total"] and previous.get("days") == latest["days"]


def render_all(calendar: dict, as_of: str) -> dict[str, str]:
    """Every README variant of the activity image, each checked before anything is written."""
    images = {}
    for theme in THEMES:
        for mobile in (False, True):
            name = f"activity-{theme}{'-mobile' if mobile else ''}.svg"
            svg = render(calendar, theme, as_of, mobile)
            validate_svg(svg, name)
            images[name] = svg
    return images


def write_all_or_nothing(files: list[tuple[Path, str]]) -> None:
    """Write every file to a temporary name first, then swap each into place."""
    staged = []
    try:
        for target, text in files:
            target.parent.mkdir(parents=True, exist_ok=True)
            handle, temp_name = tempfile.mkstemp(dir=target.parent, suffix=".tmp")
            with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as file:
                file.write(text)
            staged.append((Path(temp_name), target))
        for temp_path, target in staged:
            os.replace(temp_path, target)
    finally:
        for temp_path, _ in staged:
            temp_path.unlink(missing_ok=True)


def update(latest: dict, data_path: Path, out_dir: Path) -> str:
    validate_activity(latest)
    previous = json.loads(data_path.read_text(encoding="utf-8")) if data_path.exists() else None
    if same_calendar(previous, latest):
        return "unchanged"
    as_of = latest["days"][-1]["date"]  # the label follows the data, so a re-run on the same day changes nothing
    images = render_all(latest, as_of)
    files = [(out_dir / name, svg) for name, svg in images.items()]
    files.append((data_path, json.dumps(latest, ensure_ascii=False, indent=1) + "\n"))
    write_all_or_nothing(files)
    return f"updated: {latest['total']} contributions, {latest['days'][0]['date']} to {as_of}"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--login", required=True)
    parser.add_argument("--data", type=Path, default=Path("data/activity.json"))
    parser.add_argument("--out", type=Path, default=Path("assets/generated"))
    parser.add_argument("--input", type=Path)
    args = parser.parse_args()
    try:
        latest = json.loads(args.input.read_text(encoding="utf-8")) if args.input else fetch_activity(args.login)
        print(update(latest, args.data, args.out))
    except (FetchError, Invalid, KeyError, ValueError) as error:
        print(f"activity update failed, nothing changed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
