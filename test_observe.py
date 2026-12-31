import unittest
from datetime import datetime, timezone
from adapters.futu_read import select_account, read_account
from contracts.observation import age_status
from unittest.mock import Mock

OK = dict(acc_id=123, trd_env='SIMULATE', acc_status='ACTIVE',
          sim_acc_type='STOCK', trdmarket_auth=['HK'])

class ObservationTests(unittest.TestCase):
    def test_selection(self):
        self.assertEqual(select_account([dict(OK,trd_env='REAL'), OK]), 123)
        for records in ([], [OK,OK], [{}], [dict(OK,acc_id=0)], [dict(OK,trdmarket_auth=['US'])],
                        [dict(OK,sim_acc_type='OPTION')], [dict(OK,acc_status='DISABLED')]):
            with self.assertRaises(ValueError):
                select_account(records)

    def test_A7_reject_before_queries(self):
        for env in ('REAL',None):
            ctx=Mock()
            frame=Mock()
            frame.to_dict.return_value=[dict(OK,trd_env=env)]
            ctx.get_acc_list.return_value=(0,frame)
            with self.assertRaises(ValueError):
                read_account(ctx)
            self.assertEqual(len(ctx.method_calls),1)

    def test_time(self):
        now=datetime(2026,1,5,2,0,tzinfo=timezone.utc)
        for stamp,expected in [('09:59:50','近期'),('09:59:00','过期'),('10:00:01','时间异常')]:
            self.assertEqual(age_status(datetime.fromisoformat('2026-01-05T'+stamp+'+08:00'),now,30)[1],expected)

    def test_diagnostic_symbols(self):
        from apps.observe import symbols
        for values in ([], ['US.TEST'], ['HK.00001']*2, ['HK.0000'+c for c in '1234']):
            with self.assertRaises(ValueError):
                symbols(values)
        self.assertEqual(symbols(['HK.00001']), ('HK.00001',))
