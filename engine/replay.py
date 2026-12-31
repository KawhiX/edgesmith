"""Only deliver completed and already received candles to the decision layer."""
from contracts.history import validate

def replay(spec,rows,clock):
    ordered=iter(sorted(validate(spec,rows),key=lambda r:(r.received,r.end,r.symbol)))
    upcoming=next(ordered,None)
    latest={}
    previous=None
    for now in clock:
        if type(now)!=int or (previous is not None and now<=previous):
            raise ValueError('回放时钟必须严格递增')
        previous=now
        while upcoming is not None and upcoming.received<=now:
            old=latest.get(upcoming.symbol)
            if old is None or upcoming.end>old.end:
                latest[upcoming.symbol]=upcoming
            upcoming=next(ordered,None)
        yield now,tuple(latest[s] for s in sorted(latest))

def to_ticks(bars, instruments, now, currency):
    from contracts.preview import Tick
    for b in bars:
        item=instruments.at(b.symbol,now)
        if (item.symbol!=b.symbol or item.currency!=currency or item.known_at>now
                or b.end>now or b.received>now):
            raise ValueError('标的资料或行情在当前截点不可用')
        yield Tick(b.symbol,b.close,item.previous_close,item.lot,b.end,b.received)
