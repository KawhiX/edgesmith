import unittest
from build import D, stats, realized_pnl

class LedgerRules(unittest.TestCase):
    def setUp(self):
        self.d = dict(initial=50000, start='2026-01-05 15:30', reviews=[], trades=[])

    def fill(self, side, qty, price, fee):
        when = '2026-01-05 15:50' if side == '买' else '2026-01-06 09:40'
        self.d['trades'].append(dict(code='00001', time=when, side=side,
                                     price=price, fee=fee, qty=qty))

    def test_partial_sale(self):
        self.fill('买', 200, 100, 10)
        self.fill('卖', 100, 103, 10)
        s = stats(self.d)
        self.assertEqual(realized_pnl(s[1], s[2]), D('285'))
        self.assertEqual((s[2], s[7]), ([], 0))
        self.fill('卖', 100, 99, 10)
        s = stats(self.d)
        self.assertEqual(realized_pnl(s[1], s[2]), D('170'))
        self.assertEqual(s[7], 1)

    def test_A5_cost_once(self):
        self.fill('买', 100, 100, 30)
        self.fill('卖', 100, '100.50', 30)
        cash, pos, closed = stats(self.d)[:3]
        self.assertEqual(realized_pnl(pos, closed), D('-10'))
        self.assertEqual(cash, D('49990'))

    def test_invalid_snapshot(self):
        self.d['snapshot'] = dict(time='2026-01-05 15:35', cash=50000, value=0, equity=50001)
        with self.assertRaises(ValueError):
            stats(self.d)

    def test_provisional_buy(self):
        self.d['trades'].append(dict(code='00001', observed='2026-01-05 15:50',
                                     side='买', qty=100, total_cost='10010.50'))
        s = stats(self.d)
        self.assertEqual(s[0], D('39989.50'))
        self.assertEqual(realized_pnl(s[1], s[2]), 0)

    def test_snapshot_exit(self):
        self.fill('买', 100, 100, 10)
        self.d['trades'].append(dict(code='00001', observed='2026-01-06 10:15',
                                     side='卖', qty=100, net_proceeds='9999.50'))
        s = stats(self.d)
        self.assertEqual(s[:3], (D('49989.50'), {}, [D('-10.50')]))
        self.assertFalse(s[-1])
