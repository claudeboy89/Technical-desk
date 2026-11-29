"""Pure detection logic for the radar feature: given odds from
INTERNATIONAL bookmakers (app.connectors.radar.the_odds_api), finds events
where the best price per outcome, taken across those bookmakers, implies a
probability sum under 1 — the same arbitrage math as the real surebet
engine (reuses its implied_probability/implied_probability_sum), but
deliberately a separate code path: see app.models.radar_alert.RadarAlert
for why this must never reach the execution pipeline.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from app.connectors.radar.the_odds_api import RadarEvent
from app.services.surebet_engine import implied_probability_sum


@dataclass(frozen=True)
class RadarLeg:
    bookmaker: str
    selection: str
    odds: Decimal


@dataclass(frozen=True)
class RadarDetection:
    sport_key: str
    competition: str
    home_team: str
    away_team: str
    starts_at: datetime
    legs: list[RadarLeg]
    implied_probability_sum: Decimal
    roi_percent: Decimal


def _selection_for(outcome_name: str, home_team: str, away_team: str) -> str:
    if outcome_name == home_team:
        return "1"
    if outcome_name == away_team:
        return "2"
    return "X"


def detect(events: list[RadarEvent]) -> list[RadarDetection]:
    """Returns one RadarDetection per event where the best cross-bookmaker
    price per outcome yields a positive ROI (implied probability sum < 1).
    Events with fewer than two distinct outcomes covered, or where no
    bookmaker odds were returned, are skipped — there's nothing to
    arbitrage against with a single price.
    """
    detections: list[RadarDetection] = []
    for event in events:
        best_by_selection: dict[str, RadarLeg] = {}
        for bookmaker_odds in event.bookmaker_odds:
            for outcome in bookmaker_odds.outcomes:
                selection = _selection_for(outcome.name, event.home_team, event.away_team)
                current_best = best_by_selection.get(selection)
                if current_best is None or outcome.odds > current_best.odds:
                    best_by_selection[selection] = RadarLeg(
                        bookmaker=bookmaker_odds.bookmaker, selection=selection, odds=outcome.odds
                    )

        if len(best_by_selection) < 2:
            continue

        legs = list(best_by_selection.values())
        prob_sum = implied_probability_sum([leg.odds for leg in legs])
        if prob_sum >= 1:
            continue

        roi_percent = (Decimal(1) / prob_sum - 1) * 100
        detections.append(
            RadarDetection(
                sport_key=event.sport_key,
                competition=event.competition,
                home_team=event.home_team,
                away_team=event.away_team,
                starts_at=event.starts_at,
                legs=legs,
                implied_probability_sum=prob_sum,
                roi_percent=roi_percent,
            )
        )
    return sorted(detections, key=lambda d: d.roi_percent, reverse=True)
