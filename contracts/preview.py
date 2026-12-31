"""Immutable inputs for one offline decision. All timestamps are UTC epoch seconds."""
from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol, Mapping

@dataclass(frozen=True)
class Tick:
    symbol: str
    price: Decimal
    previous: Decimal
    lot: int
    stamp: int
    received: int
    suspended: bool = False

@dataclass(frozen=True)
class Exposure:
    owner: str
    symbol: str
    held: Decimal
    pending: Decimal

@dataclass(frozen=True)
class View:
    now: int
    balance_time: int
    equity: Decimal
    cash: Decimal  # before pending buys are reserved
    day_start: Decimal
    peak: Decimal
    market_open: bool
    reconciled: bool
    halted: bool
    quotes: tuple[Tick,...]
    exposure: tuple[Exposure,...] = ()

class Strategy(Protocol):
    def __call__(self, parameters: Mapping[str,str], quotes: tuple[Tick,...]) -> tuple[str,...]: ...

@dataclass(frozen=True)
class Event:
    kind: str
    owner: str
    symbol: str
    reason: str
    qty: int = 0
    cost: Decimal = Decimal(0)

@dataclass(frozen=True)
class ExitRule:
    owner: str
    version: str
    symbol: str
    held: int
    available: int
    entry: Decimal
    take_profit: Decimal
    stop_loss: Decimal
    deadline: int
