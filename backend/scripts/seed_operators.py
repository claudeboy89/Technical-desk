"""Seed the six initial operators from the project spec (section 3).

Each gets a SIMULATED connector by default — no operator has a verified
authorized integration yet, so the simulator is the only safe default
(section 15/17 Fase 7).
"""

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from app.db.session import SessionLocal  # noqa: E402
from app.models.agent import Agent, AgentConfiguration  # noqa: E402
from app.models.enums import AgentStatus, ConnectorType, OperatorStatus  # noqa: E402
from app.models.operator import Operator  # noqa: E402

INITIAL_OPERATORS = [
    {"slug": "betplay", "name": "BetPlay", "country": "CO"},
    {"slug": "wplay", "name": "Wplay", "country": "CO"},
    {"slug": "1xbet", "name": "1xBet", "country": "INT"},
    {"slug": "stake", "name": "Stake", "country": "INT"},
    {"slug": "betsson", "name": "Betsson", "country": "INT"},
    {"slug": "codere", "name": "Codere", "country": "CO"},
]


def run() -> None:
    db = SessionLocal()
    try:
        for data in INITIAL_OPERATORS:
            existing = db.query(Operator).filter(Operator.slug == data["slug"]).first()
            if existing:
                print(f"skip (exists): {data['slug']}")
                continue

            operator = Operator(
                status=OperatorStatus.PAUSED,
                connector_type=ConnectorType.SIMULATED,
                **data,
            )
            db.add(operator)
            db.flush()

            agent = Agent(operator_id=operator.id, status=AgentStatus.STOPPED)
            db.add(agent)
            db.flush()

            db.add(AgentConfiguration(agent_id=agent.id, enabled=False))
            print(f"created: {data['slug']}")

        db.commit()
    finally:
        db.close()


if __name__ == "__main__":
    run()
