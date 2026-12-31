from decimal import Decimal

def block(policy, view):
    if policy.halt or view.halted is not False:
        return '急停'
    if view.market_open is not True or view.reconciled is not True:
        return '未开市或未对账'
    if not 0<=view.now-view.balance_time<=policy.max_age_seconds:
        return '账户快照失效'
    for n in (view.equity,view.peak,view.day_start,view.cash):
        if not isinstance(n,Decimal) or not n.is_finite() or n<=0:
            return '资产无效或现金不足'
    if view.cash>view.equity or view.peak<max(view.equity,view.day_start):
        return '净值口径冲突'
    if view.equity<=view.day_start*(1-policy.daily_loss):
        return '触及日亏损上限'
    if view.equity<=view.peak*(1-policy.drawdown):
        return '触及回撤上限'
    for x in view.exposure:
        if not x.owner or not x.symbol or any(not isinstance(n,Decimal) or not n.is_finite() or n<0
                                            for n in (x.held,x.pending)):
            return '持仓或在途金额无效'
    if sum(x.held for x in view.exposure)+view.cash>view.equity:
        return '持仓与现金超过净资产'
    return ''

def eligible(q, now, age):
    return (q.suspended is False and type(q.lot) is int and q.lot>0
            and now-age<=q.stamp<=q.received<=now
            and all(isinstance(n,Decimal) and n.is_finite() and n>0 for n in (q.price,q.previous)))
