"""Tests for the daily activity update. Run: python -m unittest discover -s tests -v"""
from __future__ import annotations

import copy
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import fetch_activity  # noqa: E402
import update_activity  # noqa: E402
from render_activity import THEMES, render  # noqa: E402
from validate import Invalid, validate_activity, validate_svg  # noqa: E402

FIXTURE = json.loads((ROOT / "tests" / "fixtures" / "activity-2026-12-07.json").read_text(encoding="utf-8"))


class ActivityDataTest(unittest.TestCase):
    def test_fixture_is_valid(self):
        validate_activity(FIXTURE)

    def test_rejects_inconsistent_data(self):
        def broken(change):
            data = copy.deepcopy(FIXTURE)
            change(data)
            return data
        cases = {
            "negative count": broken(lambda d: d["days"][10].update(count=-1)),
            "total mismatch": broken(lambda d: d.update(total=d["total"] + 1)),
            "missing day": broken(lambda d: d["days"].pop(100)),
            "wrong weekday": broken(lambda d: d["days"][5].update(weekday=(d["days"][5]["weekday"] + 1) % 7)),
            "too few days": broken(lambda d: d.update(days=d["days"][:200])),
            "boolean count": broken(lambda d: d["days"][3].update(count=True)),
        }
        for name, data in cases.items():
            with self.subTest(name), self.assertRaises(Invalid):
                validate_activity(data)


class RenderTest(unittest.TestCase):
    def test_every_variant_is_valid_and_deterministic(self):
        for theme in THEMES:
            for mobile in (False, True):
                with self.subTest(theme=theme, mobile=mobile):
                    first = render(FIXTURE, theme, "2026-12-07", mobile)
                    self.assertEqual(first, render(FIXTURE, theme, "2026-12-07", mobile))
                    validate_svg(first)
                    self.assertIn(f"{FIXTURE['total']:,}".replace(",", ""), first.replace(",", ""))

    def test_still_variant_is_reachable_by_fragment(self):
        """README asks for activity-*.svg#still under reduced motion; the SVG must honour it."""
        svg = render(FIXTURE, "dark", "2026-12-07", False)
        self.assertIn('id="still"', svg)
        self.assertIn("svg:target .rise", svg)
        self.assertIn("prefers-reduced-motion", svg)

    def test_validator_rejects_unsafe_svg(self):
        base = '<svg xmlns="http://www.w3.org/2000/svg"><title>t</title>{}</svg>'
        for name, body in {"script": "<script>alert(1)</script>", "handler": '<rect onload="x()"/>',
                           "external": '<a href="https://example.com"><rect/></a>',
                           "image": '<image href="#x"/>', "css": "<style>@import url(http://x)</style>"}.items():
            with self.subTest(name), self.assertRaises(Invalid):
                validate_svg(base.format(body))
        with self.assertRaises(Invalid):
            validate_svg('<svg xmlns="http://www.w3.org/2000/svg"><rect/></svg>')  # no title


class UpdateTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.data, self.out = self.tmp / "data" / "activity.json", self.tmp / "generated"

    def test_writes_once_then_reports_unchanged(self):
        self.assertTrue(update_activity.update(copy.deepcopy(FIXTURE), self.data, self.out).startswith("updated"))
        stamps = {p.name: p.read_bytes() for p in self.out.iterdir()}
        self.assertEqual(len(stamps), 4)
        again = copy.deepcopy(FIXTURE)
        again["fetched_at"] = "2030-01-01T00:00:00+00:00"  # a later fetch of the same calendar
        self.assertEqual(update_activity.update(again, self.data, self.out), "unchanged")
        self.assertEqual(stamps, {p.name: p.read_bytes() for p in self.out.iterdir()})

    def test_invalid_data_leaves_previous_files(self):
        update_activity.update(copy.deepcopy(FIXTURE), self.data, self.out)
        before = {p: p.read_bytes() for p in [self.data, *self.out.iterdir()]}
        bad = copy.deepcopy(FIXTURE)
        bad["days"][0]["count"] = -5
        with self.assertRaises(Invalid):
            update_activity.update(bad, self.data, self.out)
        self.assertEqual(before, {p: p.read_bytes() for p in [self.data, *self.out.iterdir()]})
        self.assertEqual([p for p in self.out.iterdir() if p.suffix == ".tmp"], [])


class FetchTest(unittest.TestCase):
    def test_maps_the_api_shape(self):
        collection = {"startedAt": "a", "endedAt": "b", "contributionCalendar": {"totalContributions": 3, "weeks": [
            {"contributionDays": [{"date": "2026-01-04", "weekday": 0, "contributionCount": 1},
                                  {"date": "2026-01-05", "weekday": 1, "contributionCount": 2}]}]}}
        activity = fetch_activity.to_activity(collection, "someone")
        self.assertEqual(activity["total"], 3)
        self.assertEqual(activity["days"], [{"date": "2026-01-04", "weekday": 0, "count": 1},
                                            {"date": "2026-01-05", "weekday": 1, "count": 2}])

    def test_needs_a_token(self):
        with mock.patch.dict(os.environ, {}, clear=True), self.assertRaises(fetch_activity.FetchError):
            fetch_activity.fetch_activity("someone")

    def test_api_errors_do_not_leak_the_token(self):
        response = mock.MagicMock()
        response.__enter__.return_value = response
        with mock.patch("urllib.request.urlopen", return_value=response), \
                mock.patch("json.load", return_value={"errors": [{"message": "Bad credentials"}]}):
            with self.assertRaises(fetch_activity.FetchError) as caught:
                fetch_activity.fetch_calendar("someone", "secret-token-value")
        self.assertNotIn("secret-token-value", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
