"""Local offline checks. No access to accounts or private ledgers."""
import ast
import os
from pathlib import Path
import re
import subprocess
import sys
from policy import check_history, check_index

ROOT = Path(__file__).resolve().parent
if not check_index(ROOT):
    print("本目录未初始化 Git，跳过实际索引检查，保留临时仓库测试。")
# Allowed first-party dependencies for the planned top-level packages.
allowed = {
    'contracts': set(),
    'engine': {'contracts'},
    'strategies': {'contracts'},
    'markets': {'contracts'},
    'storage': {'contracts'},
    'adapters': {'contracts'},
    'research': {'contracts'},
    'paper': {'contracts'},
    'analytics': {'contracts'},
    'backtest': {'contracts','engine','paper','strategies','analytics'},
    'apps': set(),
}
allowed['apps'] = set(allowed)
for layer, deps in allowed.items():
    for path in (ROOT / layer).rglob('*.py'):
        tree = ast.parse(path.read_text())
        check_history(path.relative_to(ROOT), tree)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names = [item.name for item in node.names]
            elif isinstance(node, ast.ImportFrom) and not node.level:
                names = [node.module]
            else:
                continue
            for name in names:
                top = name.split('.')[0]
                if (top in allowed and top not in deps | {layer}) or (
                    top == 'futu' and layer != 'adapters'):
                    sys.exit(f'{path}:{node.lineno} 禁止依赖 {name}')
for path in [ROOT/'README.md', ROOT/'AGENTS.md', *(ROOT/'docs').glob('*.md')]:
    for link in re.findall(r'\]\(([^)]+)\)', path.read_text()):
        if not link.startswith(('https://', 'http://', '#')):
            if not (path.parent / link.split('#')[0]).is_file():
                sys.exit(f'{path.name} 缺少 {link}')
env = dict(os.environ, PYTHONOPTIMIZE='0')
for args in [['test_ledger.py'], ['-m', 'unittest', '-v', 'test_rules', 'test_observe', 'test_gateway', 'test_preview', 'test_history', 'test_boundaries', 'test_center', 'test_paper', 'test_dashboard']]:
    subprocess.run([sys.executable, *args], cwd=ROOT, env=env, check=True)
print('离线检查通过。只检查本地文档链接、现有目标包的静态导入、账本、适配器与离线规划、历史回放与策略中心与模拟撮合回归。')
