"""Local, synchronous read-only session. No raw SDK objects in public results."""
import time
import re
from collections import deque
from contextlib import contextmanager, closing
from contracts.observation import AccountSnapshot
from .mapping import select_account, number, position, order, quote

class GatewayError(RuntimeError):
    pass

class Limit:
    def __init__(self, size, seconds):
        self.size, self.seconds, self.times = size, seconds, deque()

    def take(self, now):
        while self.times and now - self.times[0] >= self.seconds:
            self.times.popleft()
        if len(self.times) >= self.size:
            raise GatewayError('本地请求预算已用完')
        self.times.append(now)

def call(fn, *args, **kwargs):
    try:
        result = fn(*args, **kwargs)
    except (ConnectionError, TimeoutError):
        raise ConnectionError('OpenD 连接中断') from None
    except Exception:
        raise GatewayError('OpenD 通信异常，请重新连接并对账') from None
    if result[0] != 0:
        raise GatewayError('OpenD 查询失败，请确认登录、额度和权限')
    return result[1]

def symbols(codes):
    if not codes or len(set(codes)) != len(codes) or any(not re.fullmatch(r'HK\.\d{5}', c) for c in codes):
        raise GatewayError('需要不重复的港股代码')
    return list(codes)

class Reader:
    capabilities = frozenset(('account','positions','orders','snapshot','quote_subscription'))
    def __init__(self, q, t):
        self._q, self._t = q, t
        self._budget = Limit(12, 30)
        self._market_budget = Limit(10, 30)
        self._subscribed = False
        self._id = self._select()

    def journal_name(self):
        from hashlib import sha256
        token = sha256(f'futu-hk-sim:{self._id}'.encode()).hexdigest()[:24]
        return f'paper-{token}.sqlite'

    def _select(self):
        self._budget.take(time.monotonic())
        return select_account(call(self._t.get_acc_list).to_dict('records'))

    def _rows(self, fn):
        if self._select() != self._id:
            raise GatewayError('账户已变化，停止读取')
        self._budget.take(time.monotonic())
        return call(fn, trd_env='SIMULATE',acc_id=self._id,refresh_cache=True).to_dict('records')

    def positions(self):
        return [position(r) for r in self._rows(self._t.position_list_query)]

    def orders(self):
        return [order(r) for r in self._rows(self._t.order_list_query)]

    def account(self):
        rows = self._rows(self._t.accinfo_query)
        if len(rows)!=1:
            raise GatewayError('资金记录不唯一')
        b = rows[0]
        return AccountSnapshot(number(b['total_assets']),number(b['cash']),number(b['market_val']),
                               len(self.positions()),len(self.orders()))

    def snapshot(self, codes):
        self._market_budget.take(time.monotonic())
        frame = call(self._q.get_market_snapshot,symbols(codes))
        quotes = [quote(r) for r in frame.to_dict('records')]
        if sorted(x.symbol for x in quotes)!=sorted(codes):
            raise GatewayError('行情不完整')
        return quotes

    @contextmanager
    def subscription(self, codes):
        codes = symbols(codes)
        self._market_budget.take(time.monotonic())
        if self._subscribed:
            raise GatewayError('请使用独立会话订阅')
        call(self._q.subscribe,codes,['QUOTE'],subscribe_push=False)
        self._subscribed = True
        started = time.monotonic()
        active = True
        try:
            def poll():
                if not active:
                    raise GatewayError('订阅已关闭')
                self._market_budget.take(time.monotonic())
                return [quote(r) for r in call(self._q.get_stock_quote,codes).to_dict('records')]
            yield poll
        finally:
            active = False
            # Short subscriptions are released by OpenD after disconnect.
            if time.monotonic() - started >= 61:
                call(self._q.unsubscribe,codes,['QUOTE'])
                self._subscribed = False

@contextmanager
def connect():
    import futu as f
    from futu.common.ft_logger import logger
    opts = dict(host='127.0.0.1',port=11111)
    logs = [logger.console_logger,logger.file_logger]
    # Dedicated CLI process: disconnect callbacks may run after context exit.
    for log in logs:
        log.disabled=True
    try:
        with closing(f.OpenQuoteContext(**opts)) as q:
            state = call(q.get_global_state)
            if not (state.get('qot_logined') and state.get('trd_logined')):
                raise GatewayError('OpenD 未登录')
            with closing(f.OpenSecTradeContext(filter_trdmarket=f.TrdMarket.HK,**opts)) as t:
                yield state['market_hk'],Reader(q,t)
    except (GatewayError, ConnectionError, TimeoutError):
        raise
    except Exception:
        raise GatewayError("读取失败，请核对数据格式与网关状态") from None

def pinned_session():
    """Keep identity stable across fresh connections within one audit run."""
    identity = None

    @contextmanager
    def session():
        nonlocal identity
        with connect() as (_, reader):
            if identity is None:
                identity = reader._id
            if identity != reader._id:
                raise GatewayError('重连时账户已变化')
            yield reader
    return session
