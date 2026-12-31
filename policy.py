"""Offline checks of the publication list and runtime import boundaries."""
import ast
import subprocess
from pathlib import Path

def check_index(root):
    if not (root/'.git').exists():
        return False
    def git(*args):
        return subprocess.check_output(['git','-C',str(root),*args])
    entries=git('ls-files','--stage','-z').split(b'\0')
    public={line[2:] for line in (root/'.gitignore').read_text().splitlines()
            if line.startswith('!/') and not line.endswith('/')}
    for entry in filter(None,entries):
        info,name=entry.split(b'\t',1)
        path=name.decode()
        if (path not in public or info.split()[0] not in (b'100644',b'100755')
                or (root/path).is_symlink()):
            raise ValueError('索引包含未批准文件或链接，禁止提交和发布')
    return True

def check_history(path, tree):
    path=Path(path)
    if path.parts[0]=='research':
        return
    offline = str(path) in {'engine/replay.py','apps/replay.py','storage/history.py',
                             'adapters/synthetic.py','contracts/history.py','apps/lab.py'}
    denied=('apps.lab','backtest','analytics','research','storage','engine.replay','contracts.history','adapters.synthetic','apps.replay')
    for node in ast.walk(tree):
        if isinstance(node,ast.Attribute) and node.attr in {
            'request_history_kline','get_history_kl_quota','get_cur_kline','get_rt_data','get_history_kline'}:
            raise ValueError(f'{path} 禁止在研究模块外访问历史行情')
        if offline:
            continue
        imports=[]
        if isinstance(node,ast.Import):
            imports=[n.name for n in node.names]
        if isinstance(node,ast.ImportFrom):
            prefix=node.module or ''
            if node.level:
                prefix='.'.join((*path.parts[:-node.level],prefix)).strip('.')
            imports=[prefix]+[prefix+'.'+n.name for n in node.names]
        if any(x==d or x.startswith(d+'.') for x in imports for d in denied
               if not (path.parts[0]=='backtest' and d=='analytics')):
            raise ValueError(f'{path} 禁止交易路径依赖离线历史数据')
