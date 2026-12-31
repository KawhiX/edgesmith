from datetime import datetime
from decimal import Decimal
from zoneinfo import ZoneInfo
from contracts.gateway import Position, Order
from contracts.observation import Quote

def select_account(records):
    ids = [r.get('acc_id') for r in records
           if r.get('trd_env') == 'SIMULATE' and r.get('acc_status') == 'ACTIVE'
           and r.get('sim_acc_type') == 'STOCK'
           and isinstance(r.get('trdmarket_auth'), (list, tuple))
           and 'HK' in r['trdmarket_auth']]
    if len(ids) != 1 or type(ids[0]) is not int or ids[0] <= 0:
        raise ValueError('无法唯一确认港股股票模拟账户')
    return ids[0]

def number(value):
    n = Decimal(str(value))
    if not n.is_finite():
        raise ValueError('无效金额')
    return n

def shares(value):
    n = number(value)
    if n < 0 or n != int(n):
        raise ValueError('股数不合法')
    return int(n)

def timestamp(value):
    return datetime.fromisoformat(value).replace(tzinfo=ZoneInfo('Asia/Hong_Kong'))

def position(r):
    return Position(r['code'], shares(r['qty']), shares(r['can_sell_qty']))

def order(r):
    status = {'SUBMITTED':'open','FILLED_PART':'partial','FILLED_ALL':'filled',
              'CANCELLED_PART':'cancelled','CANCELLED_ALL':'cancelled',
              'CANCELLING_PART':'cancelling','CANCELLING_ALL':'cancelling',
              'FAILED':'rejected','SUBMIT_FAILED':'rejected'}.get(r['order_status'],'unknown')
    qty, filled = shares(r['qty']), shares(r['dealt_qty'])
    avg = number(r['dealt_avg_price']) if filled else Decimal(0)
    if not qty or filled > qty or (filled and avg <= 0) or (status=='filled' and filled!=qty):
        raise ValueError('订单数量或金额冲突')
    return Order(str(r['order_id']),r['code'],r['trd_side'],qty,filled,avg,status)

def quote(r):
    return Quote(r['code'],number(r['last_price']),timestamp(r.get('update_time') or r['data_date']+' '+r['data_time']),bool(r['suspension']))
