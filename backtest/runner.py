"""Offline two-session scenarios with one continuous account per experiment."""
from collections import defaultdict
from dataclasses import asdict, replace
from decimal import Decimal as D
from contracts.center import Frame, Session
from contracts.gateway import Instruction
from engine.center import evaluate
from strategies.overnight import Snapshot
from paper.broker import Paper
from paper.models import Market
from analytics.performance import attribution, executions, metrics

def run(cfg,initial,costs,cycles,*,exit_depth=400):
    if len(cfg.instances)!=1 or cfg.instances[0].plugin!='snapshot':
        raise ValueError('one snapshot instance per isolated run')
    instance=cfg.instances[0]
    strategy=Snapshot()
    books=cycles[0][0]
    broker=Paper(initial,costs,{b.symbol:b.lot for b in books})
    equity=[]
    parts=defaultdict(lambda:D(0))
    benchmark=D(0)
    decisions=[]
    trades=[]
    sessions=[]
    status="complete"
    for i,(quotes,close_marks,open_marks,exit_marks) in enumerate(cycles):
        before=broker.cash
        if broker.positions():
            raise ValueError('unresolved overnight inventory')
        now=quotes[0].received
        session=Session(now+600,now+63600,False)
        view=Frame(now,now,broker.cash,broker.cash,broker.cash,max([initial,*equity]),
                   True,True,False,quotes)
        events=evaluate(cfg,view,session,{'snapshot':strategy})
        decisions.extend(events)
        lookup={b.symbol:b for b in quotes}
        start=len(broker.fills)
        for e in events:
            if e.kind=='reserve':
                b=lookup[e.symbol]
                qty=e.qty
                while qty and b.ask*qty+costs.charges(b.ask*qty)>e.cost:
                    qty-=b.lot
                if qty:
                    broker.submit(Instruction(f'{i}:{b.symbol}:in','BUY',b.symbol,qty,b.ask),now*1000)
        # Fresh events only. The displayed sizes are independent, incremental liquidity.
        for offset in (1000,4000,6000):
            for b in quotes:
                ask=b.ask-D('.06')
                broker.match(Market(b.symbol,now*1000+offset,ask-D('.01'),ask,400,400))
        broker.expire(session.close*1000)
        for b in quotes:
            mark=close_marks[b.symbol]
            broker.match(Market(b.symbol,session.close*1000,mark,mark,0,0))
        equity.append(broker.account().assets)
        holdings=broker.positions()
        rules={}
        for p in holdings:
            entry=next(o.average for o in broker.orders() if o.ref==f'{i}:{p.symbol}:in')
            rules[p.symbol]=strategy.freeze(instance,session,p.symbol,p.quantity,p.available,entry)
        # First event at open, then a deadline event for holdings that did not trigger.
        submitted=set()
        for offset in (0,int(instance.parameters['exit_after'])):
            t=session.next_open+offset
            for p in broker.positions():
                s=p.symbol
                if s in submitted:
                    continue
                price=(open_marks if not offset else exit_marks)[s]
                q=replace(lookup[s],stamp=t,received=t,bid=price,ask=price+D('.01'),
                          bid_size=400,ask_size=400)
                event=strategy.exit(rules[s],q,t,cfg.account.max_age_seconds)
                decisions.append(event)
                if event.kind=='exit_signal':
                    broker.submit(Instruction(f'{i}:{s}:out','SELL',s,event.qty,price),t*1000)
                    submitted.add(s)
            for delta in (1000,4000,6000,8000,10000,12000,14000):
                for p in broker.positions():
                    s=p.symbol
                    if s in submitted:
                        bid=(open_marks if not offset else exit_marks)[s]+D('.05')
                        broker.match(Market(s,t*1000+delta,bid,bid+D('.01'),exit_depth,exit_depth))
        broker.expire((session.next_open+23400)*1000)
        unresolved={p.symbol for p in broker.positions()}
        if unresolved:
            status='incomplete'
        equity.append(broker.account().assets)
        for p in holdings:
            s=p.symbol
            if s in unresolved:
                continue
            fills=[f for f in broker.fills[start:] if f.symbol==s]
            split=attribution(fills,close_marks[s],open_marks[s])
            trades.append(dict(cycle=i+1,symbol=s,qty=p.quantity,net=sum(split.values()),
                               duration_ms=fills[-1].time-fills[0].time,parts=split))
            for k,v in split.items():
                parts[k]+=v
            # Synthetic flat-cash comparison plus a same-quantity hold to deadline.
            benchmark+=sum((exit_marks[s]-f.price)*f.qty for f in fills if f.side=='BUY')
        sessions.append(dict(cycle=i+1,before=before,after=equity[-1],
                             nav=equity[-1]/initial,net=equity[-1]-before))
        if unresolved:
            break
    net=broker.account().assets-initial
    if status=='complete' and (net!=sum(parts.values()) or net!=sum(broker.closed)):
        raise ArithmeticError('cash, attribution and ledger do not reconcile')
    return dict(cycles=sessions,initial=initial,cash=broker.cash,equity=equity,status=status,trades=trades,
                open_positions=[asdict(p) for p in broker.positions()],
                realized=broker.realized,unrealized=net-broker.realized,
                performance=metrics(initial,equity,broker.closed),
                attribution=dict(parts),execution=executions(broker),
                excess_cash=net,hold_to_deadline_gross=benchmark,
                decisions=[asdict(e) for e in decisions],events=broker.events,
                fills=[asdict(f) for f in broker.fills],
                orders=[asdict(o) for o in broker.orders()])
