"""SDK-independent paper trading data. Prices and amounts use Decimal."""
from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol
from .observation import AccountSnapshot, Quote

@dataclass(frozen=True)
class Position:
    symbol: str
    quantity: int
    available: int

@dataclass(frozen=True)
class Order:
    ref: str
    symbol: str
    side: str
    quantity: int
    filled: int
    average: Decimal
    status: str

class ReadPort(Protocol):
    def account(self) -> AccountSnapshot: ...
    def positions(self) -> list[Position]: ...
    def orders(self) -> list[Order]: ...
    def snapshot(self, symbols: list[str]) -> list[Quote]: ...
@dataclass(frozen=True)
class Instruction:
    key: str
    action: str
    symbol: str
    quantity: int
    price: Decimal
    ref: str = ''
