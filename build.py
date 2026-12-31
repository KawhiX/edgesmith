import json
from pathlib import Path
from decimal import Decimal as D
from html import escape
from datetime import datetime
from collections import defaultdict
root=Path(__file__).resolve().parent
def stats(d):
    start=D(str(d['initial']))
    cash=peak=start
    dd=D(0)
    closed=[]
    positions={}
    last=d['start']
    entries=defaultdict(set)
    warnings=[]
    for t in d['trades']:
        code=t['code']
        time=t.get('time') or t['observed']
        datetime.strptime(time,'%Y-%m-%d %H:%M')
        q=t['qty']
        provisional='observed' in t and 'time' not in t
        if provisional:
            field = {'买':'total_cost', '卖':'net_proceeds'}.get(t['side'])
            if not field or field not in t or D(str(t[field]))<=0: raise ValueError(t)
        else:
            p,f=map(lambda x:D(str(x)),(t['price'],t['fee']))
        if time<last or type(q)!=int or q<=0 or (not provisional and (p<=0 or f<0)) or len(code)!=5 or not code.isdigit():
            raise ValueError(t)
        last=time
        day=time[:10]
        if t['side']=='买':
            entries[day].add(code)
            cost=D(str(t['total_cost'])) if provisional else q*p+f
            cash-=cost
            pos=positions.setdefault(code,[0,D(0),D(0),day])
            pos[0]+=q
            pos[1]+=cost
            if pos[1]>50000 or sum(x[1] for x in positions.values())>100000 or len(entries[day])>2 or (not provisional and not '15:45'<=time[11:]<='15:57'):
                warnings.append(time+' '+code+' 买入超出计划')
        elif t['side']=='卖':
            pos=positions[code]
            if q>pos[0]: raise ValueError(t)
            proceeds=D(str(t['net_proceeds'])) if provisional else p*q-f
            cash+=proceeds
            basis=pos[1]*q/pos[0]
            pos[2]+=proceeds-basis
            pos[1]-=basis
            pos[0]-=q
            if not provisional and (day==pos[3] or not '09:30'<=time[11:]<='10:00'):
                warnings.append(time+' '+code+' 卖出时间需复盘')
            if not pos[0]:
                closed.append(pos[2])
                del positions[code]
        else: raise ValueError(t)
        if cash<0: raise ValueError('现金不足')
    equity=start
    days=0
    stamp=d['start']
    prev=''
    for r in d['reviews']:
        if r['date']<=prev: raise ValueError('复盘日期须递增')
        prev=r['date']
        if r['close'] is None: continue
        equity=D(str(r['close']))
        stamp=prev+' 收盘'
        days+=1
        peak=max(peak,equity)
        dd=max(dd,1-equity/peak)
    wins=[x for x in closed if x>0]
    losses=[-x for x in closed if x<0]
    ratio=sum(wins)*len(losses)/(sum(losses)*len(wins)) if losses and wins else None
    snap=d.get('snapshot')
    if snap and snap['time']>stamp:
        stamp=snap['time']+' 盘中'
        equity=D(str(snap['equity']))
        if equity != D(str(snap['cash'])) + D(str(snap['value'])):
            raise ValueError('快照总资产与现金加市值不符')
    return cash,positions,closed,days,stamp,equity,dd,len(wins),ratio,warnings

def realized_pnl(positions, closed):
    """已平仓与仍持有的证券分开累计，避免重复计算。"""
    return sum(closed, D(0)) + sum((pos[2] for pos in positions.values()), D(0))

def table(headers,rows):
    head=''.join('<th>'+h+'</th>' for h in headers.split())
    body=''.join('<tr>'+''.join('<td>'+escape(str(x))+'</td>' for x in row)+'</tr>' for row in rows)
    return '<div class="scroll"><table><tr>'+head+'</tr>'+(body or '<tr><td colspan="6">暂无记录</td></tr>')+'</table></div>'

def build(demo=False):
    if demo:
        output=root/'local/ledger-demo.html'
        output.parent.mkdir(exist_ok=True)
        d=dict(name='合成演示', initial=100000, start='2024-01-08 09:30',
               watch={'00001':'示例 A'}, trades=[
                   dict(code='00001',time='2024-01-08 15:50',side='买',qty=100,price=20,fee=5),
                   dict(code='00001',time='2024-01-09 09:40',side='卖',qty=100,price=21,fee=5)],
               reviews=[dict(date='2024-01-09',note='合成平仓示例',close=100090)])
    else:
        output=root/'index.html'
        d=json.loads((root/'ledger.json').read_text())
    cash,pos,closed,n,stamp,e,dd,w,ratio,warnings=stats(d)
    cards=[('账面现金',f'{cash:,.2f}'),('已实现净损益',f'{realized_pnl(pos,closed):+,.2f}'),('累计收益 · 快照',f"{e/D(str(d['initial']))-1:+.2%}"),('最大回撤 · 日终',f'{dd:.2%}' if n else '—'),('胜率',f'{w/len(closed):.1%}' if closed else '—'),('平均盈亏比',f'{ratio:.2f}' if ratio else '—')]
    html="""<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>砺策 EdgeSmith · 模拟账本</title>
<style>body{background:#f3f5f3;color:#142d32;font:16px/1.65 system-ui;margin:4% auto;padding:0 5%;max-width:980px}header{background:#103537;color:white;border-radius:20px;padding:28px}small{color:#a7dfcc}h1{margin:8px 0;font-size:32px}section{display:grid;grid-template-columns:repeat(auto-fit,minmax(195px,1fr));gap:10px;margin:16px 0}article,.scroll{background:white;border-radius:12px;padding:16px;overflow:auto}b{display:block;font-size:24px;font-variant-numeric:tabular-nums}h2{font-size:18px;margin:24px 0 8px}table{width:100%;border-collapse:collapse;text-align:left}td,th{padding:8px;border-bottom:1px solid #edf1ef;min-width:65px}th{color:#46706c;font-size:14px}em{color:#9a4517}progress{accent-color:#4cc69c;width:100%}</style>"""
    html+=f"""<header><small>砺策 EdgeSmith　/　东方财富　/　港股模拟　 ·　 HKD</small><h1>{escape(d['name'])}　{e:,.2f}</h1>资产快照 {stamp}　 ·　 已复盘 {n} / 30 天　 ·　 平仓 {len(closed)} 笔<progress value="{n}" max="30"></progress></header>"""
    html+='<section>'+''.join(f'<article>{k}<b>{v}</b></article>' for k,v in cards)+'</section>'
    html+='<em>'+escape(' / '.join(warnings))+'</em>'
    html+='<h2>复盘与决策</h2>'+table('日期 记录 日终总资产',[(r['date'],r['note'],r['close'] if r['close'] is not None else '待核对') for r in reversed(d['reviews'])])
    html+='<h2>观察名单 · 仅供筛选</h2>'+table('代码 名称',d['watch'].items())
    html+='<h2>模拟持仓</h2>'+table('代码 股数 含费成本',[ (k,v[0],f"{v[1]:,.2f}") for k,v in pos.items()])
    html+='<h2>成交明细</h2>'+table('时间 代码 方向 股数 价格 费用',[[(t.get(k) or t['observed']+' 截图') if k=='time' else t.get(k,'待核') for k in ('time','code','side','qty','price','fee')] for t in reversed(d['trades'])])
    html+='<p>持仓截图按现金变动暂记买入成本或卖出净回款，成交单核实后替换。资产按最近快照显示，现金按流水计算。无实时行情或自动委托。</p></html>'
    output.write_text(html)
if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('--demo',action='store_true',help='生成独立合成账本看板')
    build(demo=parser.parse_args().demo)
