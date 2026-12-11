"""Validate the small source raster and portable gray output."""
from hashlib import sha256

from pixrelay.measurements import integer

ENGINES=('legacy','candidate')
COMPRESSION='pgm'


def pixels(values):
    if not isinstance(values,list) or len(values)!=4:
        raise ValueError('a source tile needs four row-major samples')
    return [integer(value,0,255,'pixel') for value in values]


def engine_name(engine):
    if engine not in ENGINES:
        raise ValueError('unknown thumbnail decoder')
    return engine


def digest(data):
    return sha256(data.encode('ascii')).hexdigest()
