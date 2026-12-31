"""Explicit one-shot simulation audit. Each account gets a separate local journal."""
import argparse
import os
from pathlib import Path
from adapters.futu.client import pinned_session
from engine.audit import reconcile
from engine.journal import Journal

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--connect', action='store_true')
    if not parser.parse_args().connect:
        print('离线模式。未连接或写入。')
        return
    home = Path(__file__).resolve().parents[1] / 'local'
    home.mkdir(exist_ok=True,mode=0o700)
    os.environ['HOME'] = str(home)
    os.umask(0o077)
    try:
        session = pinned_session()
        with session() as reader:
            name = reader.journal_name()
        with Journal(home/name) as journal:
            deltas = reconcile(session,journal)
        print('模拟快照一致，订单记录',len(deltas),'首次观察或新增成交股数',sum(deltas))
    except Exception as exc:
        raise SystemExit(f'核对中止（{type(exc).__name__}），需人工复核。未提交委托。') from None
if __name__=='__main__':
    main()
