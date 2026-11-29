"""Demo fixtures used only by the simulated quote connector (section 15:
no real operator integration is authorized yet, so there is nothing real
to fetch). Every operator's simulator reports the same fixtures under the
same `external_ref`, which is what lets their quotes land on one shared
Event row — a stand-in for the real event-matching step a genuine
multi-operator integration would need (see base.QuoteSnapshot docstring).

Baseline odds below are the "true" probability-implied prices before each
operator's own simulated margin/jitter is applied (see simulator.py) —
they are fictional demo data, never claims about any real match.
"""

from dataclasses import dataclass
from datetime import timedelta


@dataclass(frozen=True)
class DemoFixture:
    external_ref: str
    sport_slug: str
    competition: str
    home_team: str
    away_team: str
    starts_in: timedelta  # relative to "now" at collection time
    is_live: bool
    live_minute: int | None
    live_score_home: int | None
    live_score_away: int | None
    market_slug: str
    baseline_odds: dict[str, float]


DEMO_FIXTURES: list[DemoFixture] = [
    DemoFixture(
        external_ref="demo-football-prematch-1",
        sport_slug="football",
        competition="Liga Demo A",
        home_team="Demo FC",
        away_team="Simulado United",
        starts_in=timedelta(hours=3),
        is_live=False,
        live_minute=None,
        live_score_home=None,
        live_score_away=None,
        market_slug="1x2",
        baseline_odds={"1": 2.60, "X": 3.40, "2": 2.90},
    ),
    DemoFixture(
        external_ref="demo-football-prematch-2",
        sport_slug="football",
        competition="Liga Demo B",
        home_team="Atletico Simulacion",
        away_team="Real Prueba",
        starts_in=timedelta(hours=6),
        is_live=False,
        live_minute=None,
        live_score_home=None,
        live_score_away=None,
        market_slug="1x2",
        baseline_odds={"1": 1.95, "X": 3.60, "2": 4.10},
    ),
    DemoFixture(
        external_ref="demo-football-live-1",
        sport_slug="football",
        competition="Liga Demo A",
        home_team="Agente FC",
        away_team="Conector City",
        starts_in=timedelta(hours=-1),
        is_live=True,
        live_minute=63,
        live_score_home=1,
        live_score_away=1,
        market_slug="1x2",
        baseline_odds={"1": 2.20, "X": 3.10, "2": 3.80},
    ),
]
