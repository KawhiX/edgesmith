from unittest import TestCase
from unittest.mock import Mock
from decimal import Decimal as D
from tempfile import TemporaryDirectory
from pathlib import Path
from adapters.futu.client import Reader, Limit, GatewayError
from adapters.futu.mapping import order
from engine.journal import Journal
from contracts.gateway import Order

def frame(*rows):
    data = Mock()
    data.to_dict.return_value = list(rows)
    return 0, data

def account(i=7):
    return dict(acc_id=i, acc_status='ACTIVE', trd_env='SIMULATE',
                sim_acc_type='STOCK', trdmarket_auth=['HK'])

def fill(n):
    return Order('abc','HK.00001','BUY',100,n,D('10'), 'filled' if n==100 else 'partial')

class GatewayTests(TestCase):
    def test_changed_account(self):
        t = Mock()
        t.get_acc_list.side_effect = [frame(account()),frame(account(8))]
        reader = Reader(Mock(), t)
        with self.assertRaises(GatewayError):
            reader.positions()
        t.position_list_query.assert_not_called()

    def test_redaction(self):
        t = Mock()
        t.get_acc_list.return_value = frame(account())
        t.position_list_query.return_value = (-1, 'private-id')
        with self.assertRaises(GatewayError) as e:
            Reader(Mock(),t).positions()
        self.assertNotIn('private-id',str(e.exception))
        self.assertEqual(t.position_list_query.call_args.kwargs['trd_env'],'SIMULATE')

    def test_status(self):
        row = dict(code='HK.00001',order_id='abc',trd_side='BUY',qty=100,
                   dealt_qty=40,dealt_avg_price=10,order_status='FILLED_PART')
        self.assertEqual(order(row),fill(40))
        self.assertEqual(order(dict(row,order_status='NEW')).status,'unknown')

    def test_rate(self):
        limit = Limit(2,30)
        limit.take(0)
        limit.take(1)
        with self.assertRaises(GatewayError):
            limit.take(29)
        limit.take(30)

    def test_A2_A3(self):
        with TemporaryDirectory() as d:
            path = Path(d)/'test.db'
            with Journal(path) as j:
                j.reserve('x')
                self.assertEqual(j.update(fill(40)),40)
            with Journal(path) as j:
                with self.assertRaises(ValueError):
                    j.reserve('x')
                self.assertEqual(j.pending(),['x'])
                self.assertEqual(j.update(fill(40)),0)
                self.assertEqual(j.update(fill(100)),60)
                with self.assertRaises(ValueError):
                    j.update(fill(40))

    def test_commands(self):
        from adapters.futu.trading import execute
        from contracts.gateway import Instruction
        with TemporaryDirectory() as d, Journal(Path(d)/'test.db') as j:
            t = Mock()
            t.get_acc_list.return_value = frame(account())
            t.place_order.return_value = frame(dict(order_id='abc'))
            t.modify_order.return_value = frame(dict(order_id='abc'))
            def cmd(key, action, ref=''):
                return Instruction(key,action,'HK.00001',100,D('10'),ref)
            with self.assertRaises(GatewayError):
                execute(t,j,7,cmd('bad','BUY'),lambda _:False)
            t.place_order.assert_not_called()
            t.position_list_query.return_value=frame(dict(code='HK.00001',qty=100,can_sell_qty=100))
            for action in ('BUY','SELL'):
                execute(t,j,7,cmd(action,action),lambda _:True)
                self.assertEqual(t.place_order.call_args.kwargs['trd_env'],'SIMULATE')
            t.order_list_query.return_value=frame(dict(code='HK.00001',order_id='abc',trd_side='BUY',
                qty=100,dealt_qty=0,order_status='SUBMITTED'))
            for action in ('CANCEL','MODIFY'):
                execute(t,j,7,cmd(action,action,'abc'),lambda _:True)
                self.assertEqual(t.modify_order.call_args.kwargs['acc_id'],7)
            t.place_order.side_effect=TimeoutError
            with self.assertRaises(ConnectionError):
                execute(t,j,7,cmd('timeout','BUY'),lambda _:True)
            with self.assertRaises(ValueError):
                execute(t,j,7,cmd('again','BUY'),lambda _:True)
            self.assertEqual(t.place_order.call_count,3)

    def test_wrong_environment(self):
        from adapters.futu.trading import execute
        from contracts.gateway import Instruction
        t=Mock()
        for env in ('REAL',None):
            t.get_acc_list.return_value=frame(dict(account(),trd_env=env))
            with self.assertRaises(ValueError):
                execute(t,Mock(),7,Instruction('k','BUY','HK.00001',100,D(10)),lambda _:True)
        t.place_order.assert_not_called()
        t.modify_order.assert_not_called()

    def test_short_subscription(self):
        t,q = Mock(),Mock()
        t.get_acc_list.return_value=frame(account())
        q.subscribe.return_value=(0,None)
        q.get_stock_quote.return_value=frame(dict(code='HK.00001',data_date='2026-01-05',
            data_time='10:00:01',last_price=10,suspension=False))
        with Reader(q,t).subscription(['HK.00001']) as poll:
            self.assertEqual(poll()[0].updated.second,1)
        q.unsubscribe.assert_not_called()
        with self.assertRaises(GatewayError):
            poll()

    def test_reconnect(self):
        from engine.audit import reconcile
        from contracts.observation import AccountSnapshot
        from contracts.gateway import Position
        from contextlib import contextmanager
        calls=[]
        @contextmanager
        def session():
            calls.append(1)
            if len(calls)==1:
                raise ConnectionError()
            reader=Mock(spec=['account','positions','orders'])
            reader.account.return_value=AccountSnapshot(D(1000),D(0),D(1000),1,1)
            reader.positions.return_value=[Position('HK.00001',100,100)]
            reader.orders.return_value=[fill(100)]
            yield reader
        with TemporaryDirectory() as d, Journal(Path(d)/'j') as j:
            self.assertEqual(reconcile(session,j),[100])
            self.assertEqual(reconcile(session,j),[0])
            self.assertEqual(len(calls),3)
