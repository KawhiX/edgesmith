import subprocess
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock
from adapters.futu.client import Reader
from contracts.gateway import ReadPort
from research.futu_history import ResearchHistory

class BoundaryTests(TestCase):
    def test_runtime(self):
        for port in (Reader,ReadPort):
            self.assertFalse(hasattr(port,'history'))
        self.assertNotIn('daily_history',Reader.capabilities)

    def test_disabled(self):
        q=Mock()
        with self.assertRaises(PermissionError):
            ResearchHistory(q).daily('HK.00001',date.today(),date.today())
        self.assertFalse(q.mock_calls)

    def test_budget(self):
        with TemporaryDirectory() as d:
            q=Mock()
            q.get_history_kl_quota.return_value=(0,(1,2,[]))
            q.request_history_kline.return_value=(0,Mock(**{'to_dict.return_value':[]}),None)
            def fetch(now):
                reader=ResearchHistory(q,enabled=True)
                reader._path=Path(d)/'quota.sqlite'
                reader._clock=lambda:now
                return reader.daily('HK.00001',date.today(),date.today())
            fetch(100)
            for t in (100,102,99):
                with self.assertRaises(RuntimeError):
                    fetch(t)
            self.assertEqual(q.request_history_kline.call_count,1)
            q.get_history_kl_quota.return_value=(0,(2,0,[]))
            with self.assertRaises(RuntimeError):
                fetch(104)
            q.get_history_kl_quota.return_value=(-1,None)
            with self.assertRaises(RuntimeError):
                fetch(136)
            self.assertEqual(q.request_history_kline.call_count,1)

    def test_git(self):
        with TemporaryDirectory() as d:
            root=Path(d)
            def git(*args):
                return subprocess.check_output(['git','-C',d,*args],text=True)
            git('init','-q')
            (root/'.gitignore').write_text(Path('.gitignore').read_text())
            private=['local/profile.py','data/foo.csv','docs/private.md','orders.json',
                     'local/ledger.json','test_user.py','apps/debug.py','configs/user.json',
                     'data/x.parquet','model.pkl','.env.example','capture.jpeg','cache.db','logs/1.log']
            public=['README.md','engine/config.py','adapters/futu/client.py','docs/rules.md']
            for name in private+public:
                p=root/name
                p.parent.mkdir(parents=True,exist_ok=True)
                p.touch()
            git('add','.')
            self.assertEqual(set(git('ls-files').splitlines()),set(public+['.gitignore']))
            from policy import check_index
            self.assertTrue(check_index(root))
            git('add','-f','orders.json')
            with self.assertRaises(ValueError):
                check_index(root)

    def test_imports(self):
        import ast
        from policy import check_history
        for code in ('from engine import replay','from research.futu_history import ResearchHistory',
                     'from .replay import replay','import storage.history','q.request_history_kline()'):
            with self.assertRaises(ValueError):
                check_history('engine/preview.py',ast.parse(code))
