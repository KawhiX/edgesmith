"""Single-snapshot strategy contracts; no time series or previous close."""
from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol, Mapping
from .preview import Exposure

@dataclass(frozen=True)
class Book:
    symbol: str
    bid: Decimal
    ask: Decimal
    bid_size: int
    ask_size: int
    lot: int
    stamp: int
    received: int
    suspended: bool = False

    @property
    def price(self):
        return self.ask

@dataclass(frozen=True)
class Session:
    close: int
    next_open: int
    half_day: bool
    opened_today: tuple[str,...] = ()

@dataclass(frozen=True)
class Frame:
    now: int
    balance_time: int
    equity: Decimal
    cash: Decimal
    day_start: Decimal
    peak: Decimal
    market_open: bool
    reconciled: bool
    halted: bool
    quotes: tuple[Book,...]
    exposure: tuple[Exposure,...] = ()

@dataclass(frozen=True)
class Assessment:
    symbol: str
    reason: str
    score: Decimal | None = None

@dataclass(frozen=True)
class CandidatePrice:
    symbol: str
    price: Decimal
    lot: int

class Selector(Protocol):
    def assess(self, parameters: Mapping[str,str], books: Mapping[str,Book],
               session: Session, now: int) -> tuple[Assessment,...]: ...


def usable(b,now,age):
    return (type(b) is Book and b.suspended is False
            and all(type(v) is int and v>0 for v in (b.lot,b.bid_size,b.ask_size))
            and all(type(v) is int for v in (b.stamp,b.received))
            and now-age<=b.stamp<=b.received<=now
            and all(isinstance(v,Decimal) and v.is_finite() for v in (b.bid,b.ask))
            and 0<b.bid<=b.ask)

@dataclass(frozen=True)
class OvernightExit:
    owner: str
    version: str
    symbol: str
    held: int
    available: int
    entry: Decimal
    take_profit: Decimal
    stop_loss: Decimal
    opens: int
    deadline: int
