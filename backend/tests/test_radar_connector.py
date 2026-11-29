import json
from datetime import datetime, timezone

import httpx
import pytest

from app.connectors.radar.the_odds_api import RadarApiError, fetch_h2h_odds

_SAMPLE_RESPONSE = [
    {
        "id": "abc123",
        "sport_key": "soccer_epl",
        "sport_title": "EPL",
        "commence_time": "2026-12-01T20:00:00Z",
        "home_team": "Team A",
        "away_team": "Team B",
        "bookmakers": [
            {
                "key": "betsson",
                "title": "Betsson",
                "last_update": "2026-11-29T16:00:00Z",
                "markets": [
                    {
                        "key": "h2h",
                        "last_update": "2026-11-29T16:00:00Z",
                        "outcomes": [
                            {"name": "Team A", "price": 2.1},
                            {"name": "Team B", "price": 3.2},
                            {"name": "Draw", "price": 3.4},
                        ],
                    }
                ],
            },
            {
                "key": "coral",
                "title": "Coral",
                "last_update": "2026-11-29T16:00:00Z",
                "markets": [
                    {
                        "key": "h2h",
                        "last_update": "2026-11-29T16:00:00Z",
                        "outcomes": [
                            {"name": "Team A", "price": 2.0},
                            {"name": "Team B", "price": 4.5},
                            {"name": "Draw", "price": 3.3},
                        ],
                    }
                ],
            },
        ],
    }
]


def _transport(status_code: int, body) -> httpx.MockTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code, json=body)

    return httpx.MockTransport(handler)


def test_fetch_h2h_odds_parses_events_and_outcomes():
    events = fetch_h2h_odds(
        sport_key="soccer_epl",
        bookmakers=["betsson", "coral"],
        api_key="test-key",
        transport=_transport(200, _SAMPLE_RESPONSE),
    )

    assert len(events) == 1
    event = events[0]
    assert event.sport_key == "soccer_epl"
    assert event.home_team == "Team A"
    assert event.away_team == "Team B"
    assert event.starts_at == datetime(2026, 12, 1, 20, 0, tzinfo=timezone.utc)
    assert {b.bookmaker for b in event.bookmaker_odds} == {"betsson", "coral"}

    coral = next(b for b in event.bookmaker_odds if b.bookmaker == "coral")
    prices = {o.name: o.odds for o in coral.outcomes}
    assert prices["Team B"] == pytest.approx(4.5)


def test_fetch_h2h_odds_raises_on_non_200():
    with pytest.raises(RadarApiError):
        fetch_h2h_odds(
            sport_key="soccer_epl",
            bookmakers=["betsson"],
            api_key="bad-key",
            transport=_transport(401, {"message": "Invalid API key"}),
        )
