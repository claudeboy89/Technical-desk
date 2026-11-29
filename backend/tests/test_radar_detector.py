from datetime import datetime, timezone
from decimal import Decimal

from app.connectors.radar.the_odds_api import RadarBookmakerOdds, RadarEvent, RadarOutcome
from app.services.radar_detector import detect

_NOW = datetime(2026, 12, 1, 20, 0, tzinfo=timezone.utc)


def _event(bookmaker_odds: list[RadarBookmakerOdds]) -> RadarEvent:
    return RadarEvent(
        sport_key="soccer_epl",
        competition="EPL",
        home_team="Team A",
        away_team="Team B",
        starts_at=_NOW,
        bookmaker_odds=bookmaker_odds,
    )


def test_detects_a_genuine_cross_bookmaker_divergence():
    # Betsson's best price is Team A; Coral's best is Team B and Draw —
    # taking the best of each across both implies < 100%.
    event = _event(
        [
            RadarBookmakerOdds(
                bookmaker="betsson",
                outcomes=[
                    RadarOutcome(name="Team A", odds=Decimal("2.10")),
                    RadarOutcome(name="Team B", odds=Decimal("3.00")),
                    RadarOutcome(name="Draw", odds=Decimal("3.00")),
                ],
            ),
            RadarBookmakerOdds(
                bookmaker="coral",
                outcomes=[
                    RadarOutcome(name="Team A", odds=Decimal("1.90")),
                    RadarOutcome(name="Team B", odds=Decimal("4.50")),
                    RadarOutcome(name="Draw", odds=Decimal("4.00")),
                ],
            ),
        ]
    )

    detections = detect([event])

    assert len(detections) == 1
    detection = detections[0]
    assert detection.roi_percent > 0
    legs_by_selection = {leg.selection: leg for leg in detection.legs}
    assert legs_by_selection["1"].bookmaker == "betsson"
    assert legs_by_selection["1"].odds == Decimal("2.10")
    assert legs_by_selection["2"].bookmaker == "coral"
    assert legs_by_selection["2"].odds == Decimal("4.50")
    assert legs_by_selection["X"].bookmaker == "coral"


def test_no_detection_when_implied_probability_sum_is_at_or_above_one():
    event = _event(
        [
            RadarBookmakerOdds(
                bookmaker="betsson",
                outcomes=[
                    RadarOutcome(name="Team A", odds=Decimal("1.80")),
                    RadarOutcome(name="Team B", odds=Decimal("4.00")),
                    RadarOutcome(name="Draw", odds=Decimal("3.20")),
                ],
            )
        ]
    )

    assert detect([event]) == []


def test_single_outcome_available_is_not_enough_to_arbitrage():
    event = _event(
        [
            RadarBookmakerOdds(
                bookmaker="betsson",
                outcomes=[RadarOutcome(name="Team A", odds=Decimal("10.00"))],
            )
        ]
    )

    assert detect([event]) == []


def test_results_are_sorted_by_roi_descending():
    small_edge = _event(
        [
            RadarBookmakerOdds(
                bookmaker="betsson",
                outcomes=[
                    RadarOutcome(name="Team A", odds=Decimal("2.02")),
                    RadarOutcome(name="Team B", odds=Decimal("2.02")),
                ],
            )
        ]
    )
    big_edge = RadarEvent(
        sport_key="soccer_epl",
        competition="EPL",
        home_team="Team C",
        away_team="Team D",
        starts_at=_NOW,
        bookmaker_odds=[
            RadarBookmakerOdds(
                bookmaker="betsson",
                outcomes=[
                    RadarOutcome(name="Team C", odds=Decimal("3.00")),
                    RadarOutcome(name="Team D", odds=Decimal("3.00")),
                ],
            )
        ],
    )

    detections = detect([small_edge, big_edge])

    assert [d.home_team for d in detections] == ["Team C", "Team A"]
