"""Loopback-only local console. No order routes."""
from dataclasses import asdict
from datetime import datetime
from decimal import Decimal
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from tempfile import TemporaryDirectory
from apps.center import template, run, demand
from engine.config import parse, unique

ROOT=template.parents[1]
HOST='127.0.0.1:8765'
last_read=0

def authorized(host,origin):
    return host==HOST and origin=='http://'+HOST

def dump(obj):
    return json.dumps(obj,ensure_ascii=False,default=str,allow_nan=False)

def read(path,default=None):
    return json.loads(path.read_text(),object_pairs_hook=unique) if path.exists() else default

def edit(path,patch):
    obj=read(path)
    a=obj['account']
    s=obj['instances'][0]
    p=s['parameters']
    options={'total':(s,'max_total'),'symbol':(s,'max_symbol'),'count':(s,'max_positions'),
             **{k:(a,k) for k in ('max_total','max_symbol','max_positions','daily_loss','drawdown','halt')},
             **{k:(p,k) for k in p}}
    if type(patch)!=dict or not patch or patch.keys()-options.keys():
        raise ValueError('未知设置')
    for k,v in patch.items():
        section,key=options[k]
        if k=='halt':
            if type(v)!=bool:
                raise ValueError('开关无效')
        elif k=='pool':
            if not isinstance(v,str) or not re.fullmatch(r'DEMO\.[A-E](,DEMO\.[A-E]){0,4}',v):
                raise ValueError('请勾选演练标的')
        else:
            if not isinstance(v,str) or not re.fullmatch(r'[0-9]{1,6}(\.[0-9]{1,8})?',v):
                raise ValueError('数字格式错误')
            if type(section[key])==int:
                v=int(v)
        section[key]=v
    for row in (a,s):
        if Decimal(row['max_symbol'])>Decimal(row['max_total']):
            raise ValueError('单股上限不可超过总仓位上限')
    obj['version']='preview-'+str(time.time_ns())
    s['version']='S1-'+obj['version']
    cfg=parse(dump(obj))
    demand(cfg)
    run(cfg)
    return obj

def current(root):
    path=root/'local/preview.json'
    return path if path.exists() else template

def save(root,patch,digest):
    src=current(root)
    if parse(src.read_text()).digest!=digest:
        raise ValueError('配置已更新，请刷新后重试')
    obj=edit(src,patch)
    folder=root/'local/versions'
    folder.mkdir(exist_ok=True,parents=True)
    archive=folder/(obj['version']+'.json')
    archive.write_text(dump(obj))
    tmp=folder/'pending'
    tmp.write_text(dump(obj))
    tmp.replace(root/'local/preview.json')

def lab(cap='0.05'):
    if not isinstance(cap,str) or not re.fullmatch(r'0\.\d{1,6}',cap) or not 0<Decimal(cap)<Decimal('.1'):
        raise ValueError('对照单股上限须低于 10% 且大于零')
    cfg=read(ROOT/'configs/paper.json')
    cfg['variants']['lower_size']=cap
    with TemporaryDirectory() as folder:
        path=Path(folder)/'paper.json'
        path.write_text(dump(cfg))
        output=subprocess.check_output([sys.executable,'-m','apps.lab','--config',str(path),'--json'],
                                       cwd=ROOT,timeout=15,stderr=subprocess.DEVNULL)
    return json.loads(output)['runs']

def archive(root,cap):
    rows=lab(cap)
    folder=root/'local/reports'
    folder.mkdir(parents=True,exist_ok=True)
    filename=folder/f'm5-ui-{time.time_ns()}.json'
    tmp=filename.with_suffix('.tmp')
    tmp.write_text(dump(rows))
    tmp.replace(filename)

def state(root,report=''):
    local=root/'local'
    files=sorted((local/'reports').glob('m5-*.json'),key=lambda f:f.stat().st_mtime,reverse=True)
    options={f.name:datetime.fromtimestamp(f.stat().st_mtime).strftime('%Y-%m-%d %H:%M:%S') for f in files}
    if report and report not in options:
        raise ValueError('报告不存在')
    selected=report or next(iter(options),'')
    rows=read(local/'reports'/selected) if selected else lab()
    path=current(root)
    cfg=parse(path.read_text())
    ledger=read(root/'ledger.json',{})
    snapshots=[]
    for file in sorted(local.glob('sim-*.json'),reverse=True):
        item=read(file)
        if item.get('env')=='SIMULATE' and item.get('market')=='HK':
            snapshots.append({k:item.get(k) for k in 'code observed side qty avg status assets cash_after market_value'.split()})
    log=local/'console.log'
    return dict(ledger={k:ledger.get(k) for k in ('snapshot','trades','initial','watch') if k in ledger},
                snapshots=snapshots,config=read(path),digest=cfg.digest,events=[asdict(e) for e in run(cfg)],
                rows=rows,reports=options,selected=selected,
                logs=log.read_text().splitlines()[-50:][::-1] if log.exists() else [])

def probe():
    from adapters.futu.client import connect
    with connect() as (market,reader):
        account=asdict(reader.account())
        positions=[asdict(p) for p in reader.positions()]
        orders=[{k:v for k,v in asdict(o).items() if k!='ref'} for o in reader.orders()]
        print('RESULT '+dump(dict(account=account,positions=positions,orders=orders,market=market,
                                  time=datetime.now().isoformat(timespec='seconds'))))

def query():
    global last_read
    if last_read and time.monotonic()-last_read<35:
        raise ValueError('请在上次查询结束 35 秒后再试')
    try:
        output=subprocess.check_output([sys.executable,'-m','apps.dashboard','--probe'],cwd=ROOT,
            timeout=18,env=dict(os.environ,HOME=str(ROOT/'local')),stderr=subprocess.DEVNULL,text=True)
        return json.loads(next(line[7:] for line in output.splitlines() if line.startswith('RESULT ')))
    except Exception:
        raise ValueError('查询失败，请检查 OpenD 登录、模拟账户及 SDK 环境') from None
    finally:
        last_read=time.monotonic()

def log(message):
    (ROOT/'local').mkdir(exist_ok=True)
    with (ROOT/'local/console.log').open('a') as out:
        print(datetime.now().isoformat(timespec='seconds'),message,file=out)

class Console(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def reply(self,data,status=200,mime='application/json'):
        body=data if isinstance(data,bytes) else dump(data).encode()
        self.send_response(status)
        self.send_header('Content-Type',mime+'; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Security-Policy',"default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.send_header('X-Content-Type-Options','nosniff')
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        assets={'/':('index.html','text/html'),'/style.css':('style.css','text/css'),'/app.js':('app.js','text/javascript')}
        if self.headers.get('Host')!=HOST or self.path not in assets:
            return self.reply({},404)
        file,mime=assets[self.path]
        self.reply((ROOT/'web'/file).read_bytes(),mime=mime)

    def do_POST(self):
        if not authorized(self.headers.get('Host'),self.headers.get('Origin')) or self.headers.get('Content-Type')!='application/json':
            return self.reply({},403)
        actions={'/save':'保存演练参数','/run':'完成合成实验','/probe':'只读查询富途'}
        try:
            size=int(self.headers.get('Content-Length','0'))
            if not 0<size<=4096:
                raise ValueError()
            args=json.loads(self.rfile.read(size),object_pairs_hook=unique)
            if type(args)!=dict:
                raise ValueError()
            if self.path=='/state':
                result=state(ROOT,args.get('report',''))
            elif self.path in actions:
                (ROOT/'local').mkdir(exist_ok=True)
                if self.path=='/save':
                    save(ROOT,args['patch'],args['digest'])
                elif self.path=='/run':
                    archive(ROOT,args['cap'])
                result=query() if self.path=='/probe' else state(ROOT)
                log(actions[self.path])
                if self.path!='/probe':
                    result['logs']=[datetime.now().isoformat(timespec='seconds')+' '+actions[self.path]]+result['logs'][:49]
            else:
                return self.reply({},404)
        except Exception as exc:
            if self.path in actions:
                log(actions[self.path]+' 失败')
            message=str(exc) if type(exc)==ValueError and re.match('[一-龥]',str(exc)) else '读取失败，请检查本地文件和参数格式'
            return self.reply(dict(error=message),400)
        self.reply(result)

if __name__=='__main__':
    if '--probe' in sys.argv:
        probe()
    else:
        from http.server import ThreadingHTTPServer
        import threading
        lock=threading.Lock()
        class Handler(Console):
            def do_POST(self):
                with lock:
                    super().do_POST()
        with ThreadingHTTPServer(('127.0.0.1',8765),Handler) as server:
            print('http://'+HOST,flush=True)
            if '--open' in sys.argv:
                import webbrowser
                webbrowser.open('http://'+HOST)
            server.serve_forever()
