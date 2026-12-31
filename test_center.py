import json
from decimal import Decimal as D
from dataclasses import replace
from unittest import TestCase
from unittest.mock import patch
from apps.center import fixture, run, template
from engine.config import parse
from engine.center import evaluate
from strategies.overnight import Snapshot
from research.overnight import Minute, screen

class CenterTests(TestCase):
    def setUp(self):
        self.cfg=parse(template.read_text())
        self.view,self.session=fixture()

    def evaluate(self):
        return evaluate(self.cfg,self.view,self.session,{'snapshot':Snapshot()})

    def test_no_history(self):
        with patch('socket.socket.connect',side_effect=AssertionError):
            self.assertEqual(run(self.cfg),run(self.cfg))
        self.assertFalse(hasattr(self.view.quotes[0],'previous'))
        from apps.preview import sample
        self.view=replace(self.view,quotes=sample().quotes)
        with self.assertRaises(ValueError):
            self.evaluate()

    def test_window(self):
        for s in (replace(self.session,half_day=True), replace(self.session,close=self.view.now+120)):
            self.session=s
            self.assertFalse(any(e.kind=='reserve' for e in self.evaluate()))

    def test_selection(self):
        events=self.evaluate()
        self.assertEqual([e.symbol for e in events if e.kind=='reserve'],['DEMO.A','DEMO.B'])
        self.assertTrue(any('价差' in e.reason and e.kind=='skip' for e in events))
        self.view=replace(self.view,quotes=self.view.quotes[::-1])
        self.assertEqual(events,self.evaluate())

    def test_uncertain(self):
        q=self.view.quotes[0]
        for bad in (replace(q,received=self.view.now+1),replace(q,stamp=self.view.now-100),
                    replace(q,ask_size=0),replace(q,suspended=True),replace(q,bid=q.ask+D(1))):
            self.view=replace(self.view,quotes=(bad,))
            self.assertFalse(any(e.kind=='reserve' for e in self.evaluate()))

    def test_exits(self):
        rule=Snapshot().freeze(self.cfg.instances[0],self.session,'DEMO.A',100,100,D('10'))
        self.assertEqual(rule.deadline,self.session.next_open+1800)
        q=replace(self.view.quotes[0],bid=D('9'),ask=D('9.01'),
                  stamp=self.session.next_open,received=self.session.next_open)
        self.assertEqual(Snapshot().exit(rule,q,q.received,30).reason,'止损')

    def test_original(self):
        bars=[Minute(i*60,D('10.20'),D('10.21'),100,D(1020),i*60) for i in range(30)]
        bars[-1]=Minute(1740,D('10.40'),D('10.45'),100,D(1040),1740)
        self.assertTrue(screen(D(10),bars,1740).passed)
        self.assertFalse(screen(D(10),bars[:-1],1740).passed)
        bars[-1]=replace(bars[-1],high=D('11'))
        self.assertFalse(screen(D(10),bars,1740).passed)

    def test_demand(self):
        from apps.center import demand
        report=demand(self.cfg)
        self.assertFalse(report['collect'])
        self.assertEqual(report['quota_upper'],5)
        self.assertEqual(demand(self.cfg,{('DEMO.A','1m')})['quota_upper'],5)
        self.assertEqual(demand(self.cfg,set(report['missing']))['quota_upper'],0)

    def test_daily_and_visible_limit(self):
        self.session=replace(self.session,opened_today=('DEMO.A',))
        buys=[e for e in self.evaluate() if e.kind=='reserve']
        self.assertEqual([(e.symbol,e.qty) for e in buys],[('DEMO.B',600)])
        self.session=replace(self.session,opened_today=('DEMO.C','DEMO.D'))
        self.assertFalse(any(e.kind=='reserve' for e in self.evaluate()))

    def test_exit_window(self):
        rule=Snapshot().freeze(self.cfg.instances[0],self.session,'DEMO.A',100,100,D('10'))
        q=self.view.quotes[0]
        self.assertEqual(Snapshot().exit(rule,q,self.view.now,30).kind,'blocked')
        q=replace(q,stamp=rule.deadline,received=rule.deadline,bid=D('10'),ask=D('10.01'))
        self.assertEqual(Snapshot().exit(rule,q,rule.deadline,30).reason,'到期')

    def test_invalid_config(self):
        for key,v in [('weight_spread','1.5'),('max_daily','0'),('history','true')]:
            raw=json.loads(template.read_text())
            raw['instances'][0]['parameters'][key]=v
            with self.assertRaises(ValueError):
                run(parse(json.dumps(raw)))

    def test_R1_late(self):
        bars=[Minute(i*60,D('10.20'),D('10.21'),100,D(1020),i*60) for i in range(30)]
        bars[-1]=Minute(1740,D('10.40'),D('10.45'),100,D(1040),received=1750)
        self.assertFalse(screen(D(10),bars,1740).passed)
