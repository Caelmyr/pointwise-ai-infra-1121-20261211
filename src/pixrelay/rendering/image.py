"""Interoperable grayscale thumbnails produced from an actual source raster."""
from .contracts import COMPRESSION, digest, engine_name, pixels


def thumbnail(source, engine):
    engine_name(engine)
    square=pixels(source)
    sample=sum(square)//4 if engine=='legacy' else square[0]
    content=f'P2\n1 1\n255\n{sample}\n'
    return {'encoding':COMPRESSION,'content':content,'digest':digest(content),'sample':sample}


def unpack(image):
    if not isinstance(image,dict) or image.get('encoding')!=COMPRESSION:
        raise ValueError('expected a portable graymap')
    content=image.get('content')
    if not isinstance(content,str) or not content.isascii() or len(content)>40:
        raise ValueError('invalid portable graymap content')
    values=content.split()
    if len(values)!=5 or values[:4]!=['P2','1','1','255']:
        raise ValueError('expected a single grayscale sample')
    sample=int(values[4])
    if not 0<=sample<=255 or type(image.get('sample')) is not int or image['sample']!=sample:
        raise ValueError('portable graymap sample does not match its advertised value')
    if digest(content)!=image.get('digest'):
        raise ValueError('portable graymap content checksum failed')
    return sample


def contrast(source):
    raster=pixels(source)
    raw=max(raster)-min(raster)
    diagonals=[abs(raster[3]-raster[0]),abs(raster[2]-raster[1])]
    return {'span':raw,'diagonals':diagonals,'corners':raster}
