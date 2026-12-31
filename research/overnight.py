"""R1: offline only. Inputs are complete, contiguous trading minutes for one session."""
from dataclasses import dataclass
from decimal import Decimal

@dataclass(frozen=True)
class Minute:
    end: int
    close: Decimal
    high: Decimal
    volume: int
    turnover: Decimal
    received: int

@dataclass(frozen=True)
class Result:
    passed: bool
    reasons: tuple[str,...]

def screen(previous, bars, as_of):
    visible=[b for b in bars if b.end<=b.received<=as_of]
    if (len(visible)<30 or visible[-1].end!=as_of or previous<=0
            or any(y.end-x.end!=60 for x,y in zip(visible[-30:],visible[-29:]))
            or any(x.end>=y.end for x,y in zip(visible,visible[1:]))
            or any(not 0<b.close<=b.high or b.volume<0 or b.turnover<0 for b in visible)):
        return Result(False,('数据不完整或无效',))
    total=sum(b.volume for b in visible)
    if not total:
        return Result(False,('成交量为零',))
    last=visible[-1].close
    failures=[]
    if not Decimal('1.03')*previous<=last<=Decimal('1.06')*previous:
        failures.append('涨幅超出区间')
    if last*total<=sum(b.turnover for b in visible):
        failures.append('未超过成交均价')
    if last<max(b.high for b in visible)*Decimal('.99'):
        failures.append('距日高超过1%')
    if (last<visible[-16].close and
            sum(b.volume for b in visible[-15:])>sum(b.volume for b in visible[-30:-15])):
        failures.append('近15分钟放量下跌')
    return Result(not failures,tuple(failures))
