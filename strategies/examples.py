"""Synthetic examples, not the overnight trading strategy."""
from decimal import Decimal, InvalidOperation

def momentum(params, quotes):
    if set(params)!={'min_gain','max_gain'}:
        raise ValueError('涨幅参数缺失或多余')
    try:
        low,high=Decimal(params['min_gain']),Decimal(params['max_gain'])
        if not 0<=low<=high<=1:
            raise ValueError('涨幅范围无效')
    except InvalidOperation:
        raise ValueError('涨幅无效') from None
    ranks=sorted((-(q.price/q.previous-1),q.symbol) for q in quotes)
    return tuple(symbol for negative,symbol in ranks if low<=-negative<=high)

def fixed(params, quotes):
    if set(params)!={'symbol'} or not params['symbol']:
        raise ValueError('固定标的无效')
    return (params['symbol'],)
