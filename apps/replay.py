"""Run offline synthetic data through M3 and M2 with no order or data connections."""
import argparse
from dataclasses import replace
from pathlib import Path
from adapters.synthetic import Synthetic, DemoInstruments
from apps.preview import sample, registry
from contracts.history import Dataset
from engine.config import parse
from engine.preview import plan
from engine.replay import replay, to_ticks
from markets.sessions import grid
from storage.history import History

def demo():
    start=1800000000
    spec=Dataset('synthetic','fixture-1','1m','raw',('DEMO.A','DEMO.B'),
                 grid(((start,start+180),)))
    return spec,tuple(Synthetic().fetch(spec))

def simulate():
    spec,rows=demo()
    config=parse((Path(__file__).resolve().parents[1]/'configs/demo.json').read_text())
    with History() as store:
        key=store.save(spec,rows)
        spec,rows=store.load(key)
    result=[]
    clock=[t for _,end in spec.windows for t in (end,end+2)]
    for now,bars in replay(spec,rows,clock):
        ticks=tuple(to_ticks(bars,DemoInstruments(),now,"HKD"))
        view=replace(sample(),now=now,balance_time=now,quotes=ticks)
        result.append((now,len(bars),plan(config,view,registry())))
    return key,tuple(result)

def main():
    argparse.ArgumentParser(description=__doc__).parse_args()
    key,steps=simulate()
    print('合成数据 | 内存回放 | 无委托 | 数据版本',key[:12])
    for now,count,report in steps:
        reserved=[f'{e.symbol} {e.qty}股' for e in report.events if e.kind=='reserve']
        print(f'UTC秒 {now} | 可见标的 {count} | 独立预览', ', '.join(reserved) or '无预留')

if __name__=='__main__':
    main()
