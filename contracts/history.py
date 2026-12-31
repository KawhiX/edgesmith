"""Offline history contracts. All windows are [start,end) UTC epoch seconds."""
from dataclasses import dataclass
from decimal import Decimal
from typing import Iterable, Protocol

@dataclass(frozen=True)
class Dataset:
    source: str
    version: str
    interval: str
    adjustment: str
    symbols: tuple[str,...]
    windows: tuple[tuple[int,int],...]

@dataclass(frozen=True, order=True)
class Candle:
    start: int
    symbol: str
    end: int
    received: int
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: int

class HistoricalDataProvider(Protocol):
    def fetch(self, spec: Dataset) -> Iterable[Candle]: ...

class HistoryStore(Protocol):
    def save(self, spec: Dataset, rows: Iterable[Candle]) -> str: ...
    def load(self, key: str) -> tuple[Dataset,tuple[Candle,...]]: ...

def validate(spec, rows):
    """Strict complete batches only; never silently impute missing market data."""
    if (not spec.source or not spec.version or spec.adjustment!='raw'
            or spec.interval not in ('1m','1d') or not spec.symbols or not spec.windows
            or len(set(spec.symbols))!=len(spec.symbols) or not all(spec.symbols)):
        raise ValueError('无效数据集或未支持的周期、复权方式')
    previous=None
    for start,end in spec.windows:
        if (type(start)!=int or type(end)!=int or start>=end
                or (previous is not None and start<previous)
                or (spec.interval=='1m' and end-start!=60)):
            raise ValueError('时间窗口冲突或周期不符')
        previous=end
    needed={(start,end,s) for start,end in spec.windows for s in spec.symbols}
    data=tuple(rows)
    for r in data:
        key=r.start,r.end,r.symbol
        if key not in needed:
            raise ValueError('重复或不在计划内的行情')
        needed.remove(key)
        if (any(type(x)!=int for x in (r.start,r.end,r.received,r.volume))
                or r.volume<0 or r.received<r.end):
            raise ValueError('时间或成交量无效')
        prices=r.open,r.high,r.low,r.close
        if (not all(isinstance(p,Decimal) and p.is_finite() and p>0 for p in prices)
                or min(prices)!=r.low or max(prices)!=r.high):
            raise ValueError('价格不符合 OHLC 约束')
    if needed:
        raise ValueError(f'缺少 {len(needed)} 根行情，首个缺口 {min(needed)}')
    return tuple(sorted(data))

@dataclass(frozen=True)
class Instrument:
    symbol: str
    currency: str
    lot: int
    previous_close: Decimal
    known_at: int

class InstrumentProvider(Protocol):
    def at(self, symbol: str, as_of: int) -> Instrument: ...

class SessionProvider(Protocol):
    def sessions(self, market: str, trading_day: str) -> tuple[tuple[int,int],...]: ...
