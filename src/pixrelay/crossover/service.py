"""Inspection views separate observed run orders from the dashboard verdict."""
from fractions import Fraction

from pixrelay.measurements import coverage, normalize

from .evidence import block_evidence
from .infer import analyze
from .summaries import positions, summarize


def inspection(body):
    batch=normalize(body)
    return {'report':analyze(batch),'timings':positions(batch['pairs']),'coverage':coverage(batch)}


def contrasts(body):
    batch=normalize(body)
    cells={}
    for row in block_evidence(batch)['blocks']:
        cross={}
        for order,value in row['direction_saving'].items():
            if value is not None:
                cross[order]=[value]
        if cross:
            cells[row['block']]=cross
    rows=[{'block':block,'lane_differences':{order:cross[order] for order in sorted(cross)}}
          for block,cross in sorted(cells.items())]
    return {'run':batch['run'],'differences':rows}


def comparison(left,right):
    first=analyze(left)
    second=analyze(right)
    if first['profile']!=second['profile']:
        raise ValueError('summaries must compare the same thumbnail profile')
    base=Fraction(first['net_saving']) if first['net_saving'] is not None else Fraction()
    updated=Fraction(second['net_saving']) if second['net_saving'] is not None else Fraction()
    gap=updated-base
    return {'before':first['run'],'after':second['run'],'verdict_changed':first['eligible']!=second['eligible'],
            'saving_change':str(gap),'pair_count_change':second['pairs']-first['pairs']}


def inventory(state, rack=None):
    evidence=[]
    for key,record in sorted(state['trials'].items()):
        report=record['report']
        if rack is not None and rack!=report['rack']:
            continue
        evidence.append({'run':key,'rack':report['rack'],'generation':report['generation'],
                         'profile':report['profile'],'eligible':report['eligible'],
                         'speedup':report['speedup'],'net_saving':report['net_saving']})
    return {'trials':evidence}


def timing_extremes(body):
    batch=normalize(body)
    cold=[]
    hot=[]
    for pair in batch['pairs']:
        if pair['ticks'] is not None:
            first,second=pair['ticks']
            cold.append(first)
            hot.append(second)
    return {'first':summarize(cold),'second':summarize(hot),'valid':len(cold),'total':len(batch['pairs'])}


def rank_tests(state, rack, profile):
    """Chronicle measurable comparisons on the same host generation."""
    values=inventory(state,rack)['trials']
    ranks={}
    for row in values:
        if row['profile']!=profile:
            continue
        ranks.setdefault(row['generation'],[]).append(row)
    result=[]
    for generation, rows in sorted(ranks.items()):
        def rank_key(row):
            value=Fraction(row['net_saving']) if row['net_saving'] is not None else Fraction()
            return (-value,row['run'])
        ordered=sorted(rows,key=rank_key)
        result.append({'generation':generation,'trials':ordered,
                       'positive':sum(Fraction(row['net_saving'])>0 for row in rows
                                      if row['net_saving'] is not None)})
    return {'rack':rack,'profile':profile,'history':result}


def stability(body):
    """Leave-one-block influence on the block-level mean net saving."""
    evidence=block_evidence(body)
    complete=[row for row in evidence['blocks'] if row['complete']]
    total=sum((row['net_saving'] for row in complete),Fraction())
    count=len(complete)
    rows=[]
    for row in evidence['blocks']:
        if not row['complete']:
            rows.append({'block':row['block'],'other_blocks':count,'estimate':None})
            continue
        remainder=count-1
        guess=Fraction(total-row['net_saving'],remainder) if remainder else None
        rows.append({'block':row['block'],'other_blocks':remainder,
                     'estimate':str(guess) if guess is not None else None})
    return {'run':evidence['run'],'rows':rows,
            'full':str(Fraction(total,count)) if count else None}


def timing_buckets(body,step):
    from pixrelay.measurements import integer

    size=integer(step,1,10**15,'timing bucket width')
    batch=normalize(body)
    buckets={'legacy':{},'candidate':{}}
    for pair in batch['pairs']:
        if pair['ticks'] is None:
            continue
        old,new=pair['ticks'] if pair['order']=='LN' else pair['ticks'][::-1]
        for lane,ticks in (('legacy',old),('candidate',new)):
            region=ticks//size*size
            hist=buckets[lane]
            hist[region]=hist.get(region,0)+1
    return {'run':batch['run'],'width':size,'bins':{lane:[{'from':k,'count':v} for k,v in sorted(hist.items())]
                                                   for lane,hist in buckets.items()}}


def compare_cells(body,block):
    """List the decoder deltas observed in both run orders of one image."""
    from pixrelay.measurements import block_samples

    source=block_samples(body,block)
    buckets={'LN':[],'NL':[]}
    for row in source['rows']:
        if row['ticks'] is None:
            continue
        first,second=row['ticks']
        value=first-second if row['order']=='LN' else second-first
        buckets[row['order']].append(value)
    return {'run':source['run'],'block':block,'observed':{key:summarize(values) for key,values in buckets.items()}}


def coverage_by_order(body):
    report=coverage(body)
    categories={order:{'observed':0,'timed_out':0,'conflicts':0} for order in ('LN','NL')}
    for entry in report['blocks']:
        for order,count in entry['orders'].items():
            categories[order]['observed']+=bool(count)
            categories[order]['conflicts']+=count>1
    for item in report['timeouts']:
        categories[item['order']]['timed_out']+=1
    return {'run':report['run'],'orders':categories}
