"""Synthetic experiments only. No SDK, user files, network or trade submission."""
import argparse
from dataclasses import replace
from decimal import Decimal as D
from hashlib import sha256
import json
from pathlib import Path
from apps.center import fixture,template
from apps.replay import demo
from adapters.synthetic import Synthetic
from engine.replay import replay
from engine.config import parse,unique
from contracts.gateway import Instruction
from backtest.runner import run
from paper.broker import Paper
from paper.models import Costs,Market

CONFIG=Path(__file__).resolve().parents[1]/'configs/paper.json'

def samples():
    frame,_=fixture()
    cycles=[]
    for i,(a,b) in enumerate([('0.60','0.06'),('-0.75','0.30'),('0.08','-0.35')]):
        now=frame.now+i*172800
        books=tuple(replace(q,received=now,stamp=now-1) for q in frame.quotes[:2])
        close={'DEMO.A':D('20.05'),'DEMO.B':D('9.99')}
        opening={'DEMO.A':D(20)+D(a),'DEMO.B':D(10)+D(b)}
        end={'DEMO.A':opening['DEMO.A']+D('.04'),'DEMO.B':opening['DEMO.B']-D('.03')}
        cycles.append((books,close,opening,end))
    return cycles

def experiment(path=CONFIG):
    raw=json.loads(path.read_text(),object_pairs_hook=unique)
    if set(raw)!={'version','initial','variants','scenarios'} or not raw['variants'] or not raw['scenarios']:
        raise ValueError('invalid scenario configuration')
    result=[]
    cycles=samples()
    for tag,cap in raw['variants'].items():
        obj=json.loads(template.read_text())
        obj['instances'][0]['max_symbol']=cap
        obj['instances'][0]['version']+='-'+tag
        cfg=parse(json.dumps(obj))
        for name,values in raw['scenarios'].items():
            setting=Costs(**{k:v if k=='delay' else D(v) for k,v in values.items()})
            fingerprint=sha256(repr((raw['version'],cfg.digest,raw['initial'],setting,cycles)).encode()).hexdigest()
            row=run(cfg,D(raw['initial']),setting,cycles)
            result.append(dict(variant=tag,scenario=name,run_id=fingerprint,version=raw['version'],
                               config=raw['scenarios'][name],symbol_limit=cap,**row))
    return result

def candle_example():
    spec,rows=demo()
    end=spec.windows[-1][1]
    spec=replace(spec,windows=spec.windows+((end,end+60),(end+60,end+120)))
    rows=tuple(Synthetic().fetch(spec))
    account=Paper(D(10000),Costs(),{'DEMO.A':100})
    for i,(now,visible) in enumerate(replay(spec,rows,[end+2 for _,end in spec.windows])):
        bar=next(b for b in visible if b.symbol=='DEMO.A')
        account.match(Market(bar.symbol,now*1000,bar.open,bar.open,bar.volume,bar.volume,
                             start=bar.start*1000,low=bar.low,high=bar.high))
        if i in (0,2):
            # Submit after observing a completed bar. Next minute may already have started.
            side='BUY' if i==0 else 'SELL'
            account.submit(Instruction(str(i),side,bar.symbol,100,D(11 if i==0 else 9)),now*1000)
    return dict(closed=len(account.closed),net=account.realized)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config',type=Path,default=CONFIG)
    parser.add_argument('--json',action='store_true')
    parser.add_argument('--report',action='store_true',help='保存本地合成报告')
    args=parser.parse_args()
    rows=experiment(args.config)
    if args.report:
        from analytics.report import render
        directory=CONFIG.parents[1]/'local'/'reports'
        directory.mkdir(parents=True,exist_ok=True)
        (directory/'m5-demo.html').write_text(render(rows))
        archive=directory/('m5-'+sha256(repr(rows).encode()).hexdigest()[:20]+'.json')
        if not archive.exists():
            with archive.open('x') as out:
                json.dump(rows,out,ensure_ascii=False,default=str,indent=2)
    if args.json:
        print(json.dumps(dict(mode='synthetic',runs=rows,bar_demo=candle_example()),default=str,
                         ensure_ascii=False,indent=2))
        return
    print('合成数据 | 独立账户 | 金额单位 HKD | 无真实委托')
    print('版本          场景          平仓     净损益      费用      最大回撤    股数成交率')
    for r in rows:
        m,e=r['performance'],r['execution']
        rate=e['filled_rate']
        print(f"{r['variant']:<13} {r['scenario']:<10} {m['closed']:>5} {m['net']:>11.2f}"
              f" {e['fees']:>9.2f} {m['max_drawdown']:>12.3%}  {format(rate,'.1%') if rate is not None else '—'}")
    print('仅验证机制，样本不足以评价策略。')

if __name__=='__main__':
    main()
