"""Offline strategy center. Synthetic examples only, no market connections."""
import argparse
import json
from dataclasses import asdict
from decimal import Decimal as D
from pathlib import Path
from contracts.center import Book, Frame, Session
from engine.center import evaluate
from engine.config import parse
from strategies.overnight import Snapshot, settings

template=Path(__file__).resolve().parents[1]/'configs/center.json'

def fixture():
    now=1800000000
    def book(code,bid,ask,size):
        return Book('DEMO.'+code,D(bid),D(ask),size,size,100,now-2,now-1)
    books=(book('A','20','20.01',1000),book('B','10','10.01',600),
           book('C','10','10.10',1200),book('D','10','10.01',100))
    return (Frame(now,now-1,D(100000),D(100000),D(100000),D(100000),
                  True,True,False,books), Session(now+600,now+63600,False))

def demand(cfg, covered=frozenset(), days=30):
    """An estimate only. Covered pairs represent full local window coverage."""
    if type(days) is not int or days<=0:
        raise ValueError('需要正交易日数')
    pool=set()
    for i in cfg.instances:
        if i.plugin!='snapshot':
            raise ValueError('未注册插件')
        pool.update(settings(i.parameters)[0])
    pairs={(s,k) for s in pool for k in ('1m','1d')}
    missing=sorted(pairs-set(covered))
    return dict(mode='plan_only',research='R1',sessions=days,missing=missing,
                quota_upper=len({s for s,k in missing}),collect=False,
                snapshot='S1: 当前买卖一档价格与数量、交易单位、市场和账户状态；无需历史查询')

def run(cfg):
    view,session=fixture()
    return evaluate(cfg,view,session,{'snapshot':Snapshot()})

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--config',type=Path,default=template)
    p.add_argument('--json',action='store_true')
    p.add_argument('--days',type=int,default=30)
    args=p.parse_args()
    cfg=parse(args.config.read_text())
    estimate=demand(cfg,days=args.days)
    events=run(cfg)
    if args.json:
        print(json.dumps(dict(config_hash=cfg.digest,version=cfg.version,
                              events=[asdict(e) for e in events],requirements=estimate),
                         ensure_ascii=False,default=str,indent=2))
        return
    print('M4 · 合成盘口 · 离线预算演练')
    for e in events:
        print(e.owner,e.symbol,e.kind,e.reason, f'{e.qty} 股，预留 {e.cost:.2f}' if e.qty else '')
    print('研究需求预估：',args.days,'交易日，分钟与日线，最多占用',
          estimate['quota_upper'],'只标的额度。未查库存及平台额度，未采集。')

if __name__=='__main__':
    main()
