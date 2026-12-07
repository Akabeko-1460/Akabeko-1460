"""Checks run before anything is published: the activity data and every SVG the README shows.

python validate.py [PATH ...]   PATH is a .json data file, an .svg file or a folder of them.
Exits with status 1 and one line per problem when something is wrong.
"""
from __future__ import annotations

import json
import sys
import xml.etree.ElementTree as ET
from datetime import date, timedelta
from pathlib import Path

SVG_MAX_BYTES = 400_000
FORBIDDEN_ELEMENTS = {"script", "foreignObject", "iframe", "object", "embed", "image", "use"}
SVG_NS = "{http://www.w3.org/2000/svg}"


class Invalid(ValueError):
    """Raised with a human-readable reason when data or an image must not be published."""


def validate_activity(data: dict) -> None:
    """A year of public contribution counts: consecutive days, sane counts, totals that add up."""
    days = data.get("days")
    if not isinstance(days, list) or not 360 <= len(days) <= 372:
        raise Invalid(f"unexpected number of days: {len(days) if isinstance(days, list) else days!r}")
    previous = None
    for day in days:
        count, day_text = day.get("count"), day.get("date")
        is_count = isinstance(count, int) and not isinstance(count, bool)
        if not is_count or count < 0:
            raise Invalid(f"bad count on {day_text}: {count!r}")
        current = date.fromisoformat(day_text)
        if previous and current != previous + timedelta(days=1):
            raise Invalid(f"days are not consecutive: {previous} -> {current}")
        if day.get("weekday") != current.isoweekday() % 7:  # GitHub counts weekdays from Sunday = 0
            raise Invalid(f"weekday does not match the date on {day_text}")
        previous = current
    if sum(d["count"] for d in days) != data.get("total"):
        raise Invalid("daily counts do not add up to the total")


def validate_svg(text: str, name: str = "svg") -> None:
    """Self-contained, script-free SVG of a reasonable size (README images run under a strict CSP)."""
    size = len(text.encode("utf-8"))
    if size > SVG_MAX_BYTES:
        raise Invalid(f"{name}: {size} bytes is over the {SVG_MAX_BYTES} byte limit")
    try:
        root = ET.fromstring(text)
    except ET.ParseError as error:
        raise Invalid(f"{name}: not well-formed XML ({error})") from None
    if root.tag != f"{SVG_NS}svg":
        raise Invalid(f"{name}: root element is not <svg>")
    if root.find(f"{SVG_NS}title") is None:
        raise Invalid(f"{name}: no <title> (screen readers need it)")
    for element in root.iter():
        local = element.tag.removeprefix(SVG_NS)
        if local in FORBIDDEN_ELEMENTS:
            raise Invalid(f"{name}: forbidden element <{local}>")
        for attribute, value in element.attrib.items():
            key = attribute.rsplit("}", 1)[-1]
            if key.lower().startswith("on"):
                raise Invalid(f"{name}: event handler attribute {key}")
            if key == "href" and not value.startswith("#"):
                raise Invalid(f"{name}: external reference {value[:40]}")
    if "url(http" in text or "@import" in text:
        raise Invalid(f"{name}: external resource in CSS")


def check(path: Path) -> list[str]:
    files = sorted(path.rglob("*")) if path.is_dir() else [path]
    problems = []
    for file in files:
        try:
            if file.suffix == ".svg":
                validate_svg(file.read_text(encoding="utf-8"), str(file))
            elif file.suffix == ".json":
                validate_activity(json.loads(file.read_text(encoding="utf-8")))
        except (Invalid, KeyError, ValueError) as error:
            problems.append(f"{file}: {error}")
    return problems


def main(argv: list[str]) -> int:
    problems = [p for arg in argv for p in check(Path(arg))]
    for problem in problems:
        print(problem)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:] or ["data", "assets"]))
