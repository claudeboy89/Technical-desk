"""Simulated quote connector (section 15/17 Fase 7 rule, applied here to
collection instead of execution: without a verified authorized
integration for an operator, only the simulator may stand in for it).

Odds are derived deterministically from (operator, fixture, selection,
time bucket) via hashing rather than a seeded RNG, so the exact same call
with the same `now` always returns the exact same odds — this keeps the
collection pipeline fully reproducible in tests without needing to stub
out randomness.
"""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal

from app.connectors.quotes.base import OperatorQuoteConnector, QuoteSnapshot
from app.connectors.quotes.fixtures import DEMO_FIXTURES

_TIME_BUCKET_SECONDS = 30
_BIAS_RANGE = (0.93, 1.07)
_JITTER_RANGE = (-0.02, 0.02)


def _unit_interval(*parts: str) -> float:
    digest = hashlib.sha256("|".join(parts).encode()).digest()
    return int.from_bytes(digest[:8], "big") / float(1 << 64)


def _scaled(parts: tuple[str, ...], low: float, high: float) -> float:
    return low + _unit_interval(*parts) * (high - low)


class SimulatedQuoteConnector(OperatorQuoteConnector):
    def __init__(self, operator_slug: str):
        self.operator_slug = operator_slug

    def fetch_quotes(
        self, sport_slugs: list[str], market_slugs: list[str], now: datetime
    ) -> list[QuoteSnapshot]:
        now = now.astimezone(timezone.utc) if now.tzinfo else now.replace(tzinfo=timezone.utc)
        time_bucket = str(int(now.timestamp()) // _TIME_BUCKET_SECONDS)
        snapshots: list[QuoteSnapshot] = []

        for fixture in DEMO_FIXTURES:
            if sport_slugs and fixture.sport_slug not in sport_slugs:
                continue
            if market_slugs and fixture.market_slug not in market_slugs:
                continue

            for selection, baseline in fixture.baseline_odds.items():
                bias = _scaled(
                    (self.operator_slug, fixture.external_ref, selection, "bias"), *_BIAS_RANGE
                )
                jitter = _scaled(
                    (self.operator_slug, fixture.external_ref, selection, time_bucket),
                    *_JITTER_RANGE,
                )
                odds = Decimal(str(baseline * bias * (1 + jitter))).quantize(
                    Decimal("0.01"), rounding=ROUND_HALF_UP
                )
                odds = max(odds, Decimal("1.01"))

                snapshots.append(
                    QuoteSnapshot(
                        event_external_ref=fixture.external_ref,
                        sport_slug=fixture.sport_slug,
                        competition=fixture.competition,
                        home_team=fixture.home_team,
                        away_team=fixture.away_team,
                        starts_at=now + fixture.starts_in,
                        is_live=fixture.is_live,
                        market_slug=fixture.market_slug,
                        selection=selection,
                        odds=odds,
                        fetched_at=now,
                        live_minute=fixture.live_minute,
                        live_score_home=fixture.live_score_home,
                        live_score_away=fixture.live_score_away,
                    )
                )
        return snapshots
