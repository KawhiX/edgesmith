"""Compatibility façade for existing one-shot probes."""
from datetime import datetime, timezone
from .futu.mapping import select_account, number
from .futu.client import connect, Reader

def checked(result, label):
    if result[0]:
        raise RuntimeError(label + '查询失败')
    return result[1]

def read_account(ctx):
    return Reader(None,ctx).account()

def observe(symbols):
    with connect() as (market, reader):
        quotes = reader.snapshot(symbols)
        received = datetime.now(timezone.utc)
        return market, received, quotes, reader.account()
