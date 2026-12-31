"""Offline cash-only limit simulator. It has no SDK or network dependency."""
from dataclasses import dataclass
from decimal import Decimal as D
from datetime import datetime,timezone
from contracts.gateway import Instruction, Order, Position
from contracts.observation import AccountSnapshot, Quote
from .models import Costs, Market, Fill, ZERO

@dataclass
class Ticket:
    cmd: Instruction
    placed: int
    status: str='open'
    done: int=0
    gross: D=ZERO
    fee: D=ZERO

    @property
    def remaining(self):
        if self.status in ('open','partial'):
            return self.cmd.quantity-self.done
        return 0

@dataclass
class Holding:
    qty: int=0
    basis: D=ZERO
    realized: D=ZERO

class Paper:
    def __init__(self,initial: D,costs: Costs,lots: dict[str,int]):
        if not initial.is_finite() or initial<=0 or any(type(n)!=int or n<=0 for n in lots.values()):
            raise ValueError('invalid initial account')
        self.initial=self.cash=initial
        self.lots=dict(lots)
        self.costs=costs
        self.clock=-1
        self.tickets={}
        self.holdings={}
        self.marks={}
        self.fills=[]
        self.closed=[]
        self.events=[]
        self.realized=ZERO
        self.paused=False

    def _clock(self,t):
        if type(t)!=int or t<self.clock:
            raise ValueError('time moved backwards')
        self.clock=t

    def _state(self,ticket,status):
        ticket.status=status
        self.events.append((self.clock,ticket.cmd.key,status,ticket.done))

    @property
    def frozen(self):
        total=ZERO
        for o in self.tickets.values():
            if o.remaining and o.cmd.action=='BUY':
                value=o.remaining*o.cmd.price
                total+=value+self.costs.charges(o.gross+value)-o.fee
        return total

    @property
    def available(self):
        return self.cash-self.frozen

    def sellable(self,symbol):
        frozen=sum(o.remaining for o in self.tickets.values()
                   if o.cmd.symbol==symbol and o.cmd.action=='SELL')
        return self.holdings.get(symbol,Holding()).qty-frozen

    def positions(self):
        return [Position(s,h.qty,self.sellable(s)) for s,h in self.holdings.items() if h.qty]

    def orders(self):
        return [Order(c.key,c.symbol,c.action,c.quantity,o.done,
                      o.gross/o.done if o.done else ZERO,o.status)
                for o in self.tickets.values() for c in (o.cmd,)]

    def snapshot(self,symbols):
        return [Quote(s,self.marks[s][1],datetime.fromtimestamp(self.marks[s][0]/1000,timezone.utc),
                      False) for s in symbols]

    def account(self):
        value=sum((p.quantity*self.marks[p.symbol][1] for p in self.positions()),ZERO)
        return AccountSnapshot(self.cash+value,self.cash,value,len(self.positions()),len(self.tickets))

    def submit(self,c: Instruction,now: int):
        if not c.key or c.key in self.tickets:
            raise ValueError('missing or reused order key')
        self._clock(now)
        o=Ticket(c,now)
        valid=(not self.paused and c.action in ('BUY','SELL') and c.symbol in self.lots
               and type(c.quantity)==int and c.quantity>0 and not c.quantity%self.lots[c.symbol]
               and isinstance(c.price,D) and c.price.is_finite() and c.price>0
               and not c.price%self.costs.tick)
        if valid and c.action=='BUY':
            value=c.price*c.quantity
            valid=value+self.costs.charges(value)<=self.available
        elif valid:
            valid=c.quantity<=self.sellable(c.symbol)
        self.tickets[c.key]=o
        self._state(o,'open' if valid else 'rejected')
        return o.status

    def cancel(self,key,now):
        self._clock(now)
        o=self.tickets[key]
        if o.remaining:
            self._state(o,'cancelled')
        return o.status

    def expire(self,now):
        self._clock(now)
        for o in self.tickets.values():
            if o.remaining:
                self._state(o,'expired')

    def pause(self,now):
        self._clock(now)
        self.paused=True
        for key in self.tickets:
            self.cancel(key,now)

    def match(self,m: Market):
        if m.symbol not in self.lots or m.time<=self.marks.get(m.symbol,(-1,None))[0]:
            raise ValueError('unknown or duplicate market event')
        self._clock(m.time)
        self.marks[m.symbol]=(m.time,m.bid)
        lot=self.lots[m.symbol]
        capacity={True:int(m.ask_qty*self.costs.participation),
                  False:int(m.bid_qty*self.costs.participation)}
        for o in self.tickets.values():
            c=o.cmd
            if not o.remaining or c.symbol!=m.symbol or o.placed>=m.time:
                continue
            earliest=m.start if m.start is not None else m.time
            if o.placed+self.costs.delay>earliest:
                continue
            buy=c.action=='BUY'
            price=m.price(buy,c.price,self.costs)
            n=min(capacity[buy]//lot*lot,o.remaining)
            if price is None or not n:
                continue
            amount=n*price
            fee=self.costs.charges(o.gross+amount)-o.fee
            if not buy and self.available+amount<fee:
                self._state(o,'cancelled')
                continue
            h=self.holdings.setdefault(c.symbol,Holding())
            if buy:
                self.cash-=amount+fee
                h.qty+=n
                h.basis+=amount+fee
            else:
                self.cash+=amount-fee
                basis=h.basis if n==h.qty else h.basis*n/h.qty
                h.basis-=basis
                h.qty-=n
                gain=amount-fee-basis
                self.realized+=gain
                h.realized+=gain
                if not h.qty:
                    self.closed.append(h.realized)
                    del self.holdings[c.symbol]
            o.done+=n
            o.gross+=amount
            o.fee+=fee
            capacity[buy]-=n
            if m.start is not None:
                capacity[not buy]-=n
            impact=max(ZERO,price-m.ask if buy else m.bid-price)*n
            self.fills.append(Fill(c.key,c.symbol,c.action,m.time,n,price,fee,m.time-o.placed,impact))
            self._state(o,'filled' if o.done==c.quantity else 'partial')
