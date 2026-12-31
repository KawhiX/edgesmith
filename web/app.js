const $=s=>document.querySelector(s)
const names=['工作台','模拟账户','策略中心','实验室','交易记录','风控设置','操作日志']
const paths=['M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z','M21 8H3V5l15-2v5M3 8v12h18V8M21 12h-6v4h6','M4 20V10m8 10V4m8 16V8M2 13h4m4-5h4m4 8h4','M8 3h8m-6 0v7L3 20h18l-7-10V3M7 14h10','M3 7h17l-4-4M21 17H4l4 4','M12 2L4 5v7q0 6 8 10 8-4 8-10V5zM8 11l3 3 5-5','M5 3h14v18H5zM9 8h6m-6 4h6m-6 4h4','M3 17l6-6 4 4 8-10m-7 0h7v7','M12 2a10 10 0 1 0 .01 0M7 12l4 4 6-8','M3 6l6 6 4-4 8 10m-7 0h7v-7','M4 5h16v14H4zM8 9h8m-8 5h5']
const icon=i=>`<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="${paths[i]}"/></svg>`
const esc=x=>String(x??'—').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
const money=x=>x==null?'—':Number(x).toLocaleString('en-US',{minimumFractionDigits:2,maximumFractionDigits:2})
const pct=(x,d=2)=>x==null?'—':(+x*100).toFixed(d)+'%'
const signed=x=>`<b class="${+x>=0?'pos':'neg'}">${+x>0?'+':''}${money(x)}</b>`
const row=(a,b='')=>`<div class="row">${a}${b}</div>`
const card=(name,body,action='')=>`<article>${row('<h2>'+name+'</h2>',action)}${body}</article>`
const btn=(name,action)=>`<button class="primary" data-action="${action}">${name}</button>`
const table=(heads,rows)=>`<div class="scroll"><table><thead><tr>${heads.split(' ').map(h=>'<th>'+h+'</th>').join('')}</tr></thead><tbody>${rows.map(r=>'<tr>'+r.map(x=>'<td>'+x+'</td>').join('')+'</tr>').join('')}</tbody></table>${rows.length?'':'<p class="sub">暂无记录</p>'}</div>`
const grid=(items,cls='grid')=>`<div class="${cls}">${items.join('')}</div>`
const split=(a,b)=>grid([a,b],'split')
const sub=x=>'<p class="sub">'+x+'</p>'
const tag=x=>'<span class="tag">'+x+'</span>'
const select=(id,opts,value)=>`<select aria-label="${id}" id="${id}">${Object.entries(opts).map(([k,v])=>`<option value="${esc(k)}" ${k===value?'selected':''}>${esc(v)}</option>`).join('')}</select>`
let data,live,page=0,variant='baseline',scenario='standard',timer,busy=false
const scenarios={standard:'标准成本',ideal:'理想成交',stress:'压力测试'}
const colors=['#6555ee','#13ad98','#f49b50']
function chart(rows){
 const series=Object.keys(scenarios).map(k=>{
   const r=rows.find(x=>x.scenario===k)
   return [0,...r.equity.map(v=>v-r.initial)]
 })
 const values=series.flat(), min=Math.min(...values),max=Math.max(...values)
 const step=Math.max(1,Math.ceil((max-min)/50)*10),lo=Math.floor(min/step)*step,hi=Math.max(lo+step,Math.ceil(max/step)*step)
 const X=i=>54+i*91,Y=v=>15+210*(hi-v)/(hi-lo)
 let svg='<defs><linearGradient id="fill" x2="0" y2="1"><stop stop-color="#8578ff" stop-opacity=".23"/><stop offset="1" stop-color="#8578ff" stop-opacity="0"/></linearGradient></defs>'
 for(let v=lo;v<=hi;v+=step)svg+=`<path d="M54 ${Y(v)}H600" stroke="${v?'#e6eaf2':'#bac5d8'}" stroke-dasharray="4 4"/><text x="42" y="${Y(v)+4}" text-anchor="end">${v}</text>`
 series[0].forEach((_,i)=>svg+=`<text x="${X(i)}" y="250" text-anchor="middle">D${i}</text>`)
 series.forEach((s,j)=>{
   const d='M'+s.map((v,i)=>X(i)+' '+Y(v)).join(' L')
   if(!j)svg+=`<path d="${d}V225H54Z" fill="url(#fill)"/>`
   svg+=`<path d="${d}" fill="none" stroke="${colors[j]}" stroke-width="${j?2:3}" stroke-linejoin="round"/>`
   s.forEach((v,i)=>svg+=`<circle cx="${X(i)}" cy="${Y(v)}" r="3.5" fill="white" stroke="${colors[j]}" stroke-width="2"><title>D${i} · ${Object.values(scenarios)[j]} ${money(v)} HKD</title></circle>`)
 })
 return '<div class="legend">'+Object.values(scenarios).map((s,i)=>`<span><svg width="16" height="10"><rect y="4" width="16" height="3" rx="2" fill="${colors[i]}"/></svg> ${s}</span>`).join('')+`</div><div class="plot"><svg class="chart" viewBox="0 0 620 265" font-size="13" fill="#8290a8">${svg}</svg></div>`
}
function overview(r,variants){
 const m=r.performance,e=r.execution,a=r.attribution
 const metrics=[['净损益 · HKD',signed(m.net),'收益率 '+pct(m.return_rate,3)],['交易胜率',pct(m.win_rate,1),'已平仓 '+m.closed+' 笔'],['最大回撤',pct(m.max_drawdown,3),'最长连亏 '+m.longest_loss_streak+' 笔'],['交易费用 · HKD',money(e.fees),'股数成交率 '+pct(e.filled_rate,1)]]
 const bars=['entry_to_close','overnight','open_to_exit','costs'].map((k,i)=>`<div class="bar">${row(['买入至收盘','隔夜跳空','开盘至卖出','交易费用'][i],signed(a[k]))}<svg><rect width="100%" height="7" rx="4" fill="#eef1f7"/><rect width="${100*Math.abs(a[k])/Math.max(1,...Object.values(a).map(Math.abs))}%" height="7" rx="4" fill="${a[k]>=0?'#24b59e':'#ef7981'}"/></svg></div>`).join('')
 return grid(metrics.map(([k,v,n],i)=>'<article>'+row('<small>'+k+'</small>','<span class="ico">'+icon(i+7)+'</span>')+'<div class="metric">'+v+'</div>'+sub(n)+'</article>'))+
 split(card('累计损益走势 · HKD',chart(data.rows.filter(x=>x.variant===variant)),select('variant',variants,variant)),card('损益归因',bars+'<hr>'+row('净损益',signed(m.net)),tag(scenarios[scenario])))+comparison(variants)
}
function comparison(variants){
 return card('实验对比',table('方案 成交场景 净损益(HKD) 收益率 最大回撤 费用 平仓笔数',data.rows.map(r=>[variants[r.variant],scenarios[r.scenario],signed(r.performance.net),pct(r.performance.return_rate,3),pct(r.performance.max_drawdown,3),money(r.execution.fees),r.performance.closed])),tag('合成样本 · 3 个隔夜周期'))
}
function accounts(){
 const l=data.ledger,s=l.snapshot
 const summary=(t,a,c,v)=>sub(esc(t))+'<div class="metric">'+money(a)+'</div>'+row('现金',money(c))+'<hr>'+row('持仓市值',money(v))
 return grid([card('东方财富 · 本地账本',s?summary(s.time,s.equity,s.cash,s.value)+'<hr>'+row('相对初始资金',signed(s.equity-l.initial)):sub('无账本')),card('富途 · 本地验证快照',data.snapshots.map(x=>summary(x.observed,x.assets,x.cash_after,x.market_value)).join('<hr>')||sub('无快照'))],'forms')+
 card('富途港股模拟账户 · OpenD',live?summary(live.time,live.account.assets,live.account.cash,live.account.market_value)+table('持仓 股数 可卖',live.positions.map(p=>[esc(p.symbol),p.quantity,p.available]))+table('委托 方向 数量 已成交 均价 状态',live.orders.map(o=>[esc(o.symbol),esc(o.side),o.quantity,o.filled,money(o.average),esc(o.status)])):sub('尚未查询。手动读取资金、持仓和委托，结果仅在当前页面保留。'),btn('只读查询','probe'))
}
function settings(risk){
 const a=data.config.account,s=data.config.instances[0],p=s.parameters
 const fields=risk?{max_total:'账户总仓位 %',max_symbol:'账户单股 %',max_positions:'持仓数上限',daily_loss:'日亏损限制 %',drawdown:'回撤限制 %'}:{total:'策略总仓位 %',symbol:'策略单股 %',count:'持仓数上限',max_daily:'每日上限',take_profit:'止盈 %',stop_loss:'止损 %',max_spread_bps:'最大价差 bp',min_depth_lots:'最小深度（手）',weight_spread:'价差权重 %',start_before:'距收盘开始（秒）',end_before:'距收盘结束（秒）',exit_after:'开盘后退出（秒）'}
 const values=risk?a:{...p,total:s.max_total,symbol:s.max_symbol,count:s.max_positions}
 const inputs=Object.entries(fields).map(([k,n])=>`<label>${n}<input type="number" min="0" step="any" required name="${k}" data-scale="${n.endsWith('%')?100:1}" value="${Number((values[k]*(n.endsWith('%')?100:1)).toFixed(8))}"></label>`)
 const checks=risk?`<label><input type="checkbox" id="halt" ${a.halt?'checked':''}>暂停 M4 离线预演</label>`:'演练池 '+[...'ABCDE'].map(c=>`<label><input type="checkbox" value="DEMO.${c}" ${p.pool.split(',').includes('DEMO.'+c)?'checked':''}> ${c}</label>`).join('')
 return split(card(risk?'账户限制':'隔夜策略 · S1','<form>'+grid(inputs,'forms')+'<div class="actions">'+checks+'</div><hr><button class="primary">保存并预演</button></form>'),card('生效范围',sub('仅限 M4 合成盘口，不影响 M5 实验、平台账户或独立定时任务。')+'<hr>'+row('账户总上限',pct(a.max_total))+'<hr>'+row('策略总上限',pct(s.max_total))+'<hr>'+row('预算总上限',pct(Math.min(a.max_total,s.max_total)))+'<hr>'+tag(a.halt?'已暂停':'离线预演')+sub('版本 '+esc(data.config.version))))+
 card('预演明细',table('标的 处理 原因 股数 预留金额',data.events.map(e=>[esc(e.symbol),esc(({reserve:'预留',skip:'跳过',score:'评分'})[e.kind]||e.kind),esc(e.reason),e.qty,money(e.cost)])))
}

function render(){
 const variants=Object.fromEntries(data.rows.map(r=>[r.variant,(r.variant==='baseline'?'基准':'低仓位')+' · '+pct(r.symbol_limit,2)]))
 const r=data.rows.find(x=>x.variant===variant&&x.scenario===scenario)
 const controls=select('scenario',scenarios,scenario)
 const reports=select('report',data.reports,data.selected)
 const l=data.ledger
 const pages=[
 ()=>overview(r,variants),
 accounts,()=>settings(false),
 ()=>'<div class="block">'+card('运行 M5 合成实验',sub('固定模板单股上限 10%，对照组使用下方输入值。每次生成独立本地报告。')+'<hr><div class="actions"><label>对照上限 % <input id="cap" type="number" min="0.0001" max="9.9999" step="any" value="5"></label>'+btn('运行实验','run')+'</div>')+'</div><br>'+comparison(variants),
 ()=>'<div class="block">'+card('东方财富 · 手工记录',table('观察时间 标的 方向 股数 买入总成本或卖出净额',(l.trades||[]).map(t=>[esc(t.observed),esc(l.watch?.[t.code]||t.code),esc(t.side),t.qty,money(t.total_cost??t.net_proceeds)])))+'<br>'+card('富途 · 接口验证记录',table('观察时间 标的 方向 股数 均价 状态',data.snapshots.map(x=>[esc(x.observed),esc(x.code),esc(x.side),x.qty,money(x.avg),esc(x.status)])))+'<br>'+card('合成实验 · 平仓明细',table('周期 标的 数量 净损益',r.trades.map(t=>[t.cycle,esc(t.symbol),t.qty,signed(t.net)])),select('variant',variants,variant))+'</div>',
 ()=>settings(true),
 ()=>'<div class="block">'+card('最近 50 条操作',table('本机时间 操作',data.logs.map(x=>[esc(x.slice(0,19)),esc(x.slice(20))])))+'</div>'
 ]
 $('nav').innerHTML=names.map((n,i)=>(i===0?'<small>概览</small>':i===2?'<small>策略研究</small>':i===4?'<small>管理</small>':'')+`<button data-page="${i}" class="${page===i?'active':''}">${icon(i)}${n}</button>`).join('')
 $('#crumb').textContent='本地模拟  /  '+names[page]
 $('#view').innerHTML=row('<div><h1>'+['实验概览',...names.slice(1)][page]+'</h1>'+sub(['M5 合成数据 · 初始资金 '+money(r.initial)+' HKD · 仅验证机制','按来源独立展示 · HKD · 本地快照可能过期','M4 · 当前盘口演练','离线比较 · 报告按文件修改时间排列','平台记录与合成交易分别统计','M4 · 账户与策略共同限制仓位','仅记录工作台操作，不含账户内容'][page])+'</div>','<div class="actions">'+([0,4].includes(page)?controls:'')+(page===3?reports:page===0?btn('进入实验室 →','lab'):'')+'</div>')+pages[page]()
}
function toast(msg){
 clearTimeout(timer)
 $('output').textContent=msg
 $('output').hidden=false
 timer=setTimeout(()=>$('output').hidden=true,4500)
}
async function request(action,args={}){
 if(busy)return
 busy=true
 $('#time').textContent='正在读取…'
 document.querySelectorAll('button').forEach(b=>b.disabled=true)
 try{
  const res=await fetch('/'+action,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(args)})
  const result=await res.json()
  if(!res.ok)throw Error(result.error||'请求失败')
  if(action==='probe')live=result
  else data=result
  render()
  $('#time').textContent='读取于 '+new Date().toLocaleTimeString()
  if(action!=='state')toast({probe:'已读取模拟账户',save:'已保存本地预演版本',run:'六组实验已完成，报告已归档'}[action])
 }catch(e){$('#time').textContent='更新失败';toast(e.message);if(!data)$('#view').textContent=e.message}
 finally{busy=false;document.querySelectorAll('button').forEach(b=>b.disabled=false)}
}
document.onclick=e=>{
 const b=e.target.closest('button')
 if(!b||busy)return
 const a=b.dataset.action
 if(b.dataset.page||a==='lab'){page=a==='lab'?3:Number(b.dataset.page);render();window.scrollTo(0,0)}
 if(a==='refresh')request('state')
 if(a==='probe'){live=null;render();request('probe')}
 if(a==='run')request('run',{cap:String(+($('#cap').value/100).toFixed(6))})
}
document.onchange=e=>{
 const {id,value}=e.target
 if(id==='report')return request('state',{report:value})
 if(id==='variant')variant=value
 else if(id==='scenario')scenario=value
 else return
 render()
}
document.onsubmit=e=>{
 e.preventDefault()
 const patch={}
 for(const el of document.querySelectorAll('form input[name]'))patch[el.name]=String(+(el.value/el.dataset.scale).toFixed(8))
 if(page===5)patch.halt=$('#halt').checked
 else patch.pool=[...document.querySelectorAll('form input:checked')].map(x=>x.value).join(',')
 request('save',{patch,digest:data.digest})
}
request('state')
