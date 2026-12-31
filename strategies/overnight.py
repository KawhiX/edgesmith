"""Candidate S1: instantaneous displayed liquidity. No historical input."""
from decimal import Decimal as D, InvalidOperation
from contracts.center import Assessment, OvernightExit, usable
from contracts.preview import Event

def settings(p):
    keys={'pool','max_spread_bps','min_depth_lots','weight_spread','take_profit',
          'stop_loss','start_before','end_before','exit_after','max_daily'}
    if set(p)!=keys:
        raise ValueError('快照策略参数缺失或未注册')
    pool=tuple(s.strip() for s in p['pool'].split(','))
    if not all(pool) or len(set(pool))!=len(pool):
        raise ValueError('股票池为空或重复')
    try:
        x={k:D(v) for k,v in p.items() if k!='pool'}
        if not all(v.is_finite() and v>=0 for v in x.values()):
            raise ValueError('参数非有限值或为负')
        for k in ('max_daily','min_depth_lots','start_before','end_before','exit_after'):
            if not p[k].isascii() or not p[k].isdigit() or not x[k]:
                raise ValueError('时间和数量需要正整数')
        if (x['weight_spread']>1 or not x['max_spread_bps']
                or not 0<x['take_profit']<=1 or not 0<x['stop_loss']<=1
                or x['start_before']<=x['end_before']):
            raise ValueError('权重、阈值或时间窗无效')
    except InvalidOperation:
        raise ValueError('无效策略参数') from None
    return pool,x

def liquidity(b,x):
    spread=(b.ask-b.bid)*10000/b.ask
    depth=D(min(b.bid_size,b.ask_size))/b.lot
    if spread>x['max_spread_bps']:
        return Assessment(b.symbol,'价差过大')
    if depth<x['min_depth_lots']:
        return Assessment(b.symbol,'双边深度不足')
    weight=x['weight_spread']
    tight=1-spread/x['max_spread_bps']
    size=min(D(1),depth/(2*x['min_depth_lots']))
    score=100*(weight*tight+(1-weight)*size)
    return Assessment(b.symbol,f'价差 {spread:.2f}bp，双边较小档 {depth:.1f} 手',score)

class Snapshot:

    def assess(self,parameters,books,session,now):
        pool,x=settings(parameters)
        if session.half_day is not False:
            return (Assessment('','半日市或日历未确认'),)
        if not x['end_before']<=session.close-now<=x['start_before']:
            return (Assessment('','不在入场窗口'),)
        return tuple(liquidity(books[s],x) if s in books else Assessment(s,'当前盘口不可用')
                     for s in sorted(pool))

    def freeze(self,instance,session,symbol,held,available,entry):
        pool,x=settings(instance.parameters)
        if symbol not in pool or session.next_open<=session.close:
            raise ValueError('标的或下一交易日无效')
        return OvernightExit(instance.name,instance.version,symbol,held,available,entry,
                        x['take_profit'],x['stop_loss'],session.next_open,session.next_open+int(x['exit_after']))

    def exit(self,rule,b,now,age):
        if now<rule.opens or b.stamp<rule.opens or not usable(b,now,age) or rule.symbol!=b.symbol:
            return Event('blocked',rule.owner,rule.symbol,'缺少有效买盘')
        if (not rule.version or not 0<rule.available<=rule.held or rule.entry<=0
                or not 0<rule.take_profit<=1 or not 0<rule.stop_loss<=1):
            return Event('blocked',rule.owner,rule.symbol,'退出参数或数量无效')
        if b.bid<=rule.entry*(1-rule.stop_loss):
            reason='止损'
        elif b.bid>=rule.entry*(1+rule.take_profit):
            reason='止盈'
        elif now>=rule.deadline:
            reason='到期'
        else:
            return Event('hold',rule.owner,rule.symbol,'未触发')
        return Event('exit_signal',rule.owner,rule.symbol,reason,rule.available)
