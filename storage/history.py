"""Immutable local batches. SQLite backend, no default persistent file."""
from dataclasses import asdict
from decimal import Decimal
from hashlib import sha256
import json
import sqlite3
from contracts.history import Candle, Dataset, validate

def encode(value):
    return json.dumps(asdict(value),default=str,sort_keys=True,separators=(',',':'))

def digest(meta, payload):
    h=sha256(meta.encode())
    for item in payload:
        h.update(b'\n'+item.encode())
    return h.hexdigest()

class History:
    def __init__(self,path=':memory:'):
        self.db=sqlite3.connect(path)
        self.db.executescript("""
          PRAGMA foreign_keys=ON;
          CREATE TABLE IF NOT EXISTS datasets(id TEXT PRIMARY KEY, meta TEXT NOT NULL);
          CREATE TABLE IF NOT EXISTS candles(
              dataset TEXT NOT NULL REFERENCES datasets(id), seq INTEGER NOT NULL,
              payload TEXT NOT NULL, PRIMARY KEY(dataset,seq));
        """)

    def __enter__(self):
        return self

    def __exit__(self,*args):
        self.db.close()

    def save(self,spec,rows):
        data=validate(spec,rows)
        meta=encode(spec)
        payload=[encode(r) for r in data]
        key=digest(meta,payload)
        with self.db:
            inserted=self.db.execute('INSERT OR IGNORE INTO datasets VALUES (?,?)',(key,meta))
            if inserted.rowcount:
                self.db.executemany('INSERT INTO candles VALUES (?,?,?)',
                                    ((key,i,line) for i,line in enumerate(payload)))
            else:
                self.load(key)
        return key

    def load(self,key):
        hit=self.db.execute('SELECT meta FROM datasets WHERE id=?',(key,)).fetchone()
        if not hit:
            raise KeyError('未知数据版本')
        payload=[row[0] for row in self.db.execute(
            'SELECT payload FROM candles WHERE dataset=? ORDER BY seq',(key,))]
        if digest(hit[0],payload)!=key:
            raise ValueError('存储内容与摘要不一致')
        meta=json.loads(hit[0])
        meta['windows']=tuple(map(tuple,meta['windows']))
        meta['symbols']=tuple(meta['symbols'])
        spec=Dataset(**meta)
        def decode(item):
            row=json.loads(item)
            for field in ('open','high','low','close'):
                row[field]=Decimal(row[field])
            return Candle(**row)
        return spec,validate(spec,map(decode,payload))
