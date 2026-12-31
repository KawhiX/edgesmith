from decimal import Decimal as D
from unittest import TestCase
from unittest.mock import patch
from contracts.gateway import Instruction
from paper.broker import Paper
from paper.models import Costs, Market
from analytics.performance import metrics, attribution

def cmd(key='a',side='BUY',n=200,price='10'):
    return Instruction(key,side,'DEMO.A',n,D(price))

def tick(t=1,price='10',size=100,**kw):
    return Market('DEMO.A',t,D(price),D(price),size,size,**kw)

class PaperTests(TestCase):
    def setUp(self):
        self.b=Paper(D(10000),Costs(minimum=D(3)),{'DEMO.A':100})

    def test_freeze_partial(self):
        b=self.b
        b.submit(cmd(),0)
        self.assertEqual(b.available,D(7997))
        b.match(tick(0))
        self.assertFalse(b.fills)
        b.match(tick(1))
        self.assertEqual(b.frozen,D(1000))
        b.match(tick(2))
        self.assertEqual(b.cash,D(7997))
        self.assertEqual(b.frozen,0)
        self.assertEqual(b.orders()[0].status,'filled')
        self.assertEqual(sum(f.fee for f in b.fills),3)

    def test_cancel(self):
        b=self.b
        b.submit(cmd(),0)
        b.match(tick())
        b.cancel('a',2)
        self.assertEqual(b.available,D(8997))
        b.submit(cmd('s','SELL',100),3)
        self.assertEqual(b.positions()[0].available,0)
        b.expire(4)
        self.assertEqual(b.positions()[0].available,100)

    def test_limits(self):
        b=self.b
        for c in [cmd('s','SELL'),cmd('x',n=101),cmd('z',n=1000)]:
            self.assertEqual(b.submit(c,0),'rejected')
        b.submit(cmd(),1)
        with self.assertRaises(ValueError):
            b.submit(cmd(),1)
        b.match(tick(2,'11'))
        self.assertFalse(b.fills)
        self.assertEqual(b.cash,10000)

    def test_shared_depth(self):
        b=self.b
        b.submit(cmd(),0)
        b.submit(cmd('b'),0)
        b.match(tick(1,size=300))
        self.assertEqual([o.filled for o in b.orders()],[200,100])
        with self.assertRaises(ValueError):
            b.match(tick(1,size=300))

    def test_A5(self):
        b=Paper(D(50000),Costs(minimum=D(30)),{'DEMO.A':100})
        b.submit(cmd(n=100,price='100'),0)
        b.match(tick(1,'100'))
        b.submit(cmd('s','SELL',100,'100.5'),2)
        b.match(tick(3,'100.5'))
        self.assertEqual(b.cash,D(49990))
        self.assertEqual(b.realized,-10)
        self.assertEqual(b.closed,[-10])

    def test_bar(self):
        b=self.b
        b.submit(cmd(),1)
        for t,start,low in [(60,0,'9'),(120,60,'10'),(180,120,'9')]:
            b.match(tick(t,'11',start=start,low=D(low),high=D(12)))
        self.assertEqual([f.time for f in b.fills],[180])
        self.assertEqual(b.fills[0].price,10)

    def test_latency(self):
        b=Paper(D(10000),Costs(delay=500,slip_bps=D(10)),{'DEMO.A':100})
        b.submit(cmd(),0)
        b.match(tick(499,'9'))
        b.match(tick(500,'10'))
        self.assertFalse(b.fills)
        b.match(tick(501,'9'))
        self.assertEqual(b.fills[0].price,D('9.01'))

    def test_accounting(self):
        b=self.b
        b.submit(cmd(),0)
        b.match(tick(1,size=200))
        b.submit(cmd('s','SELL',200,'9'),2)
        b.match(tick(3,'11'))
        self.assertEqual(b.realized,D('95.5'))
        self.assertFalse(b.closed)
        b.match(tick(4,'9'))
        self.assertEqual(b.closed,[-6])
        self.assertEqual(b.account().assets,b.initial+b.realized)
        self.assertEqual(sum(attribution(b.fills,D('10.5'),D('11')).values()),-6)

    def test_metrics(self):
        m=metrics(D(10000),[D(11000),D(9900)],[D(1000),D(-1100)])
        self.assertEqual(m['max_drawdown'],D('.1'))
        self.assertIsNone(m['sharpe'])
        self.assertEqual(m['win_rate'],D('.5'))

class SimulationTests(TestCase):
    def test_replay(self):
        from apps.lab import experiment
        with patch('socket.socket.connect',side_effect=AssertionError):
            a=experiment()
            self.assertEqual(a,experiment())
        self.assertEqual(len(a),6)
        for row in a:
            self.assertEqual(row['performance']['net'],sum(row['attribution'].values()))
            self.assertEqual(row['performance']['net'],row['cash']-row['initial'])
            self.assertGreater(row['performance']['closed'],0)
        self.assertNotEqual(a[0]['performance']['net'],a[-1]['performance']['net'])

    def test_bar_replay(self):
        from apps.lab import candle_example
        self.assertEqual(candle_example()['closed'],1)

    def test_unfilled_exit_is_marked(self):
        from apps.lab import samples,template
        from engine.config import parse
        from backtest.runner import run
        out=run(parse(template.read_text()),D(100000),Costs(),samples(),exit_depth=0)
        self.assertEqual(out['status'],'incomplete')
        self.assertTrue(out['open_positions'])
        self.assertNotEqual(out['equity'][-1],out['cash'])
        self.assertEqual(out['performance']['closed'],0)

    def test_gap(self):
        b=Paper(D(10000),Costs(),{'DEMO.A':100})
        b.submit(cmd(n=100),0)
        b.match(tick(1))
        b.submit(cmd('s','SELL',100,'9.8'),2)
        b.match(tick(3,'8'))
        self.assertEqual(b.positions()[0].quantity,100)
        b.pause(4)
        self.assertEqual(b.positions()[0].available,100)
        self.assertEqual(b.submit(cmd('c'),5),'rejected')

    def test_reject_bad_costs(self):
        for value in (D('NaN'),D('-1'),D('1.2')):
            with self.assertRaises(ValueError):
                Costs(participation=value)

    def test_archive(self):
        from paper.accounts import Accounts
        pool=Accounts()
        one=pool.create('a',D(10000),Costs(),{'DEMO.A':100})
        one.submit(cmd(),0)
        two=pool.fork('a','b')
        self.assertEqual(two.frozen,0)
        pool.archive('a',1)
        self.assertEqual(one.frozen,0)
        with self.assertRaises(ValueError):
            pool.fork('a','b')
        self.assertEqual(one.submit(cmd('z'),2),'rejected')

    def test_rollup_and_render(self):
        from apps.lab import experiment
        from analytics.report import render
        rows=experiment()
        for r in rows:
            e=r['execution']
            self.assertEqual(sum(e[k] for k in ('flat','commission','tax','rounding')),e['fees'])
            self.assertEqual(e['gross']-e['fees'],r['performance']['net'])
        report=render(rows)
        self.assertEqual(report.count('<summary>'),6)
        self.assertNotIn('https://',report)
