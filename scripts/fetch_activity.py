"""Fetch a user's public contribution calendar from the GitHub GraphQL API.

Only dates and counts are kept. Private contributions appear only as anonymous counts, and only if
the user shows them on their profile; no repository name or other detail is requested.
The token comes from the GITHUB_TOKEN environment variable and is never printed or stored.
"""
from __future__ import annotations

import json
import os
import urllib.request
from datetime import datetime, timezone

ENDPOINT = "https://api.github.com/graphql"
QUERY = """
query ($login: String!) {
  user(login: $login) {
    contributionsCollection {
      startedAt
      endedAt
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date weekday contributionCount } }
      }
    }
  }
}
"""


class FetchError(RuntimeError):
    """The API did not return a usable calendar (network, auth, or an unknown user)."""


def fetch_calendar(login: str, token: str, timeout_secs: float = 30.0) -> dict:
    body = json.dumps({"query": QUERY, "variables": {"login": login}}).encode()
    request = urllib.request.Request(ENDPOINT, data=body, method="POST", headers={
        "Authorization": f"bearer {token}", "Content-Type": "application/json",
        "User-Agent": "profile-activity-updater"})
    try:
        with urllib.request.urlopen(request, timeout=timeout_secs) as response:
            payload = json.load(response)
    except OSError as error:  # includes HTTPError and URLError; their text never contains the token
        raise FetchError(f"request failed: {error.__class__.__name__}") from None
    if payload.get("errors"):
        raise FetchError("GraphQL error: " + "; ".join(e.get("message", "?") for e in payload["errors"]))
    user = (payload.get("data") or {}).get("user")
    if not user:
        raise FetchError(f"no such user: {login}")
    return user["contributionsCollection"]


def to_activity(collection: dict, login: str, fetched_at: datetime | None = None) -> dict:
    calendar = collection["contributionCalendar"]
    days = [{"date": d["date"], "weekday": d["weekday"], "count": d["contributionCount"]}
            for week in calendar["weeks"] for d in week["contributionDays"]]
    return {"schema": "profile.activity/v1", "login": login,
            "source": "GitHub GraphQL contributionsCollection.contributionCalendar (public view)",
            "fetched_at": (fetched_at or datetime.now(timezone.utc)).isoformat(timespec="seconds"),
            "range": {"from": collection["startedAt"], "to": collection["endedAt"]},
            "total": calendar["totalContributions"], "days": days}


def fetch_activity(login: str) -> dict:
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if not token:
        raise FetchError("GITHUB_TOKEN is not set")
    return to_activity(fetch_calendar(login, token), login)
