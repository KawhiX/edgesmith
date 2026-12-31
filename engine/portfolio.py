"""Sequential reservations scoped to one preview. No persistence or broker actions."""
from decimal import Decimal as D
from contracts.preview import Exposure, Event

def ceiling(account, instance):
    a,b=account.limits,instance.limits
    return min(a.max_total,b.max_total,min(a.max_symbol,b.max_symbol)*min(a.max_positions,b.max_positions))

class Portfolio:
    def __init__(self, policy, view):
        self.policy=policy
        self.equity=view.equity
        self.cash=view.cash-sum(x.pending for x in view.exposure)
        self.rows=[x for x in view.exposure if x.held+x.pending>0]

    def reserve(self, instance, quote, max_shares=None):
        name, symbol=instance.name,quote.symbol
        def reject(reason):
            return Event('reject',name,symbol,reason)
        if any(x.symbol==symbol for x in self.rows):
            return reject('标的已有持仓或在途占用')
        bounds={'现金':self.cash}
        for label,limit,rows in (
            ('账户',self.policy.limits,self.rows),
            ('实例',instance.limits,[x for x in self.rows if x.owner==name])):
            if len({x.symbol for x in rows})>=limit.max_positions:
                return reject(label+'持股数上限')
            bounds[label+'总额']=self.equity*limit.max_total-sum(x.held+x.pending for x in rows)
            bounds[label+'单股']=self.equity*limit.max_symbol
        if max_shares is not None:
            bounds['卖一可见量']=quote.price*max_shares+self.policy.fee_reserve
        reason=min(bounds,key=bounds.get)
        budget=bounds[reason]-self.policy.fee_reserve
        unit=quote.price*quote.lot
        if budget<unit:
            return reject(reason+'不足一手含费预算')
        qty=int(budget//unit)*quote.lot
        cost=qty*quote.price+self.policy.fee_reserve
        if cost>min(bounds.values()):
            return reject('超出预留额度')
        self.rows.append(Exposure(name,symbol,D(0),cost))
        self.cash-=cost
        return Event('reserve',name,symbol,reason,qty,cost)
