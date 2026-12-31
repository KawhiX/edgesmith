from dataclasses import dataclass
from decimal import Decimal
from datetime import datetime

@dataclass(frozen=True)
class AccountSnapshot:
    assets: Decimal
    cash: Decimal
    market_value: Decimal
    positions: int
    orders: int

@dataclass(frozen=True)
class Quote:
    symbol: str
    price: Decimal
    updated: datetime
    suspended: bool

def age_status(updated, received, max_seconds):
    age = (received - updated).total_seconds()
    return round(age, 1), ('时间异常' if age < 0 else '过期' if age > max_seconds else '近期')
