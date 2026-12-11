"""Exercise output delivery, diagnostics throughput and trace replay."""
from fractions import Fraction
from math import ceil
from random import Random
from time import perf_counter
import tracemalloc

from pixrelay.crossover import analyze
from pixrelay.journal import access
from pixrelay.measurements import coverage
from pixrelay.queueing import operate

from .inputs import settings, source


def demo(path, options):
    width,_,seed=settings(options)
    batch=source(width,seed)
    name='window-'+batch['run']
    with access(path) as state:
        if name in state['windows']:
            return {'existing':True,'done':operate(state,'artifact',{'window':name,'job':'one'})}
        report=operate(state,'diagnose',batch)
        operate(state,'start',{'window':name,'rack':batch['rack'],'budget':9})
        operate(state,'enqueue',{'window':name,'job':'one','profile':batch['profile'],'pixels':[40,65,80,111]})
        image=operate(state,'deliver',{'window':name,'job':'one'})
        return {'existing':False,'report':report,'done':image,'window':name}


def bench(options):
    width,count,seed=settings(options)
    inputs=[source(width,seed+i) for i in range(count)]
    observations=[]
    tracemalloc.start()
    start=perf_counter()
    try:
        for doc in inputs:
            mark=perf_counter()
            analyze(doc)
            observations.append(perf_counter()-mark)
        peak=tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    elapsed=perf_counter()-start
    return {'blocks':width,'runs':count,'seconds':elapsed,'pairs_per_second':2*width*count/elapsed,
            'p95_ms':1000*sorted(observations)[ceil(count*.95)-1],'peak_bytes':peak}


def replay(options):
    width,count,seed=settings(options)
    items=[]
    for number in range(count):
        standard=source(width,seed+number)
        partial=source(width,seed+number,imbalance=True)
        before=analyze(standard)
        after=analyze(partial)
        records=coverage(partial)
        drops=sum(not all(item['orders'].values()) for item in records['blocks'])
        # One-sided timeout blocks are isolated: they cannot change the
        # block-level verdict computed from the still-complete blocks.
        items.append({'run':before['run'],'complete_saving':before['speedup'],
                      'partial_saving':after['speedup'],
                      'partial_blocks':drops,'excluded_blocks':after['excluded_blocks']['incomplete'],
                      'changed':before['eligible']!=after['eligible']})
    return {'seed':seed,'experiment_count':count,'affected':sum(item['changed'] for item in items),'runs':items}


def reordering(options):
    width,count,seed=settings(options)
    random=Random(seed)
    samples=[]
    for number in range(count):
        batch=source(width,seed+number)
        shuffled=batch['pairs'][:]
        random.shuffle(shuffled)
        first=analyze(batch)
        later=analyze({**batch,'pairs':shuffled})
        samples.append({'run':first['run'],'different':first!=later,'pairs':len(shuffled)})
    return {'changed':sum(item['different'] for item in samples),'samples':samples}


def sizing(options):
    width,count,seed=settings(options)
    if width>250:
        raise ValueError('benchmark needs room to double its width')
    first=bench({'blocks':width,'runs':count,'seed':seed})
    second=bench({'blocks':width*2,'runs':count,'seed':seed})
    return {'small':first,'large':second,'p95_ratio':second['p95_ms']/first['p95_ms'],
            'memory_ratio':second['peak_bytes']/first['peak_bytes']}


def path_practice(path,options):
    """Exercise both supported renderers with the same image without restarting the slot."""
    from pixrelay.journal import transact

    count,_,seed=settings(options)
    batch=source(count,seed)
    name='routing-'+batch['run']
    def call(action,**fields):
        return transact(path,action,{'window':name,**fields},operate)
    call('diagnose',**batch)
    try:
        call('status')
    except KeyError:
        call('start',rack=batch['rack'],budget=8)
    details=call('status')
    if 'normal' not in details['jobs']:
        call('enqueue',job='normal',profile=batch['profile'],pixels=[32,48,96,224])
    old=call('deliver',job='normal')
    call('adopt',evidence=batch['run'])
    if 'activated' not in details['jobs']:
        call('enqueue',job='activated',profile=batch['profile'],pixels=[32,48,96,224])
    fresh=call('deliver',job='activated')
    return {'window':name,'legacy':old,'candidate':fresh,'ledger':call('overview')}


def loss_trace(options):
    width,count,seed=settings(options)
    results=[]
    random=Random(seed)
    for index in range(count):
        original=source(width,seed+index)
        after=[]
        losses=0
        for row in original['pairs']:
            if random.randrange(6)==0:
                after.append({**row,'ticks':None})
                losses+=1
            else:
                after.append(row)
        following={**original,'pairs':after}
        diagnostics=coverage(following)
        results.append({'run':original['run'],'dropped':losses,'timeouts':len(diagnostics['timeouts']),
                        'survivors':analyze(following)['pairs'],
                        'complete':sum(not any(n!=1 for n in block['orders'].values()) for block in diagnostics['blocks'])})
    return {'blocks':width,'runs':results,'losses':sum(row['dropped'] for row in results)}


def influence(options):
    from pixrelay.crossover import stability

    width,count,seed=settings(options)
    values=[]
    for index in range(count):
        raw=source(width,seed+index,imbalance=True)
        view=stability(raw)
        ranked=[row for row in view['rows'] if row['estimate'] is not None]
        values.append({'run':view['run'],'full':view['full'],
                       'least':min(ranked,key=lambda row:Fraction(row['estimate'])),
                       'most':max(ranked,key=lambda row:Fraction(row['estimate']))})
    return {'runs':values,'blocks':width}


def cache_surface(options):
    """Replay measured pair reports after changing only the second-position bonus."""
    width,_,seed=settings(options)
    batch=source(width,seed)
    answers=[]
    for credit in (0,2,4,8,12,16):
        changed=[]
        for pair in batch['pairs']:
            cold,hot=pair['ticks']
            # A larger cached-position bonus (smaller hot cost) leaves the
            # block-level decoder difference unchanged.
            changed.append({**pair,'ticks':[cold,max(0,hot-credit)]})
        result=analyze({**batch,'pairs':changed})
        answers.append({'position_credit':credit,'eligible':result['eligible'],'estimate':result['speedup'],
                        'pairs':result['pairs']})
    # The same shift expressed as a larger hot cost is exactly invariant.
    invariant=[]
    for credit in (0,2,4,8,12,16):
        changed=[{**pair,'ticks':[pair['ticks'][0],pair['ticks'][1]+credit]} for pair in batch['pairs']]
        invariant.append(analyze({**batch,'pairs':changed})['speedup'])
    return {'run':batch['run'],'cases':answers,'invariant_estimates':invariant}
