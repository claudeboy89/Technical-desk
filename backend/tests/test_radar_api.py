from datetime import datetime, timezone
from decimal import Decimal

from app.connectors.radar.the_odds_api import RadarApiError, RadarBookmakerOdds, RadarEvent, RadarOutcome


class _Settings:
    def __init__(self, the_odds_api_key: str):
        self.the_odds_api_key = the_odds_api_key


def _divergent_event() -> list[RadarEvent]:
    return [
        RadarEvent(
            sport_key="soccer_epl",
            competition="EPL",
            home_team="Team A",
            away_team="Team B",
            starts_at=datetime(2026, 12, 1, 20, 0, tzinfo=timezone.utc),
            bookmaker_odds=[
                RadarBookmakerOdds(
                    bookmaker="betsson",
                    outcomes=[
                        RadarOutcome(name="Team A", odds=Decimal("2.10")),
                        RadarOutcome(name="Team B", odds=Decimal("3.00")),
                    ],
                ),
                RadarBookmakerOdds(
                    bookmaker="coral",
                    outcomes=[
                        RadarOutcome(name="Team A", odds=Decimal("1.80")),
                        RadarOutcome(name="Team B", odds=Decimal("4.20")),
                    ],
                ),
            ],
        )
    ]


def test_scan_requires_auth(anon_client):
    response = anon_client.post("/radar/scan", json={"sport_key": "soccer_epl"})
    assert response.status_code == 401


def test_scan_without_configured_key_returns_409(client, monkeypatch):
    monkeypatch.setattr("app.api.routes.radar.get_settings", lambda: _Settings(""))

    response = client.post("/radar/scan", json={"sport_key": "soccer_epl"})

    assert response.status_code == 409


def test_scan_persists_and_returns_detected_alerts(client, monkeypatch):
    monkeypatch.setattr("app.api.routes.radar.get_settings", lambda: _Settings("fake-key"))
    monkeypatch.setattr(
        "app.api.routes.radar.fetch_h2h_odds", lambda **kwargs: _divergent_event()
    )

    response = client.post(
        "/radar/scan", json={"sport_key": "soccer_epl", "bookmakers": ["betsson", "coral"]}
    )

    assert response.status_code == 200
    body = response.json()
    assert body["events_checked"] == 1
    assert len(body["alerts_found"]) == 1
    alert = body["alerts_found"][0]
    assert alert["home_team"] == "Team A"
    assert alert["roi_percent"] > 0

    listed = client.get("/radar/alerts").json()
    assert len(listed) == 1
    assert listed[0]["id"] == alert["id"]


def test_scan_surfaces_upstream_api_errors_as_502(client, monkeypatch):
    monkeypatch.setattr("app.api.routes.radar.get_settings", lambda: _Settings("fake-key"))

    def _raise(**kwargs):
        raise RadarApiError("The Odds API returned 401: invalid key")

    monkeypatch.setattr("app.api.routes.radar.fetch_h2h_odds", _raise)

    response = client.post("/radar/scan", json={"sport_key": "soccer_epl"})

    assert response.status_code == 502
