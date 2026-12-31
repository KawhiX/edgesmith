"""Portfolio returns use marked equity; trade statistics use closed cycles."""
from decimal import Decimal as D
from statistics import stdev
from math import sqrt

def attribution(fills,close,opening):
    buys=[f for f in fills if f.side=='BUY']
    sells=[f for f in fills if f.side=='SELL']
    n=sum(f.qty for f in buys)
    if not n or n!=sum(f.qty for f in sells) or len({f.symbol for f in fills})!=1:
        raise ValueError('one fully closed overnight cycle required')
    return dict(entry_to_close=sum(f.qty*(close-f.price) for f in buys),
                overnight=n*(opening-close),
                open_to_exit=sum(f.qty*(f.price-opening) for f in sells),
                costs=-sum(f.fee for f in fills))

def metrics(initial,equity,closed):
    peak=last=initial
    dd=D(0)
    duration=longest=0
    daily=[]
    for x in equity:
        if last<=0 or x<0:
            raise ValueError('invalid equity path')
        daily.append(x/last-1)
        last=x
        peak=max(peak,x)
        dd=max(dd,1-x/peak)
        duration=duration+1 if x<peak else 0
        longest=max(longest,duration)
    wins=[x for x in closed if x>0]
    losses=[-x for x in closed if x<0]
    streak=worst=0
    for pnl in closed:
        streak=streak+1 if pnl<0 else 0
        worst=max(streak,worst)
    factor=sum(wins,D(0))/sum(losses) if losses else None
    result=dict(net=last-initial,return_rate=last/initial-1,max_drawdown=dd,
                underwater_days=longest,daily=daily,worst_day=min(daily,default=None),
                closed=len(closed),longest_loss_streak=worst,
                win_rate=D(len(wins))/len(closed) if closed else None,
                expectancy=sum(closed)/len(closed) if closed else None,
                profit_factor=factor,payoff=factor*len(losses)/len(wins) if losses and wins else None,
                without_best_trade=sum(closed)-max(closed) if closed else None,
                annualized=None,volatility=None,sharpe=None,sortino=None,calmar=None)
    if daily and max(daily)>-1:
        growth=D(1)
        for x in daily:
            growth*=1+x
        result['without_best_day']=growth/(1+max(daily))-1
    if len(daily)>=30:
        mean=float(sum(daily)/len(daily))
        vol=float(stdev(daily))
        downside=sqrt(sum(min(0,float(x))**2 for x in daily)/len(daily))
        annual=float(last/initial)**(252/len(daily))-1
        result.update(annualized=annual,volatility=vol*sqrt(252),
                      sharpe=mean/vol*sqrt(252) if vol else None,
                      sortino=mean/downside*sqrt(252) if downside else None,
                      calmar=annual/float(dd) if dd else None)
    return result

def executions(broker):
    tickets=list(broker.tickets.values())
    accepted=[o for o in tickets if o.status!='rejected']
    n=len(accepted)
    volume=sum(o.cmd.quantity for o in accepted)
    fee=sum((f.fee for f in broker.fills),D(0))
    gross=broker.account().assets-broker.initial+fee
    filled=[o for o in accepted if o.done]
    flat=len(filled)*broker.costs.flat
    commission=sum((max(broker.costs.minimum,o.gross*broker.costs.commission) for o in filled),D(0))
    tax=sum((o.gross*broker.costs.tax for o in filled),D(0))
    return dict(orders=len(tickets),rejected=len(tickets)-n,flat=flat,commission=commission,
                tax=tax,rounding=fee-flat-commission-tax,
                cancelled=sum(o.status=='cancelled' for o in accepted),
                expired=sum(o.status=='expired' for o in accepted),
                partial=sum(0<o.done<o.cmd.quantity for o in accepted),
                filled_rate=D(sum(o.done for o in accepted))/volume if volume else None,
                completed_rate=D(sum(o.status=='filled' for o in accepted))/n if n else None,
                turnover=sum((f.qty*f.price for f in broker.fills),D(0))/broker.initial,
                fees=fee,gross=gross,fee_share=fee/gross if gross>0 else None,
                impact=sum((f.impact for f in broker.fills),D(0)),
                mean_delay_ms=sum(f.latency for f in broker.fills)/len(broker.fills) if broker.fills else None)
