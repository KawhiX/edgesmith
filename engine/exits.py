"""Review a previously frozen exit policy. No fills or new orders."""
from contracts.preview import Event, ExitRule, Tick
from .risk import eligible

def review(rule: ExitRule, quote: Tick, now: int, max_age: int) -> Event:
    def result(kind,reason,qty=0):
        return Event(kind,rule.owner,rule.symbol,reason,qty)
    if (not rule.version or rule.symbol != quote.symbol or
            type(rule.held) is not int or type(rule.available) is not int
            or not 0 < rule.available <= rule.held or not eligible(quote, now, max_age)):
        return result('blocked','行情或可卖股数待核')
    if not (rule.entry>0 and 0<rule.take_profit<=1 and 0<rule.stop_loss<=1):
        raise ValueError('退出参数无效')
    if quote.price <= rule.entry*(1-rule.stop_loss):
        reason='止损'
    elif quote.price >= rule.entry*(1+rule.take_profit):
        reason='止盈'
    elif now >= rule.deadline:
        reason='到期'
    else:
        return result('hold','未触发退出条件')
    return result('exit_signal',reason,rule.available)
