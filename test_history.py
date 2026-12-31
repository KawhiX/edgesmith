from dataclasses import replace
from decimal import Decimal as D
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from apps.replay import demo, simulate
from storage.history import History
from engine.replay import replay, validate
from markets.sessions import grid

class HistoryTests(TestCase):
    def setUp(self):
        self.spec,self.rows=demo()

    def test_calendar(self):
        self.assertEqual(grid(((0,120),(300,360)),60),((0,60),(60,120),(300,360)))
        self.assertEqual(grid(((0,120),),None),((0,120),))
        self.assertEqual(grid((),60),())
        with self.assertRaises(ValueError):
            grid(((0,120),(60,180)),60)

    def test_quality(self):
        r,*tail=self.rows
        for bad in (replace(r,volume=-1),replace(r,high=D('NaN')),
                    replace(r,low=r.high+D(1)),replace(r,received=r.end-1),
                    replace(r,symbol='OTHER'),replace(r,start=r.start+1)):
            with self.assertRaises(ValueError):
                validate(self.spec,[bad,*tail])
        for rows in (tail,[r,*self.rows]):
            with self.assertRaises(ValueError):
                validate(self.spec,rows)

    def test_storage(self):
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/'demo.sqlite'
            with History(path) as h:
                key=h.save(self.spec,self.rows)
                self.assertEqual(key,h.save(self.spec,reversed(self.rows)))
                with self.assertRaises(ValueError):
                    h.save(self.spec,self.rows[1:])
            with History(path) as h:
                self.assertEqual(h.load(key),(self.spec,self.rows))
                self.assertNotEqual(key,h.save(replace(self.spec,version='v2'),self.rows))

    def test_A1(self):
        first=self.rows[0]
        at=first.end
        self.assertEqual(list(replay(self.spec,self.rows,[at]))[0][1],())
        later=replace(self.rows[-1],volume=999)
        self.assertEqual(list(replay(self.spec,self.rows,[at+2])),
                         list(replay(self.spec,self.rows[:-1]+(later,),[at+2])))

    def test_offline(self):
        with patch('socket.socket.connect',side_effect=AssertionError('unexpected network')):
            self.assertEqual(simulate(),simulate())

    def test_delayed_and_reversed(self):
        a,b,*rest=self.rows
        delayed=replace(a,received=a.end+90)
        at=a.end+90
        _,bars=next(replay(self.spec,(delayed,b,*rest),[at]))
        self.assertEqual(bars[0].end,a.end+60)
        with self.assertRaises(ValueError):
            list(replay(self.spec,self.rows,[at,at-1]))

    def test_integrity(self):
        with History() as h:
            key=h.save(self.spec,self.rows)
            h.db.execute('DELETE FROM candles WHERE seq=0')
            with self.assertRaises(ValueError):
                h.load(key)

    def test_instrument_cutoff(self):
        from engine.replay import to_ticks
        from adapters.synthetic import DemoInstruments
        from unittest.mock import Mock
        r=self.rows[0]
        instrument=DemoInstruments().at(r.symbol,r.received)
        source=Mock()
        source.at.return_value=replace(instrument,known_at=r.received+1)
        with self.assertRaises(ValueError):
            tuple(to_ticks([r],source,r.received,'HKD'))
