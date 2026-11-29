from decimal import Decimal

from pydantic import BaseModel, ConfigDict


class BankrollRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    currency: str
    available_capital: Decimal
    committed_capital: Decimal
    reserved_capital: Decimal
    realized_profit: Decimal
    realized_loss: Decimal
