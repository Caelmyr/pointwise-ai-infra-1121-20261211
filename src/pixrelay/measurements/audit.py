"""Failure and duplicate telemetry for replay batches."""
from collections import Counter, defaultdict

from .decode import normalize


def coverage(batch):
    batch=normalize(batch)
    seen=defaultdict(lambda: {'LN':set(),'NL':set()})
    counts=Counter()
    failures=[]
    for pair in batch['pairs']:
        block=pair['block']
        orders=seen[block]
        counts[(block,pair['order'])]+=1
        if pair['ticks'] is None:
            failures.append({'block':block,'order':pair['order']})
        else:
            orders[pair['order']].add(tuple(pair['ticks']))
    rows=[]
    for block,orders in sorted(seen.items()):
        rows.append({'block':block,'orders':{order:len(values) for order,values in orders.items()},
                     'repeated_rows':sum(max(0,counts[(block,order)]-1) for order in orders),
                     'contradictory':any(len(values)>1 for values in orders.values())})
    return {'run':batch['run'],'pairs':len(batch['pairs']),'blocks':rows,'timeouts':failures}


def between(left,right):
    before=normalize(left)
    after=normalize(right)
    if (before['rack'],before['profile'])!=(after['rack'],after['profile']):
        raise ValueError('compare attempts with matching rack and output profile')
    def rows(batch):
        return {(p['block'],p['order']) for p in batch['pairs'] if p['ticks'] is not None}
    first,second=rows(before),rows(after)
    def listing(points):
        return [{'block':block,'order':order} for block,order in sorted(points)]
    return {'from':before['run'],'to':after['run'],'generation_changed':before['generation']!=after['generation'],
            'kept':listing(first&second),'added':listing(second-first),'removed':listing(first-second)}


def block_samples(batch, block):
    value=normalize(batch)
    rows=[row for row in value['pairs'] if row['block']==block]
    if not rows:
        raise KeyError(block)
    return {'run':value['run'],'block':block,'rows':rows,'valid':sum(row['ticks'] is not None for row in rows)}


def manifest(batch):
    record=normalize(batch)
    block_stats=coverage(record)
    blocks=block_stats['blocks']
    profile=record['profile']
    return {'run':record['run'],'rack':record['rack'],'generation':record['generation'],'profile':profile,
            'covered':[b['block'] for b in blocks if all(b['orders'].values()) and not b['contradictory']],
            'incomplete':[b['block'] for b in blocks if not all(b['orders'].values())],
            'conflicting':[b['block'] for b in blocks if b['contradictory']],
            'timeout_count':len(block_stats['timeouts'])}


def coldest(batch, order, count):
    from .contracts import ORDERS, integer

    record=normalize(batch)
    if order not in ORDERS:
        raise ValueError('choose a bench order')
    limit=integer(count,1,100,'sample limit')
    samples=[row for row in record['pairs'] if row['order']==order and row['ticks'] is not None]
    rows=sorted(samples,key=lambda entry:(entry['ticks'][0],entry['block'],entry['ticks'][1]))[:limit]
    return {'order':order,'examined':len(samples),'samples':rows}


def provenance_by_block(batch):
    """Read the stable run coordinates with timing rows for export to the bench."""
    data=normalize(batch)
    grouped={}
    for entry in data['pairs']:
        block=entry['block']
        notes=grouped.setdefault(block,{'valid':0,'void':0,'orders':[]})
        notes['void' if entry['ticks'] is None else 'valid']+=1
        if entry['order'] not in notes['orders']:
            notes['orders'].append(entry['order'])
    return {'run':data['run'],'rack':data['rack'],'generation':data['generation'],'profile':data['profile'],
            'blocks':[{'block':block,**grouped[block]} for block in sorted(grouped)]}
