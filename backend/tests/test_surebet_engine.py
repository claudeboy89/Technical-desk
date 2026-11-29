from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from app.services.surebet_engine import (
    SurebetLegInput,
    SurebetValidationError,
    distribute_stakes,
    effective_odds,
    evaluate_surebet,
    implied_probability,
    implied_probability_sum,
    is_arbitrage,
    roi_percent,
)

NOW = datetime(2026, 1, 1, 12, 0, 0, tzinfo=timezone.utc)


def _leg(operator_id, selection, odds, age_seconds=0, commission=Decimal("0"), **kwargs):
    return SurebetLegInput(
        operator_id=operator_id,
        selection=selection,
        odds=Decimal(str(odds)),
        fetched_at=NOW - timedelta(seconds=age_seconds),
        commission_rate=commission,
        **kwargs,
    )


# --- pure math -----------------------------------------------------------


def test_implied_probability():
    assert implied_probability(Decimal("2.0")) == Decimal("0.5")


def test_implied_probability_rejects_odds_at_or_below_one():
    with pytest.raises(SurebetValidationError) as exc:
        implied_probability(Decimal("1"))
    assert exc.value.reason == "invalid_odds"


def test_implied_probability_sum():
    total = implied_probability_sum([Decimal("2.0"), Decimal("4.0"), Decimal("4.0")])
    assert total == Decimal("1")


def test_is_arbitrage_true_when_sum_below_one():
    # 1/2.50 + 1/3.80 + 1/4.20 ≈ 0.9013 < 1
    assert is_arbitrage([Decimal("2.50"), Decimal("3.80"), Decimal("4.20")]) is True


def test_is_arbitrage_false_when_sum_at_or_above_one():
    assert is_arbitrage([Decimal("1.90"), Decimal("3.40"), Decimal("3.90")]) is False


def test_roi_percent_matches_formula():
    # S = 0.95 -> ROI = (1/0.95 - 1) * 100
    s = Decimal("0.95")
    expected = (Decimal(1) / s - 1) * 100
    assert roi_percent(s) == expected
    assert round(expected, 4) == Decimal("5.2632")


def test_effective_odds_with_no_commission_is_unchanged():
    assert effective_odds(Decimal("2.5"), Decimal("0")) == Decimal("2.5")


def test_effective_odds_commission_reduces_only_the_profit_portion():
    # odds 2.0, 10% commission on the 1.0 profit portion -> 1 + 1*0.9 = 1.9
    assert effective_odds(Decimal("2.0"), Decimal("0.10")) == Decimal("1.9")


def test_effective_odds_rejects_out_of_range_commission():
    with pytest.raises(SurebetValidationError) as exc:
        effective_odds(Decimal("2.0"), Decimal("1"))
    assert exc.value.reason == "invalid_commission_rate"


# --- stake distribution ----------------------------------------------------


@pytest.mark.parametrize(
    "odds",
    [
        [Decimal("2.50"), Decimal("3.80"), Decimal("4.20")],
        [Decimal("2.05"), Decimal("2.05")],
        [Decimal("1.50"), Decimal("7.00"), Decimal("11.00")],
        [Decimal("1.33"), Decimal("1.33"), Decimal("1.33"), Decimal("1.33")],
    ],
)
def test_stake_distribution_sums_exactly_to_capital(odds):
    capital = Decimal("1000000.00")
    stakes = distribute_stakes(capital, odds)
    assert sum(stakes) == capital


def test_stake_distribution_never_exceeds_capital_component_wise():
    capital = Decimal("1000000.00")
    odds = [Decimal("2.50"), Decimal("3.80"), Decimal("4.20")]
    stakes = distribute_stakes(capital, odds)
    assert all(stake <= capital for stake in stakes)
    assert all(stake > 0 for stake in stakes)


def test_stake_distribution_profit_is_equal_across_legs_within_rounding():
    capital = Decimal("1000000.00")
    odds = [Decimal("2.50"), Decimal("3.80"), Decimal("4.20")]
    stakes = distribute_stakes(capital, odds)
    payouts = [stake * o for stake, o in zip(stakes, odds)]
    # The defining arbitrage property: whichever outcome wins, the payout
    # (and therefore profit) is the same, modulo cent-level rounding.
    spread = max(payouts) - min(payouts)
    assert spread < Decimal("1.00")


# --- evaluate_surebet: happy path ------------------------------------------


def test_evaluate_surebet_happy_path_football_1x2():
    legs = [
        _leg("betplay", "1", "2.50"),
        _leg("wplay", "X", "3.80"),
        _leg("codere", "2", "4.20"),
    ]
    evaluation = evaluate_surebet(
        legs=legs,
        capital=Decimal("1000000.00"),
        required_selections=["1", "X", "2"],
        now=NOW,
        max_quote_age_seconds=30,
    )
    assert evaluation.implied_probability_sum < 1
    assert evaluation.roi_net_percent > 0
    assert sum(leg.stake for leg in evaluation.legs) == Decimal("1000000.00")
    # Equal-profit property on the actual computed evaluation, not just raw math.
    profits = [leg.expected_profit for leg in evaluation.legs]
    assert max(profits) - min(profits) < Decimal("1.00")
    assert evaluation.expected_profit == min(profits)


def test_evaluate_surebet_gross_and_net_roi_match_when_no_commission():
    legs = [_leg("a", "1", "2.50"), _leg("b", "X", "3.80"), _leg("c", "2", "4.20")]
    evaluation = evaluate_surebet(
        legs=legs,
        capital=Decimal("1000000.00"),
        required_selections=["1", "X", "2"],
        now=NOW,
        max_quote_age_seconds=30,
    )
    assert evaluation.roi_gross_percent == evaluation.roi_net_percent


def test_evaluate_surebet_commission_lowers_net_roi_below_gross():
    legs = [
        _leg("a", "1", "2.50", commission=Decimal("0.05")),
        _leg("b", "X", "3.80", commission=Decimal("0.05")),
        _leg("c", "2", "4.20", commission=Decimal("0.05")),
    ]
    evaluation = evaluate_surebet(
        legs=legs,
        capital=Decimal("1000000.00"),
        required_selections=["1", "X", "2"],
        now=NOW,
        max_quote_age_seconds=30,
    )
    assert evaluation.roi_net_percent < evaluation.roi_gross_percent


# --- evaluate_surebet: rejections ------------------------------------------


def test_rejects_when_not_actually_arbitrage():
    legs = [_leg("a", "1", "1.90"), _leg("b", "X", "3.40"), _leg("c", "2", "3.90")]
    with pytest.raises(SurebetValidationError) as exc:
        evaluate_surebet(
            legs=legs,
            capital=Decimal("1000000"),
            required_selections=["1", "X", "2"],
            now=NOW,
            max_quote_age_seconds=30,
        )
    assert exc.value.reason == "no_arbitrage"


def test_rejects_stale_quote():
    legs = [
        _leg("a", "1", "2.20", age_seconds=5),
        _leg("b", "X", "3.40", age_seconds=45),  # stale
        _leg("c", "2", "3.90", age_seconds=5),
    ]
    with pytest.raises(SurebetValidationError) as exc:
        evaluate_surebet(
            legs=legs,
            capital=Decimal("1000000"),
            required_selections=["1", "X", "2"],
            now=NOW,
            max_quote_age_seconds=30,
        )
    assert exc.value.reason == "stale_quote"


def test_rejects_quote_timestamped_in_the_future():
    legs = [
        _leg("a", "1", "2.20", age_seconds=-10),
        _leg("b", "X", "3.40"),
        _leg("c", "2", "3.90"),
    ]
    with pytest.raises(SurebetValidationError) as exc:
        evaluate_surebet(
            legs=legs,
            capital=Decimal("1000000"),
            required_selections=["1", "X", "2"],
            now=NOW,
            max_quote_age_seconds=30,
        )
    assert exc.value.reason == "invalid_quote_timestamp"


def test_rejects_incomplete_market_coverage():
    # Only "1" and "X" — missing "2", so this is not a full-market hedge.
    legs = [_leg("a", "1", "2.20"), _leg("b", "X", "3.40")]
    with pytest.raises(SurebetValidationError) as exc:
        evaluate_surebet(
            legs=legs,
            capital=Decimal("1000000"),
            required_selections=["1", "X", "2"],
            now=NOW,
            max_quote_age_seconds=30,
        )
    assert exc.value.reason == "incompatible_market"


def test_rejects_duplicate_selection():
    legs = [_leg("a", "1", "2.20"), _leg("b", "1", "2.30"), _leg("c", "2", "3.90")]
    with pytest.raises(SurebetValidationError) as exc:
        evaluate_surebet(
            legs=legs,
            capital=Decimal("1000000"),
            required_selections=["1", "X", "2"],
            now=NOW,
            max_quote_age_seconds=30,
        )
    assert exc.value.reason == "duplicate_selection"


def test_rejects_invalid_odds():
    legs = [_leg("a", "1", "1.00"), _leg("b", "X", "3.40"), _leg("c", "2", "3.90")]
    with pytest.raises(SurebetValidationError) as exc:
        evaluate_surebet(
            legs=legs,
            capital=Decimal("1000000"),
            required_selections=["1", "X", "2"],
            now=NOW,
            max_quote_age_seconds=30,
        )
    assert exc.value.reason == "invalid_odds"


def test_rejects_when_below_minimum_roi_filter():
    # ~2% ROI opportunity
    legs = [_leg("a", "1", "2.10"), _leg("b", "X", "3.60"), _leg("c", "2", "4.20")]
    with pytest.raises(SurebetValidationError) as exc:
        evaluate_surebet(
            legs=legs,
            capital=Decimal("1000000"),
            required_selections=["1", "X", "2"],
            now=NOW,
            max_quote_age_seconds=30,
            min_roi_percent=Decimal("5.0"),
        )
    assert exc.value.reason == "roi_below_minimum"


def test_rejects_stake_above_operator_maximum():
    legs = [
        _leg("a", "1", "2.50", max_stake=Decimal("1000")),
        _leg("b", "X", "3.80"),
        _leg("c", "2", "4.20"),
    ]
    with pytest.raises(SurebetValidationError) as exc:
        evaluate_surebet(
            legs=legs,
            capital=Decimal("1000000"),
            required_selections=["1", "X", "2"],
            now=NOW,
            max_quote_age_seconds=30,
        )
    assert exc.value.reason == "stake_above_operator_maximum"


def test_rejects_stake_below_operator_minimum():
    legs = [
        _leg("a", "1", "2.50", min_stake=Decimal("999999")),
        _leg("b", "X", "3.80"),
        _leg("c", "2", "4.20"),
    ]
    with pytest.raises(SurebetValidationError) as exc:
        evaluate_surebet(
            legs=legs,
            capital=Decimal("1000000"),
            required_selections=["1", "X", "2"],
            now=NOW,
            max_quote_age_seconds=30,
        )
    assert exc.value.reason == "stake_below_operator_minimum"


def test_rejects_insufficient_legs():
    with pytest.raises(SurebetValidationError) as exc:
        evaluate_surebet(
            legs=[_leg("a", "1", "2.20")],
            capital=Decimal("1000000"),
            required_selections=["1", "X", "2"],
            now=NOW,
            max_quote_age_seconds=30,
        )
    assert exc.value.reason == "insufficient_legs"
