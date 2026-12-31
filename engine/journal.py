"""One SQLite file per simulation account. Never automatically retry a write."""
import sqlite3
from decimal import Decimal

class Journal:
    def __init__(self, path):
        self.db = sqlite3.connect(path, isolation_level='IMMEDIATE')
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS intents (
          key TEXT PRIMARY KEY, ref TEXT, request TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS events (
          id INTEGER PRIMARY KEY, ref TEXT, symbol TEXT, side TEXT, qty INTEGER,
          filled INTEGER, avg TEXT, status TEXT, observed TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE INDEX IF NOT EXISTS by_ref ON events(ref,id);
        """)
    def __enter__(self):
        return self
    def __exit__(self,*exc):
        self.db.close()

    def reserve(self,key,cmd=None):
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            if not key or self.pending():
                raise ValueError('未决指令，禁止重发')
            try:
                self.db.execute('INSERT INTO intents(key,request) VALUES (?,?)',(key,repr(cmd)))
            except sqlite3.IntegrityError:
                raise ValueError('重复意向') from None

    def pending(self):
        return [r[0] for r in self.db.execute('SELECT key FROM intents WHERE ref IS NULL')]

    def bind(self,key,ref):
        with self.db:
            if not ref or self.db.execute('UPDATE intents SET ref=? WHERE key=? AND ref IS NULL',
                                          (ref,key)).rowcount!=1:
                raise ValueError('意向关联失败')

    def update(self,o):
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            row = self.db.execute('SELECT symbol,side,qty,filled,avg,status FROM events WHERE ref=? ORDER BY id DESC LIMIT 1',
                                  (o.ref,)).fetchone()
            current = (o.symbol,o.side,o.quantity,o.filled,str(o.average),o.status)
            if row == current:
                return 0
            if row and (row[:3]!=current[:3] or row[3]>o.filled or
                        row[5] in ('filled','cancelled','rejected') or
                        (row[3]==o.filled and Decimal(row[4])!=o.average)):
                raise ValueError('订单状态冲突，需人工核对')
            self.db.execute('INSERT INTO events(ref,symbol,side,qty,filled,avg,status) VALUES (?,?,?,?,?,?,?)',
                            (o.ref,*current))
            return o.filled-(row[3] if row else 0)
