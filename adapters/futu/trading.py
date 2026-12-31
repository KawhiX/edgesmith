"""Unwired SDK command mapping for synthetic tests. No CLI or live session factory."""
from .client import call, GatewayError, symbols
from .mapping import select_account, position, order

def execute(ctx, journal, account_id, cmd, approve):
    """Requires an external risk decision and journal. Never retries."""
    symbols([cmd.symbol])
    if (not cmd.key or cmd.action not in ('BUY','SELL','CANCEL','MODIFY')
            or type(cmd.quantity) is not int or cmd.quantity <= 0
            or not cmd.price.is_finite() or cmd.price <= 0):
        raise GatewayError('指令不合法')
    def validate():
        aid = select_account(call(ctx.get_acc_list).to_dict('records'))
        if aid != account_id:
            raise GatewayError('模拟账户不匹配')
    validate()
    args = dict(trd_env='SIMULATE',acc_id=account_id)
    change = cmd.action in ('CANCEL','MODIFY')
    if change != bool(cmd.ref):
        raise GatewayError('订单引用不匹配')
    if change:
        rows = call(ctx.order_list_query,order_id=cmd.ref,refresh_cache=True,**args)
        matches = [order(r) for r in rows.to_dict('records')]
        if len(matches)!=1:
            raise GatewayError('找不到唯一订单')
        old = matches[0]
        if (old.ref!=cmd.ref or old.symbol!=cmd.symbol or old.status not in ('open','partial')
                or cmd.quantity!=old.quantity):
            raise GatewayError('只能撤单或按原数量改价')
    if cmd.action=='SELL':
        rows = call(ctx.position_list_query,refresh_cache=True,**args)
        held = [position(r) for r in rows.to_dict('records') if r['code']==cmd.symbol]
        if len(held)!=1 or held[0].available < cmd.quantity:
            raise GatewayError('可卖数量不足')
    if approve(cmd) is not True:
        raise GatewayError('未获风险批准')
    validate()
    journal.reserve(cmd.key, cmd)
    if change:
        cancel = cmd.action=='CANCEL'
        data = call(ctx.modify_order,modify_order_op='CANCEL' if cancel else 'NORMAL',
                    order_id=cmd.ref,qty=0 if cancel else cmd.quantity,
                    price=0 if cancel else float(cmd.price),**args)
    else:
        data = call(ctx.place_order,price=float(cmd.price),qty=cmd.quantity,code=cmd.symbol,
                    trd_side=cmd.action,order_type='NORMAL',**args)
    rows = data.to_dict('records')
    if len(rows)!=1 or not rows[0].get('order_id'):
        raise GatewayError('受理结果未知，需人工对账')
    ref = str(rows[0]['order_id'])
    if change and ref!=cmd.ref:
        raise GatewayError('受理编号不符')
    journal.bind(cmd.key,ref)
    return ref
