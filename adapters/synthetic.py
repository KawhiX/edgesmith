"""Small deterministic fixtures. Deliberately exclude broker symbols."""
from decimal import Decimal
from contracts.history import Candle

class Synthetic:
    def fetch(self,spec):
        if spec.source!='synthetic' or any(not s.startswith('DEMO.') for s in spec.symbols):
            raise ValueError('演示仅支持合成标的')
        for i,(start,end) in enumerate(spec.windows):
            for j,symbol in enumerate(spec.symbols):
                price=Decimal('10.10')+Decimal('0.20')*i+Decimal('0.10')*j
                yield Candle(start,symbol,end,end+1+j,price,price+Decimal('.01'),
                             price-Decimal('.01'),price,100*(i+1))

class DemoInstruments:
    def at(self,symbol,as_of):
        from contracts.history import Instrument
        if symbol not in ('DEMO.A','DEMO.B'):
            raise ValueError('未知合成标的')
        return Instrument(symbol,'HKD',100,Decimal(10),1800000000)
