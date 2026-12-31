import json
from dataclasses import dataclass
from decimal import Decimal as D, InvalidOperation
from hashlib import sha256
from types import MappingProxyType
from typing import Mapping

@dataclass(frozen=True)
class Limits:
    max_total: D
    max_symbol: D
    max_positions: int

@dataclass(frozen=True)
class Policy:
    limits: Limits
    daily_loss: D
    drawdown: D
    max_age_seconds: int
    fee_reserve: D
    halt: bool

@dataclass(frozen=True)
class Instance:
    name: str
    plugin: str
    version: str
    limits: Limits
    parameters: Mapping[str,str]

@dataclass(frozen=True)
class Config:
    version: str
    digest: str
    account: Policy
    instances: tuple[Instance,...]

def fields(obj, keys):
    if type(obj) is not dict or set(obj)!=set(keys.split()):
        raise ValueError('配置字段缺失或多余')

def unique(pairs):
    if len(dict(pairs))!=len(pairs):
        raise ValueError('重复字段')
    return dict(pairs)

def money(v):
    try:
        if not isinstance(v,str) or not D(v).is_finite() or D(v)<0:
            raise ValueError('金额应为非负十进制字符串')
        return D(v)
    except InvalidOperation:
        raise ValueError('无效金额') from None

def ratio(v):
    x=money(v)
    if not 0<x<=1:
        raise ValueError('比例必须在 (0,1] 内')
    return x

def positive(x):
    if type(x) is not int or x<=0:
        raise ValueError('需要正整数')
    return x

def limits(obj):
    return Limits(ratio(obj['max_total']),ratio(obj['max_symbol']),positive(obj['max_positions']))

def label(x):
    if not isinstance(x,str) or not x.strip():
        raise ValueError('名称和版本不能为空')
    return x

def parse(text):
    raw=json.loads(text,object_pairs_hook=unique)
    fields(raw,'schema version mode account instances')
    if positive(raw['schema'])!=1 or raw['mode']!='preview':
        raise ValueError('只接受离线预览 v1')
    base='max_total max_symbol max_positions '
    a=raw['account']
    fields(a,base+'daily_loss drawdown max_age_seconds fee_reserve halt')
    if type(a['halt']) is not bool:
        raise ValueError('急停必须为布尔值')
    policy=Policy(limits(a),ratio(a['daily_loss']),ratio(a['drawdown']),
                  positive(a['max_age_seconds']),money(a['fee_reserve']),a['halt'])
    rows=raw['instances']
    if type(rows) is not list or not rows:
        raise ValueError('至少需要一个实例')
    result={}
    for row in rows:
        fields(row,base+'name plugin version parameters')
        name=label(row['name'])
        params=row['parameters']
        if name in result or type(params) is not dict or not all(isinstance(x,str) for x in params.values()):
            raise ValueError('实例重复或策略参数类型错误')
        result[name]=Instance(name,label(row['plugin']),label(row['version']),limits(row),
                              MappingProxyType(params))
    rows.sort(key=lambda x:x['name'])
    digest=sha256(json.dumps(raw,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    return Config(label(raw['version']),digest,policy,tuple(result[n] for n in sorted(result)))
