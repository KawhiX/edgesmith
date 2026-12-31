"""Single currency simulation. All event and order times are integer milliseconds."""
from dataclasses import dataclass
from decimal import Decimal as D, ROUND_CEILING, ROUND_FLOOR, ROUND_HALF_UP

ZERO=D(0)

@dataclass(frozen=True)
class Costs:
    minimum: D=ZERO
    commission: D=ZERO
    flat: D=ZERO
    tax: D=ZERO
    slip_bps: D=ZERO
    participation: D=D(1)
    delay: int=0
    tick: D=D('.01')

    def __post_init__(self):
        for x in (self.minimum,self.commission,self.flat,self.tax,self.slip_bps,self.participation,self.tick):
            if not isinstance(x,D) or not x.is_finite() or x<0:
                raise ValueError('invalid cost parameter')
        if (type(self.delay)!=int or self.delay<0 or not 0<self.participation<=1
                or not self.tick or self.slip_bps>=10000 or self.commission+self.tax>=1):
            raise ValueError('invalid execution parameters')

    def charges(self,notional):
        if not notional:
            return ZERO
        # Apply the minimum and fixed charge once to cumulative executed value.
        value=max(self.minimum,notional*self.commission)+self.flat+notional*self.tax
        return value.quantize(D('.01'),rounding=ROUND_HALF_UP)

    def impact(self,price,buy):
        raw=price*(1+self.slip_bps/10000*(1 if buy else -1))
        return (raw/self.tick).to_integral_value(rounding=ROUND_CEILING if buy else ROUND_FLOOR)*self.tick

@dataclass(frozen=True)
class Market:
    symbol: str
    time: int
    bid: D
    ask: D
    bid_qty: int
    ask_qty: int
    start: int|None=None
    low: D|None=None
    high: D|None=None

    def __post_init__(self):
        if (type(self.time)!=int or any(type(n)!=int or n<0 for n in (self.ask_qty,self.bid_qty))
                or not all(isinstance(p,D) and p.is_finite() for p in (self.bid,self.ask))
                or not 0<self.bid<=self.ask):
            raise ValueError('invalid quote')
        if self.start is not None:
            if (type(self.start)!=int or self.start>=self.time or self.bid!=self.ask
                    or self.bid_qty!=self.ask_qty or self.low is None or self.high is None
                    or not 0<self.low<=self.bid<=self.high):
                raise ValueError('invalid bar')

    def price(self, buy, limit, costs):
        # For bars, bid=ask=open. A touch alone gives no evidence of a fill.
        base=self.ask if buy else self.bid
        if self.start is not None:
            if (buy and self.low>=limit) or (not buy and self.high<=limit):
                return None
            base=min(base,limit) if buy else max(base,limit)
        result=costs.impact(base,buy)
        if result<=0 or (buy and result>limit) or (not buy and result<limit):
            return None
        if self.start is not None and not self.low<=result<=self.high:
            return None
        return result

@dataclass(frozen=True)
class Fill:
    ref: str
    symbol: str
    side: str
    time: int
    qty: int
    price: D
    fee: D
    latency: int
    impact: D
