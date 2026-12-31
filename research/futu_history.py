"""Research-only daily bars. Not registered with any app or trading adapter."""
from pathlib import Path
import re
import sqlite3
import time
from contextlib import closing
from datetime import date
from decimal import Decimal

class ResearchHistory:
    def __init__(self, quote_context, *, enabled=False):
        self._q = quote_context
        self._enabled = enabled is True
        self._path = Path(__file__).resolve().parents[1]/'local'/'research'/'quota.sqlite'
        self._clock = time.time

    def _reserve(self, lane, *, cooldown=False):
        self._path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with closing(sqlite3.connect(self._path)) as db, db:
            db.execute('BEGIN IMMEDIATE')
            db.execute('CREATE TABLE IF NOT EXISTS gate (id INTEGER PRIMARY KEY, until REAL)')
            now = self._clock()
            item = db.execute('SELECT until FROM gate WHERE id=?',(lane,)).fetchone()
            if item and now < item[0] and not cooldown:
                raise RuntimeError('历史接口冷却中，禁止自动重试')
            delay = 30 if cooldown else 3.1
            db.execute('INSERT OR REPLACE INTO gate VALUES (?,?)',
                       (lane, max(item[0] if item else now, now+delay)))

    def daily(self, symbol, start, end):
        if not self._enabled:
            raise PermissionError('未显式启用离线研究采集')
        if (not re.fullmatch(r'HK\.[0-9]{5}',symbol) or type(start)!=date
                or type(end)!=date or not 0 <= (end-start).days <= 365):
            raise ValueError('只接受单只港股和至多跨365天的日线请求')
        self._reserve(1)
        try:
            rc, quota = self._q.get_history_kl_quota(get_detail=False)
            if rc or type(quota[1]) is not int or quota[1]<=0:
                raise RuntimeError
            self._reserve(2)
            rc, frame, more = self._q.request_history_kline(
                symbol,start=start.isoformat(),end=end.isoformat(),
                ktype='K_DAY',autype=None,max_count=1000)
            if rc or more:
                raise RuntimeError
            # Raw research rows only. No invented publication or receipt timestamp.
            result=[]
            for row in frame.to_dict('records'):
                day=date.fromisoformat(row['time_key'][:10])
                if row['code']!=symbol or not start<=day<=end:
                    raise ValueError
                prices=tuple(Decimal(str(row[k])) for k in ('open','high','low','close'))
                result.append((day,symbol,*prices,row['volume']))
            return tuple(result)
        except Exception:
            self._reserve(1, cooldown=True)
            self._reserve(2, cooldown=True)
            raise RuntimeError('历史查询中止，需核对额度、权限和返回完整性') from None
