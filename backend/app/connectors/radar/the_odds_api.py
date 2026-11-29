"""Client for The Odds API (the-odds-api.com), used ONLY by the radar
feature (section: "radar/alerta" — see app/services/radar_detector.py and
app/api/routes/radar.py).

This is deliberately NOT a app.connectors.quotes.base.OperatorQuoteConnector:
the radar does not model a Colombian operator, has no Operator row, and
its output must never be fed into the surebet engine or the execution
pipeline. It exists only to surface, for manual cross-checking, real,
documented, authorized odds from INTERNATIONAL bookmakers that may run
the same underlying platform vendor (Kambi, Playtech, ...) as some
Colombian operators — never a claim that the numbers match a Colombian
operator's real quote.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal

import httpx

BASE_URL = "https://api.the-odds-api.com/v4"


class RadarApiError(Exception):
    """Raised on any non-2xx response from The Odds API."""


@dataclass(frozen=True)
class RadarOutcome:
    name: str
    odds: Decimal


@dataclass(frozen=True)
class RadarBookmakerOdds:
    bookmaker: str
    outcomes: list[RadarOutcome]


@dataclass(frozen=True)
class RadarEvent:
    sport_key: str
    competition: str
    home_team: str
    away_team: str
    starts_at: datetime
    bookmaker_odds: list[RadarBookmakerOdds]


def fetch_h2h_odds(
    sport_key: str,
    bookmakers: list[str],
    api_key: str,
    transport: httpx.BaseTransport | None = None,
) -> list[RadarEvent]:
    """Fetches moneyline/1X2 ("h2h") odds for the given sport and
    international bookmakers. Raises RadarApiError on failure rather than
    returning partial/fabricated data — the caller treats this scan as
    failed, same convention as app.connectors.quotes.base.

    `transport` is for tests only (httpx.MockTransport); real calls use
    httpx's normal networking.
    """
    with httpx.Client(base_url=BASE_URL, timeout=10.0, transport=transport) as client:
        response = client.get(
            f"/sports/{sport_key}/odds",
            params={
                "apiKey": api_key,
                # Must cover every bookmaker's own region or it's silently
                # dropped from the response, not just filtered — verified
                # against a real call (see conversation): uk,eu was enough
                # for betsson/unibet_uk/coral/ladbrokes_uk at 1 request each.
                "regions": "uk,eu",
                "markets": "h2h",
                "bookmakers": ",".join(bookmakers),
            },
        )
    if response.status_code != 200:
        raise RadarApiError(f"The Odds API returned {response.status_code}: {response.text}")

    events: list[RadarEvent] = []
    for raw_event in response.json():
        bookmaker_odds = [
            RadarBookmakerOdds(
                bookmaker=raw_bookmaker["key"],
                outcomes=[
                    RadarOutcome(name=outcome["name"], odds=Decimal(str(outcome["price"])))
                    for market in raw_bookmaker["markets"]
                    if market["key"] == "h2h"
                    for outcome in market["outcomes"]
                ],
            )
            for raw_bookmaker in raw_event["bookmakers"]
        ]
        events.append(
            RadarEvent(
                sport_key=raw_event["sport_key"],
                competition=raw_event["sport_title"],
                home_team=raw_event["home_team"],
                away_team=raw_event["away_team"],
                starts_at=datetime.fromisoformat(
                    raw_event["commence_time"].replace("Z", "+00:00")
                ).astimezone(timezone.utc),
                bookmaker_odds=bookmaker_odds,
            )
        )
    return events
