"""Seeds the Sport/Market reference rows the arbitrage detector needs to
know a market's exact selection set (section 5: never compare markets
that aren't exactly equivalent). Football/1X2 is the only one Fase 2/3
targeted; more sports/markets are added here as they're supported.
"""

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from app.db.session import SessionLocal  # noqa: E402
from app.models.market import Market  # noqa: E402
from app.models.sport import Sport  # noqa: E402

SPORTS = [{"slug": "football", "name": "Fútbol"}]

MARKETS = [
    {"slug": "1x2", "name": "Ganador (1X2)", "sport_slug": "football", "selections": ["1", "X", "2"]},
]


def run() -> None:
    db = SessionLocal()
    try:
        for data in SPORTS:
            if not db.query(Sport).filter(Sport.slug == data["slug"]).first():
                db.add(Sport(**data))
                print(f"created sport: {data['slug']}")
            else:
                print(f"skip (exists): sport {data['slug']}")

        for data in MARKETS:
            if not db.query(Market).filter(Market.slug == data["slug"]).first():
                db.add(Market(**data))
                print(f"created market: {data['slug']}")
            else:
                print(f"skip (exists): market {data['slug']}")

        db.commit()
    finally:
        db.close()


if __name__ == "__main__":
    run()
