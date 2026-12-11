"""The replay intake keeps physical run and input labels intact."""
from dataclasses import dataclass
import re

ORDERS = ('LN', 'NL')
MAX_TICK = 10 ** 15
MAX_PAIRS = 8192
MAX_PAYLOAD = 2 ** 20
IDENTIFIER = re.compile(r'[a-zA-Z0-9][a-zA-Z0-9._-]{0,79}\Z')


def label(value, field):
    if not isinstance(value, str) or not IDENTIFIER.fullmatch(value):
        raise ValueError(f'{field} requires a short identifier')
    return value


def integer(value, low, high, field):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f'{field} must be an integer in [{low}, {high}]')
    return value


def fields(body, names):
    if not isinstance(body, dict) or not set(names).issubset(body):
        raise ValueError('expected fields ' + ', '.join(names))
    return body


@dataclass(frozen=True, slots=True)
class Pair:
    block: str
    order: str
    ticks: tuple | None

    @classmethod
    def parse(cls, data):
        fields(data, ('block','order','ticks'))
        if data['order'] not in ORDERS:
            raise ValueError('bench order must be LN or NL')
        elapsed = data['ticks']
        if elapsed is not None:
            if not isinstance(elapsed, list) or len(elapsed) != 2:
                raise ValueError('bench pair requires both timing values or null')
            elapsed = tuple(integer(v,0,MAX_TICK,'CPU ticks') for v in elapsed)
        return cls(label(data['block'],'block'),data['order'],elapsed)

    def document(self):
        return {'block':self.block,'order':self.order,'ticks':list(self.ticks) if self.ticks is not None else None}
