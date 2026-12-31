import json
from dataclasses import replace
from decimal import Decimal as D
from pathlib import Path
from unittest import TestCase

from apps.preview import sample, registry
from engine.config import parse
from engine.preview import plan
from contracts.preview import Exposure

class PreviewTests(TestCase):
    def setUp(self):
        self.raw = json.loads(Path('configs/demo.json').read_text())
        self.view = sample()

    def run_plan(self):
        return plan(parse(json.dumps(self.raw)), self.view, registry())

    def buys(self):
        return [e for e in self.run_plan().events if e.kind=='reserve']

    def test_caps(self):
        self.raw['instances']=self.raw['instances'][:1]
        self.raw['instances'][0]['max_total']='0.50'
        self.assertEqual(self.run_plan().ceilings['alpha'], D('0.20'))
        self.assertLessEqual(sum(e.cost for e in self.buys()),D(20000))

    def test_no_future_or_late_arrival(self):
        baseline=self.run_plan()
        first=self.view.quotes[0]
        for q in (replace(first,price=D(999),received=self.view.now+1),
                  replace(first,price=D(999),stamp=self.view.now+1)):
            self.view=replace(self.view,quotes=self.view.quotes+(q,))
            self.assertEqual(self.run_plan(),baseline)

    def test_controls(self):
        for change in (dict(halted=True),dict(market_open=False),dict(reconciled=False),
                       dict(peak=D(120000)),dict(day_start=D(110000)),
                       dict(now=self.view.now+31),dict(cash=D(5))):
            self.view=replace(sample(),**change)
            self.assertFalse(self.buys(),change)

    def test_config(self):
        for change in (dict(mode='live'),dict(schema=True),dict(extra=1)):
            with self.assertRaises(ValueError):
                parse(json.dumps({**self.raw,**change}))
        for value in ('NaN','50','-1',True):
            self.raw['account']['max_total']=value
            with self.assertRaises(ValueError):
                self.run_plan()

    def test_shared_account(self):
        self.assertEqual(len(self.buys()),2)
        self.assertEqual(len(set(e.symbol for e in self.buys())),2)
        self.view=replace(self.view,cash=D(92000),exposure=(Exposure('beta','DEMO.B',D(8000),D(1000)),))
        self.assertEqual([b.symbol for b in self.buys()],['DEMO.A'])

    def test_replay(self):
        initial=self.run_plan()
        self.assertEqual(initial,self.run_plan())
        self.raw['instances'].reverse()
        self.assertEqual(initial,self.run_plan())

    def test_pending_consumes_cash(self):
        self.view=replace(self.view,cash=D(1500),exposure=(Exposure('alpha','DEMO.C',D(0),D(1000)),))
        self.assertFalse(self.buys())

    def test_budget_change(self):
        self.raw['instances']=self.raw['instances'][:1]
        for settings in (self.raw['account'],self.raw['instances'][0]):
            settings.update(max_total='0.50',max_symbol='0.25')
        self.assertEqual(self.run_plan().ceilings['alpha'],D('0.50'))
        self.assertLessEqual(sum(e.cost for e in self.buys()),D(50000))
        self.assertGreater(sum(e.cost for e in self.buys()),D(40000))

    def test_per_symbol_staleness(self):
        first=self.view.quotes[0]
        self.view=replace(self.view,quotes=(replace(first,stamp=self.view.now-31),))
        self.assertFalse(self.buys())

    def test_unregistered(self):
        self.raw['instances'][0]['plugin']='unknown'
        with self.assertRaises(ValueError):
            self.run_plan()

    def test_instance_ceiling(self):
        self.raw['instances'][0]['max_total']='0.05'
        self.assertEqual([e.owner for e in self.buys()],['alpha','beta'])
        self.assertLessEqual(self.buys()[0].cost,D(5000))

    def test_drawdown_day_and_halt(self):
        for change in (dict(day_start=D(103000),peak=D(103000)),dict(peak=D(106000))):
            self.view=replace(sample(),**change)
            self.assertEqual(self.run_plan().events[0].kind,'halt')
        self.raw['account']['halt']=True
        self.assertEqual(self.run_plan().events[0].reason,'急停')

    def test_frozen_exit(self):
        from contracts.preview import ExitRule
        from engine.exits import review
        q=self.view.quotes[0]
        rule=ExitRule('alpha','old','DEMO.A',100,60,D(10),D('.02'),D('.015'),self.view.now+100)
        self.assertEqual(review(rule,q,self.view.now,30).qty,60)
        self.assertEqual(review(rule,replace(q,price=D(9)),self.view.now,30).reason,'止损')
        self.assertEqual(review(rule,replace(q,price=D(10)),self.view.now,30).kind,'hold')
        self.assertEqual(review(replace(rule,available=0),q,self.view.now,30).kind,'blocked')
        self.assertEqual(review(rule,q,self.view.now+200,30).kind,'blocked')
        expired=replace(rule,deadline=self.view.now)
        self.assertEqual(review(expired,replace(q,price=D(10)),self.view.now,30).reason,'到期')
