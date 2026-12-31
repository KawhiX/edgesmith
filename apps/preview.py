"""Synthetic offline preview. No SDK, persistence or trading."""
import argparse
import json
from dataclasses import asdict
from decimal import Decimal as D
from pathlib import Path
from contracts.preview import Tick,View
from engine.config import parse
from engine.preview import plan
from strategies.examples import fixed,momentum

def registry():
    return {'momentum':momentum,'fixed':fixed}

def sample():
    now=1800000000
    quotes=tuple(Tick('DEMO.'+s,D(price),D(10),100,now-4,now-2)
                 for s,price in [('A','10.5'),('B','10.4'),('C','10.1')])
    return View(now,now-1,D(100000),D(100000),D(100000),D(100000),True,True,False,quotes)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--config',type=Path,default=Path(__file__).resolve().parents[1]/'configs/demo.json')
    p.add_argument('--json',action='store_true',help='输出可复核的 JSON 决策记录')
    args=p.parse_args()
    raw=args.config.read_text()
    cfg=parse(raw)
    view=sample()
    report=plan(cfg,view,registry())
    if args.json:
        print(json.dumps(dict(mode='preview',data_version='synthetic-1',config_hash=cfg.digest,
                              config=json.loads(raw),view=asdict(view),report=asdict(report)),
                         ensure_ascii=False,default=str,indent=2))
        return
    print('合成数据 · 离线预览 · 不下单',cfg.version,report.run_id[:12])
    for i in cfg.instances:
        print(i.name,'申请',f'{i.limits.max_total:.1%}','独立理论上限',f'{report.ceilings[i.name]:.1%}')
    for e in report.events:
        print(e.kind,e.owner,e.symbol,e.reason, f'{e.qty} 股，含预留 {e.cost:,.2f}' if e.qty else '')
    cost=sum((e.cost for e in report.events),D(0))
    print(f'本轮新增预留 {cost:,.2f}，占净资产 {cost/view.equity:.2%}')

if __name__=='__main__':
    main()
