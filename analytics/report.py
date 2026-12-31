"""Portable, self-contained HTML for synthetic runs only."""
from html import escape
from decimal import Decimal as D

def money(n):
    return f'{n:+,.2f}'

def table(headers,rows):
    fields=''.join(f'<th>{escape(s)}</th>' for s in headers.split())
    body=''.join('<tr>'+''.join(f'<td>{escape(str(v))}</td>' for v in row)+'</tr>' for row in rows)
    return f'<div class="scroll"><table><thead><tr>{fields}</tr></thead><tbody>{body}</tbody></table></div>'

def spark(row):
    vals=[v-row['initial'] for v in [row['initial'],*row['equity']]]
    span=max(max(map(abs,vals)),D(1))
    points=' '.join(f'{10+i*420/(len(vals)-1):.1f},{60-50*float(v/span):.1f}'
                    for i,v in enumerate(vals))
    return f'''<svg viewBox="0 0 440 120" role="img" aria-label="相对期初的累计净损益">
    <path d="M10 60H430" stroke="#899caa" stroke-dasharray="4 4"/>
    <polyline fill="none" stroke="#007868" stroke-width="3" points="{points}"/></svg>'''

def render(rows):
    page="""<!doctype html><html lang="zh-CN"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>砺策 EdgeSmith · M5 · 离线撮合实验</title><style>
    body{margin:3% auto;padding:0 4%;max-width:1100px;color:#153443;background:#f3f6f5;font:16px/1.6 system-ui}
    header,section,details{border-radius:16px;background:white;padding:22px;margin:16px 0}
    header{background:#103640;color:white}header small{color:#9ee9d7;letter-spacing:.12em}
    h1,h2{margin:4px 0}h2{font-size:19px}p{margin:8px 0}.scroll{overflow:auto}
    table{width:100%;white-space:nowrap;border-collapse:collapse;font-variant-numeric:tabular-nums}
    td,th{padding:10px;text-align:right;border-bottom:1px solid #dfebe9}th{color:#516b76}
    :is(td,th):first-child{text-align:left}summary{cursor:pointer;font-weight:600}
    .chart{display:grid;grid-template-columns:repeat(auto-fit,minmax(250px,1fr));gap:15px;align-items:center}
    svg{width:100%}small{color:#58727c}</style>
    <header><small>砺策 EdgeSmith　/　M5 · OFFLINE LAB　/　HKD</small><h1>隔夜模拟撮合实验</h1>
    <p>仅使用合成盘口。各账户独立演练，结果不能说明策略能否盈利。</p></header>
    <section><h2>同一组信号在不同执行条件下的表现</h2>"""
    def summary(r):
        m,e=r['performance'],r['execution']
        rate=e['filled_rate']
        return (r['variant'],r['scenario'],m['closed'],money(e['gross']),f"{e['fees']:,.2f}",
                money(m['net']),f"{m['return_rate']:.3%}",f"{m['max_drawdown']:.3%}",
                '—' if rate is None else f'{rate:.1%}',r['status'])
    page+=table('版本 场景 平仓 毛损益 费用 净损益 收益率 最大回撤 成交股数占比 状态',map(summary,rows))
    page+='''<p>baseline 单股上限 10%，lower_size 为 5%。ideal、standard、stress 分别演示理想、标准和压力假设。</p>
    <small>毛损益已反映成交价格偏差。净损益再扣费用。各场景仅六个模拟日，年化与夏普比率不展示。</small></section>
    <h2>展开查看各账户的资金变化与收益归因</h2>'''
    for i,r in enumerate(rows):
        m,e=r['performance'],r['execution']
        page+=f"""<details {'open' if i==1 else ''}><summary>{escape(r['variant'])}　/　{escape(r['scenario'])}　·　{money(m['net'])}</summary>
        <div class="chart"><div>{spark(r)}<small>累计损益 · 虚线为期初，各图独立刻度</small></div>
        <div>期初 {r['initial']:,.2f}　期末资产 {r['equity'][-1]:,.2f}<br>
        部分成交后未补齐 {e['partial']} 笔　到期 {e['expired']} 笔<br>
        最差日 {m['worst_day']:.3%}　去除最佳日 {m['without_best_day']:.3%}<br>
        <small>运行标识 {r['run_id'][:16]}</small></div></div>"""
        page+=table('轮次 标的 股数 入场至收盘 隔夜 开盘至卖出 费用 净损益',
                    [(t['cycle'],t['symbol'],t['qty'],*(money(v) for v in t['parts'].values()),money(t['net']))
                     for t in r['trades']])
        page+='</details>'
    return page+'</html>'
