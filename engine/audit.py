"""Read-only reconciliation. The supplied session factory pins one account."""
from decimal import Decimal

def reconcile(session, journal):
    for attempt in range(2):
        try:
            with session() as reader:
                a = reader.account()
                positions = reader.positions()
                orders = reader.orders()
            break
        except (ConnectionError, TimeoutError):
            if attempt:
                raise
    if (journal.pending() or len(positions)!=a.positions or len(orders)!=a.orders
            or abs(a.assets-a.cash-a.market_value)>Decimal('0.01')
            or len({o.ref for o in orders})!=len(orders)
            or any(p.available>p.quantity for p in positions)
            or any(o.status=='unknown' for o in orders)):
        raise ValueError('当前持仓、余额或订单状态需要人工核对')
    return [journal.update(o) for o in orders]
