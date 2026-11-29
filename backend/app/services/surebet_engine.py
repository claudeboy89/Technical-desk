"""Pure arbitrage math and validation (section 5, section 8 Etapa 3).

No database or I/O here — this module only reasons about odds, stakes and
money, so it can be fully covered by fast unit tests. Detection against
live quotes (grouping by event/market, picking the best odds per
selection) and persistence to the `surebets` table are a separate concern
layered on top in Fase 6, once real quote collection exists.

All money and odds are Decimal — arbitrage math is a financial
calculation, and float rounding error is exactly the kind of bug that
would quietly misstate exposure (section 10/12).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal

TWO_PLACES = Decimal("0.01")


class SurebetValidationError(Exception):
    """Raised when a candidate fails validation and must not be treated as
    an executable arbitrage opportunity. `reason` is a stable machine-
    readable code; `detail` is human-readable context.
    """

    def __init__(self, reason: str, detail: str):
        self.reason = reason
        self.detail = detail
        super().__init__(f"{reason}: {detail}")


@dataclass(frozen=True)
class SurebetLegInput:
    operator_id: str
    selection: str
    odds: Decimal
    fetched_at: datetime
    commission_rate: Decimal = Decimal("0")
    min_stake: Decimal | None = None
    max_stake: Decimal | None = None


@dataclass(frozen=True)
class SurebetLegResult:
    operator_id: str
    selection: str
    odds: Decimal
    effective_odds: Decimal
    stake: Decimal
    expected_payout: Decimal
    expected_profit: Decimal


@dataclass(frozen=True)
class SurebetEvaluation:
    legs: list[SurebetLegResult]
    implied_probability_sum: Decimal
    roi_gross_percent: Decimal
    roi_net_percent: Decimal
    total_capital: Decimal
    expected_profit: Decimal = field(init=False)

    def __post_init__(self) -> None:
        # object.__setattr__ because the dataclass is frozen.
        object.__setattr__(
            self, "expected_profit", min(leg.expected_profit for leg in self.legs)
        )


def implied_probability(odds: Decimal) -> Decimal:
    if odds <= 1:
        raise SurebetValidationError("invalid_odds", f"odds must be > 1, got {odds}")
    return Decimal(1) / odds


def implied_probability_sum(odds_list: list[Decimal]) -> Decimal:
    return sum((implied_probability(o) for o in odds_list), Decimal(0))


def is_arbitrage(odds_list: list[Decimal]) -> bool:
    return implied_probability_sum(odds_list) < 1


def roi_percent(probability_sum: Decimal) -> Decimal:
    """ROI = (1/S - 1) * 100 — section 5's formula."""
    if probability_sum <= 0:
        raise SurebetValidationError(
            "invalid_probability_sum", f"probability sum must be > 0, got {probability_sum}"
        )
    return (Decimal(1) / probability_sum - 1) * 100


def effective_odds(odds: Decimal, commission_rate: Decimal) -> Decimal:
    """Odds net of an operator's commission charged on net winnings.

    A stake of 1 returns `odds` gross; the commission is charged only on
    the profit portion (odds - 1), not on the returned stake, which is how
    most exchange/commission models work.
    """
    if not (0 <= commission_rate < 1):
        raise SurebetValidationError(
            "invalid_commission_rate", f"commission_rate must be in [0, 1), got {commission_rate}"
        )
    return 1 + (odds - 1) * (1 - commission_rate)


def distribute_stakes(capital: Decimal, odds_list: list[Decimal]) -> list[Decimal]:
    """Stake_i = Capital * (1/odds_i) / S, rounded to cents and reconciled
    so the stakes sum exactly to `capital` (never more — section 5
    'redondeo', section 10: never commit more capital than available).

    The reconciliation remainder is assigned to the leg with the largest
    raw (pre-rounding) stake, which is also the leg a one-cent shift
    distorts the least in relative terms.
    """
    probability_sum = implied_probability_sum(odds_list)
    raw_stakes = [capital * implied_probability(o) / probability_sum for o in odds_list]
    rounded = [s.quantize(TWO_PLACES, rounding=ROUND_DOWN) for s in raw_stakes]

    remainder = capital.quantize(TWO_PLACES) - sum(rounded)
    if remainder != 0:
        largest_index = max(range(len(raw_stakes)), key=lambda i: raw_stakes[i])
        rounded[largest_index] = (rounded[largest_index] + remainder).quantize(
            TWO_PLACES, rounding=ROUND_HALF_UP
        )
    return rounded


def evaluate_surebet(
    legs: list[SurebetLegInput],
    capital: Decimal,
    required_selections: list[str],
    now: datetime,
    max_quote_age_seconds: int,
    min_roi_percent: Decimal = Decimal("0"),
) -> SurebetEvaluation:
    """Validate a candidate set of legs and, if it is a safely executable
    arbitrage, compute the capital distribution (section 5, section 8
    Etapa 2/3).

    Raises SurebetValidationError with a stable `reason` code on any
    failure — callers (API/execution flow) decide how to surface that to
    the user; this function never silently "fixes" an invalid candidate.
    """
    if len(legs) < 2:
        raise SurebetValidationError("insufficient_legs", "at least 2 legs are required")

    selections = [leg.selection for leg in legs]
    if len(set(selections)) != len(selections):
        raise SurebetValidationError("duplicate_selection", f"duplicate selections in {selections}")

    if sorted(selections) != sorted(required_selections):
        raise SurebetValidationError(
            "incompatible_market",
            f"legs cover {sorted(selections)}, market requires {sorted(required_selections)}",
        )

    for leg in legs:
        age_seconds = (now - leg.fetched_at).total_seconds()
        if age_seconds < 0:
            raise SurebetValidationError(
                "invalid_quote_timestamp", f"{leg.operator_id}/{leg.selection} fetched in the future"
            )
        if age_seconds > max_quote_age_seconds:
            raise SurebetValidationError(
                "stale_quote",
                f"{leg.operator_id}/{leg.selection} quote is {age_seconds:.0f}s old "
                f"(max {max_quote_age_seconds}s)",
            )

    net_odds = [effective_odds(leg.odds, leg.commission_rate) for leg in legs]
    gross_probability_sum = implied_probability_sum([leg.odds for leg in legs])
    net_probability_sum = implied_probability_sum(net_odds)

    if net_probability_sum >= 1:
        raise SurebetValidationError(
            "no_arbitrage",
            f"implied probability sum is {net_probability_sum} (>= 1), no arbitrage after commissions",
        )

    net_roi = roi_percent(net_probability_sum)
    if net_roi < min_roi_percent:
        raise SurebetValidationError(
            "roi_below_minimum", f"net ROI {net_roi:.4f}% is below minimum {min_roi_percent}%"
        )

    stakes = distribute_stakes(capital, net_odds)

    for leg, stake in zip(legs, stakes):
        if leg.min_stake is not None and stake < leg.min_stake:
            raise SurebetValidationError(
                "stake_below_operator_minimum",
                f"{leg.operator_id}/{leg.selection} stake {stake} is below minimum {leg.min_stake}",
            )
        if leg.max_stake is not None and stake > leg.max_stake:
            raise SurebetValidationError(
                "stake_above_operator_maximum",
                f"{leg.operator_id}/{leg.selection} stake {stake} is above maximum {leg.max_stake}",
            )

    results = []
    for leg, net_odd, stake in zip(legs, net_odds, stakes):
        payout = (stake * net_odd).quantize(TWO_PLACES, rounding=ROUND_DOWN)
        results.append(
            SurebetLegResult(
                operator_id=leg.operator_id,
                selection=leg.selection,
                odds=leg.odds,
                effective_odds=net_odd,
                stake=stake,
                expected_payout=payout,
                expected_profit=payout - capital,
            )
        )

    return SurebetEvaluation(
        legs=results,
        implied_probability_sum=net_probability_sum,
        roi_gross_percent=roi_percent(gross_probability_sum),
        roi_net_percent=net_roi,
        total_capital=capital,
    )
