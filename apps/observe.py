"""Opt-in, one-shot, read-only paper account probe."""
import argparse
import os
from pathlib import Path
from contracts.observation import age_status
from adapters.futu_read import observe

def symbols(values):
    from adapters.futu.client import GatewayError, symbols as validate
    if len(values)>3:
        raise ValueError('单次最多三只证券')
    try:
        return tuple(validate(values))
    except GatewayError as exc:
        raise ValueError(str(exc)) from exc

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--connect', action='store_true', help='只读访问本机 OpenD 一次')
    parser.add_argument('codes', nargs='*', help='港股代码 HK.XXXXX，最多三个')
    args=parser.parse_args()
    if not args.connect:
        print('离线模式，未连接。使用 --connect 显式查询。')
        return
    try:
        codes=symbols(args.codes)
    except ValueError as exc:
        parser.error(str(exc))
    home = Path(__file__).resolve().parents[1] / 'local'
    home.mkdir(exist_ok=True,mode=0o700)
    os.environ['HOME'] = str(home)
    try:
        market, received, quotes, a = observe(codes)
    except Exception as exc:
        raise SystemExit(f'只读检查中止（{type(exc).__name__}）。请检查 SDK、OpenD 登录、账户及行情权限。') from None
    print(f'港股模拟账户 | {market} | 资产 {a.assets} 现金 {a.cash} 市值 {a.market_value} 持仓记录 {a.positions} 订单记录 {a.orders}')
    for q in quotes:
        age, status = age_status(q.updated, received, 30)
        print(q.symbol, q.price, q.updated.isoformat(), age, '秒', status, '停牌' if q.suspended else '')
if __name__ == '__main__':
    main()
