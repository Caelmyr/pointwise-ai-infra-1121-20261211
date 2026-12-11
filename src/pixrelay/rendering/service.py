"""Read back generated files independently from the dispatch result."""
from .contracts import ENGINES, digest
from .image import contrast, thumbnail, unpack


def compare(source):
    old,new=(thumbnail(source,name) for name in ENGINES)
    original=unpack(old)
    candidate=unpack(new)
    return {'legacy':old,'candidate':new,'contrast':contrast(source),
            'different':old['digest']!=new['digest'],'sample_change':candidate-original}


def review(artifact):
    if not isinstance(artifact,dict):
        raise ValueError('missing thumbnail receipt')
    identity={}
    for name in ('job','engine','profile','generation','cost','evidence'):
        if name not in artifact:
            raise ValueError(f'receipt missing {name}')
        identity[name]=artifact[name]
    if identity['engine'] not in ENGINES or type(identity['generation']) is not int or identity['generation']<1:
        raise ValueError('receipt has an invalid renderer generation')
    if type(identity['cost']) is not int or identity['cost']<=0:
        raise ValueError('receipt has invalid charged CPU')
    image=artifact['image']
    sample=unpack(image)
    return {**identity,'sample':sample,'digest':image['digest'],'bytes':len(image['content'].encode('ascii'))}


def pgm(data):
    if not isinstance(data,str) or not data.isascii():
        raise ValueError('portable grayscale must be ASCII')
    suffix=data.split()
    if len(suffix)!=5:
        raise ValueError('portable graymap is missing its sample')
    image={'encoding':'pgm','content':data,'sample':int(suffix[-1]),'digest':digest(data)}
    return {'sample':unpack(image),'digest':image['digest']}


def contact_sheet(artifacts):
    if not artifacts:
        raise ValueError('contact sheet requires delivered thumbnails')
    layout=[]
    summary=[]
    for entry in artifacts:
        details=review(entry)
        layout.append(str(details['sample']))
        summary.append({'job':details['job'],'engine':details['engine'],'generation':details['generation']})
    raw=f'P2\n{len(layout)} 1\n255\n'+ ' '.join(layout)+'\n'
    return {'encoding':'pgm','digest':digest(raw),'content':raw,'columns':summary}


def decode_sheet(image):
    """Check a saved single-row contact sheet without using its request manifest."""
    if not isinstance(image,dict) or image.get('encoding')!='pgm':
        raise ValueError('expected portable grayscale contact sheet')
    data=image.get('content')
    if not isinstance(data,str) or not data.isascii() or len(data)>100000:
        raise ValueError('bad portable sheet content')
    parts=data.split()
    if len(parts)<5 or parts[0]!='P2' or parts[2:4]!=['1','255']:
        raise ValueError('expected one row of grayscale samples')
    width=int(parts[1])
    if len(parts[1])>6:
        raise ValueError('invalid contact sheet width')
    values=[int(value) for value in parts[4:]]
    if width!=len(values) or any(not 0<=gray<=255 for gray in values):
        raise ValueError('invalid sheet width or tone')
    if digest(data)!=image.get('digest'):
        raise ValueError('contact sheet checksum failed')
    return {'width':width,'samples':values,'darkest':min(values),'brightest':max(values)}


def difference_sheet(left,right):
    first=decode_sheet(left)
    second=decode_sheet(right)
    if first['width']!=second['width']:
        raise ValueError('contact sheet comparisons require equal widths')
    changes=[]
    total=0
    for index,(before,after) in enumerate(zip(first['samples'],second['samples'],strict=True),1):
        if before!=after:
            gap=after-before
            total+=abs(gap)
            changes.append({'column':index,'from':before,'to':after,'delta':gap})
    return {'width':first['width'],'changed':changes,'absolute_difference':total}


def render_ranges(items):
    """Describe the visual impact of changing a selection of source tiles."""
    if not isinstance(items,list) or not 1<=len(items)<=128:
        raise ValueError('provide 1 to 128 source tiles')
    result=[]
    for position,raw in enumerate(items,1):
        changed=compare(raw)
        result.append({'tile':position,'legacy':changed['legacy']['sample'],'candidate':changed['candidate']['sample'],
                       'delta':changed['sample_change'],'source_span':changed['contrast']['span']})
    same=sum(row['delta']==0 for row in result)
    return {'tiles':result,'unchanged':same,'greatest_shift':max(abs(row['delta']) for row in result)}


def read_receipts(artifacts):
    if not isinstance(artifacts,list) or not 1<=len(artifacts)<=1000:
        raise ValueError('provide 1 to 1000 thumbnail receipts')
    statistics={}
    for item in artifacts:
        result=review(item)
        group=statistics.setdefault(result['engine'],{'count':0,'charged':0,'samples':[]})
        group['count']+=1
        group['charged']+=result['cost']
        group['samples'].append(result['sample'])
    return statistics


def tone_bands(images, cuts):
    """Count completed samples by customer-supplied gray tone boundaries."""
    if not isinstance(cuts,list) or any(type(x) is not int or not 1<=x<=255 for x in cuts):
        raise ValueError('tone boundaries must be integers from 1 to 255')
    if cuts!=sorted(set(cuts)):
        raise ValueError('tone boundaries must be strictly increasing')
    from bisect import bisect_right

    counters=[0]*(len(cuts)+1)
    for image in images:
        counters[bisect_right(cuts,unpack(image))]+=1
    bounds=[0,*cuts,256]
    return {'ranges':[{'from':first,'through':last-1,'count':count}
                      for first,last,count in zip(bounds,bounds[1:],counters)]}


def checked_sheet(artifacts):
    view=contact_sheet(artifacts)
    report=decode_sheet(view)
    image_columns=view['columns']
    return {'sheet':view,'preview':report,'generations':sorted({col['generation'] for col in image_columns})}
