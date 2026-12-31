"""Offline strategy orchestration. No order transport."""
from types import MappingProxyType
from contracts.center import Book, Frame, CandidatePrice
from contracts.preview import Event
from .portfolio import Portfolio
from .risk import block
from contracts.center import usable

def evaluate(config,view,session,plugins):
    if type(view) is not Frame or any(type(q) is not Book for q in view.quotes):
        raise ValueError('此入口只接受当前盘口')
    if session.close>=session.next_open or view.now>=session.close:
        return (Event('halt','','','交易时间无效'),)
    reason=block(config.account,view)
    if reason:
        return (Event('halt','','',reason),)
    books={q.symbol:q for q in view.quotes}
    if len(books)!=len(view.quotes):
        raise ValueError('禁止输入同一标的多个时点')
    events=[]
    portfolio=Portfolio(config.account,view)
    used=set(session.opened_today)
    for instance in config.instances:
        plugin=plugins.get(instance.plugin)
        if plugin is None:
            raise ValueError('未注册策略')
        valid={s:b for s,b in sorted(books.items())
               if usable(b,view.now,config.account.max_age_seconds)}
        assessments=plugin.assess(instance.parameters,MappingProxyType(valid),session,view.now)
        ranked=[]
        for a in assessments:
            if a.score is None:
                events.append(Event('skip',instance.name,a.symbol,a.reason))
            else:
                if a.symbol not in valid or not a.score.is_finite() or not 0<=a.score<=100:
                    raise ValueError('非法候选或评分')
                ranked.append(a)
        for a in sorted(ranked,key=lambda a:(-a.score,a.symbol)):
            b=valid[a.symbol]
            events.append(Event('score',instance.name,b.symbol,f'{a.score:.2f} 分，{a.reason}'))
            if b.symbol in used or len(used)>=int(instance.parameters['max_daily']):
                events.append(Event('reject',instance.name,b.symbol,'当日已开或达到开仓上限'))
                continue
            event=portfolio.reserve(instance,CandidatePrice(b.symbol,b.ask,b.lot),b.ask_size)
            events.append(event)
            if event.kind=='reserve':
                used.add(b.symbol)
    return tuple(events)
