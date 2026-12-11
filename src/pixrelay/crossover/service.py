"""Inspection views separate observed run orders from the dashboard verdict."""
from collections import defaultdict
from fractions import Fraction

from pixrelay.measurements import coverage, normalize

from .infer import analyze
from .summaries import positions, summarize


def inspection(body):
    batch=normalize(body)
    return {'report':analyze(batch),'timings':positions(batch['pairs']),'coverage':coverage(batch)}


def contrasts(body):
    batch=normalize(body)
    cells=defaultdict(dict)
    for data in batch['pairs']:
        if data['ticks'] is None:
            continue
        first,second=data['ticks']
        value=first-second if data['order']=='LN' else second-first
        cells[data['block']].setdefault(data['order'],set()).add(value)
    rows=[]
    for block,cross in sorted(cells.items()):
        rows.append({'block':block,'lane_differences':{key:sorted(value) for key,value in sorted(cross.items())}})
    return {'run':batch['run'],'differences':rows}


def comparison(left,right):
    first=analyze(left)
    second=analyze(right)
    if first['profile']!=second['profile']:
        raise ValueError('summaries must compare the same thumbnail profile')
    gap=Fraction(second['speedup'])-Fraction(first['speedup'])
    return {'before':first['run'],'after':second['run'],'verdict_changed':first['eligible']!=second['eligible'],
            'saving_change':str(gap),'pair_count_change':second['pairs']-first['pairs']}


def inventory(state, rack=None):
    evidence=[]
    for key,record in sorted(state['trials'].items()):
        report=record['report']
        if rack is not None and rack!=report['rack']:
            continue
        evidence.append({'run':key,'rack':report['rack'],'generation':report['generation'],
                         'profile':report['profile'],'eligible':report['eligible'],'speedup':report['speedup']})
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
        ordered=sorted(rows,key=lambda row:(-Fraction(row['speedup']),row['run']))
        result.append({'generation':generation,'trials':ordered,'positive':sum(Fraction(row['speedup'])>0 for row in rows)})
    return {'rack':rack,'profile':profile,'history':result}


def stability(body):
    """Observe influence of individual blocks on the existing headline metric."""
    batch=normalize(body)
    delta={}
    for pair in batch['pairs']:
        if pair['ticks'] is None:
            continue
        first,second=pair['ticks']
        difference=(first-second)*(1 if pair['order']=='LN' else -1)
        totals=delta.setdefault(pair['block'],[0,0])
        totals[0]+=difference
        totals[1]+=1
    total=sum(value[0] for value in delta.values())
    count=sum(value[1] for value in delta.values())
    rows=[]
    for block,(signed,n) in sorted(delta.items()):
        remainder=count-n
        guess=Fraction(total-signed,remainder) if remainder else None
        rows.append({'block':block,'other_pairs':remainder,'estimate':str(guess) if guess is not None else None})
    return {'run':batch['run'],'rows':rows,'full':str(Fraction(total,count)) if count else None}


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
    """List observed decoder deltas grouped by the run order of a single image."""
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
