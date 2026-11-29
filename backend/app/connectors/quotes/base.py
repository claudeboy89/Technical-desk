"""Common interface every operator's quote-collector connector implements
(section 4: "Implementa una arquitectura hibrida"). Each operator gets its
own connector instance resolved independently (section 3/18), so one
operator's connector raising never has to affect any other operator's
collection — the caller (app.services.quote_collector) is responsible for
isolating failures per agent.

Priority of real sources per section 4: 1) official API, 2) authorized
feed, 3) permitted public sources, 4) Playwright browser automation only
where the operator's terms allow it. No connector here may evade
CAPTCHAs, anti-bot systems, geoblocking, authentication or rate limits,
or use private/hidden endpoints without authorization. Since none of the
seeded operators have a verified authorized integration yet, the only
connector implemented is the simulator (section 15/17: "Cuando no exista
acceso autorizado a una casa, utiliza el simulador y deja explicita la
limitacion") — every quote it produces is a declared simulation, never
presented as real market data.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal


@dataclass(frozen=True)
class QuoteSnapshot:
    """One odds quote for one selection of one market of one event, as
    reported by a single operator at fetch time.

    `event_external_ref` is a stable key the connector uses to refer to
    "the same" real-world event across separate fetch calls (and, when
    operators agree on it, across operators) — matching different
    operators' own internal event identifiers to one canonical Event row
    is a normalization problem real connectors must solve; the simulator
    sidesteps it by construction (section 4, see
    app.connectors.quotes.fixtures).
    """

    event_external_ref: str
    sport_slug: str
    competition: str
    home_team: str
    away_team: str
    starts_at: datetime
    is_live: bool
    market_slug: str
    selection: str
    odds: Decimal
    fetched_at: datetime
    live_minute: int | None = None
    live_score_home: int | None = None
    live_score_away: int | None = None


class OperatorQuoteConnector(ABC):
    @abstractmethod
    def fetch_quotes(
        self,
        sport_slugs: list[str],
        market_slugs: list[str],
        now: datetime,
    ) -> list[QuoteSnapshot]:
        """Return the current quotes this operator offers for the given
        sports/markets. Must raise rather than return partial/fabricated
        data on failure — the caller treats any exception as "this
        operator's agent failed this tick" and keeps every other agent
        running (section 4).
        """
