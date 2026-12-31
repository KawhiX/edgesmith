from dataclasses import dataclass, replace
from decimal import Decimal
from typing import Mapping
from hashlib import sha256
from contracts.preview import Event, Strategy, View
from .config import Config
from .portfolio import Portfolio, ceiling
from .risk import block, eligible

@dataclass(frozen=True)
class Report:
    run_id: str
    ceilings: dict[str,Decimal]
    events: tuple[Event,...]

def plan(config: Config, view: View, plugins: Mapping[str,Strategy]) -> Report:
    caps={i.name:ceiling(config.account,i) for i in config.instances}
    events=[]
    visible=tuple(sorted((q for q in view.quotes if max(q.stamp,q.received)<=view.now),
                         key=lambda q:(q.symbol,q.stamp,q.received)))
    key=sha256((config.digest+repr(replace(view,quotes=visible))).encode()).hexdigest()
    reason=block(config.account,view)
    if reason:
        return Report(key,caps,(Event('halt','','',reason),))
    latest={}
    for q in visible:
        old=latest.get(q.symbol)
        if old and (old.stamp,old.received)==(q.stamp,q.received) and old!=q:
            raise ValueError('行情时间相同但内容冲突')
        latest[q.symbol]=q
    valid={}
    for symbol,q in latest.items():
        if eligible(q,view.now,config.account.max_age_seconds):
            valid[symbol]=q
        else:
            events.append(Event('skip','',symbol,'行情失效、停牌或交易单位异常'))
    portfolio=Portfolio(config.account,view)
    for i in config.instances:
        if i.plugin not in plugins:
            raise ValueError('策略未注册')
        if caps[i.name]<i.limits.max_total:
            events.append(Event('limit',i.name,'','账户或单股与数量约束降低理论上限'))
        picks=plugins[i.plugin](i.parameters,tuple(valid.values()))
        if not picks:
            events.append(Event('skip',i.name,'','无合格候选'))
        for symbol in picks:
            events.append(Event('signal',i.name,symbol,i.plugin))
            if symbol not in valid:
                events.append(Event('reject',i.name,symbol,'缺少有效报价'))
            else:
                events.append(portfolio.reserve(i,valid[symbol]))
    return Report(key,caps,tuple(events))
