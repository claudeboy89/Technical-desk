"""Capital ledger operations (section 10). Every function here is the
only place allowed to mutate Bankroll's numeric fields — callers must
never add/subtract available_capital etc. directly, so the fields always
reconcile with the Transaction history (see models.bankroll.Bankroll).
"""

from __future__ import annotations

import uuid
from decimal import Decimal

from sqlalchemy.orm import Session

from app.models.bankroll import Bankroll, Transaction
from app.models.enums import TransactionType


class InsufficientCapitalError(Exception):
    def __init__(self, available: Decimal, requested: Decimal):
        self.available = available
        self.requested = requested
        super().__init__(
            f"insufficient available capital: requested {requested}, available {available}"
        )


def get_or_create_bankroll(db: Session, user_id: uuid.UUID) -> Bankroll:
    bankroll = db.query(Bankroll).filter(Bankroll.user_id == user_id).first()
    if bankroll is None:
        bankroll = Bankroll(user_id=user_id)
        db.add(bankroll)
        db.flush()
    return bankroll


def reserve_capital(
    db: Session, bankroll: Bankroll, amount: Decimal, execution_id: uuid.UUID
) -> None:
    """Move capital from available to reserved ahead of authorization
    (section 8 Etapa 5). Never reserves more than is actually available.
    """
    if amount > bankroll.available_capital:
        raise InsufficientCapitalError(Decimal(bankroll.available_capital), amount)
    bankroll.available_capital = Decimal(bankroll.available_capital) - amount
    bankroll.reserved_capital = Decimal(bankroll.reserved_capital) + amount
    db.add(bankroll)
    db.add(
        Transaction(
            bankroll_id=bankroll.id,
            execution_id=execution_id,
            type=TransactionType.STAKE_RESERVED,
            amount=-amount,
            note="Capital reservado al autorizar la ejecución",
        )
    )


def release_reservation(
    db: Session, bankroll: Bankroll, amount: Decimal, execution_id: uuid.UUID, note: str
) -> None:
    """Return previously reserved capital to available — used when a leg
    is rejected, or an execution is cancelled before submission.
    """
    if amount <= 0:
        return
    bankroll.reserved_capital = Decimal(bankroll.reserved_capital) - amount
    bankroll.available_capital = Decimal(bankroll.available_capital) + amount
    db.add(bankroll)
    db.add(
        Transaction(
            bankroll_id=bankroll.id,
            execution_id=execution_id,
            type=TransactionType.STAKE_RELEASED,
            amount=amount,
            note=note,
        )
    )


def commit_reserved_stake(db: Session, bankroll: Bankroll, amount: Decimal) -> None:
    """Reclassify reserved capital as committed once an operator has
    accepted the bet — the money has left our control pending settlement.
    No cash actually moved relative to the bankroll total, so this is not
    logged as a Transaction (see Bankroll/Transaction docstrings).
    """
    bankroll.reserved_capital = Decimal(bankroll.reserved_capital) - amount
    bankroll.committed_capital = Decimal(bankroll.committed_capital) + amount
    db.add(bankroll)


def settle_stake(
    db: Session,
    bankroll: Bankroll,
    execution_id: uuid.UUID,
    stake: Decimal,
    payout: Decimal,
) -> None:
    """Settle one committed stake once its real result is known (section
    10: a bet is never profit until settled). `payout` is 0 for a lost
    bet, or stake*accepted_odds for a won one.
    """
    bankroll.committed_capital = Decimal(bankroll.committed_capital) - stake
    profit = payout - stake
    if payout > 0:
        bankroll.available_capital = Decimal(bankroll.available_capital) + payout
    if profit >= 0:
        bankroll.realized_profit = Decimal(bankroll.realized_profit) + profit
    else:
        bankroll.realized_loss = Decimal(bankroll.realized_loss) + (-profit)
    db.add(bankroll)
    if payout > 0:
        db.add(
            Transaction(
                bankroll_id=bankroll.id,
                execution_id=execution_id,
                type=TransactionType.PAYOUT,
                amount=payout,
                note=f"Liquidación de apuesta (stake {stake})",
            )
        )
