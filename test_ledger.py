from build import stats,D
d=dict(initial=500000,start='2024-01-08 09:30',trades=[],reviews=[])
assert stats(d)[:4]==(500000,{},[],0)
def fill(side,q,p):
    d['trades'].append(dict(code='00001',time='2024-01-08 15:50' if side=='买' else '2024-01-09 09:35',side=side,qty=q,price=p,fee=10))
fill('买',200,100)
fill('卖',100,103)
assert stats(d)[1]['00001'][:2]==[100,10005]
fill('卖',100,99)
d['reviews']=[dict(date='2024-01-08',close=510000),dict(date='2024-01-09',close=504900)]
s=stats(d)
assert s[:4]==(500170,{},[170],2) and s[6]==D('.01') and s[7]==1
fill('卖',1,100)
try: stats(d)
except (ValueError,KeyError): pass
else: raise AssertionError

from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import patch
import build
with TemporaryDirectory() as folder:
    root=Path(folder)
    (root/'ledger.json').write_text('unreadable')
    (root/'index.html').write_text('keep')
    with patch.object(build,'root',root):
        build.build(demo=True)
    assert (root/'index.html').read_text()=='keep'
    assert (root/'ledger.json').read_text()=='unreadable'
    page=(root/'local/ledger-demo.html').read_text()
    assert '合成演示' in page and '+90.00' in page
print('OK')
