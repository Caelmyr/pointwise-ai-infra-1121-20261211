"""Observable scope and capacity of an open dispatch window."""
from pixrelay.rendering import review

from .contracts import COST


def pending(window):
    rows=[]
    for name, job in window['jobs'].items():
        if name not in window['done']:
            rows.append({'job':name,'profile':job['profile'],'registered_generation':job['generation']})
    return {'pending':rows,'available':window['budget'],'generation':window['generation']}


def overview(window):
    by_profile={}
    for name,job in window['jobs'].items():
        status=by_profile.setdefault(job['profile'],{'delivered':0,'waiting':0,'charged':0})
        if name in window['done']:
            status['delivered']+=1
            status['charged']+=window['done'][name]['cost']
        else:
            status['waiting']+=1
    return {'rack':window['rack'],'generation':window['generation'],'available':window['budget'],
            'engine':window['engine'],'by_profile':by_profile,'charged':window['initial']-window['budget']}


def history(window):
    return {'generation':window['generation'],'receipts':[review(row) for row in window['done'].values()]}


def requirements(window):
    rows=pending(window)['pending']
    stock=window['budget']
    allowed={name:{'capacity':stock//cost,'can_finish_all':stock>=cost*len(rows),'uses':cost*len(rows)}
             for name,cost in COST.items()}
    return {'rack':window['rack'],'generation':window['generation'],'available':stock,
            'required':len(rows),'options':allowed,'profiles':sorted({row['profile'] for row in rows})}


def versions(window, reports):
    results=[]
    for key,entry in sorted(reports.items()):
        trial=entry['report']
        if trial['rack']!=window['rack']:
            continue
        results.append({'trial':key,'profile':trial['profile'],'generation':trial['generation'],
                        'current':trial['generation']==window['generation'],'eligible':trial['eligible'],
                        'selected':key==window['evidence']})
    return {'current_generation':window['generation'],'trials':results}


def ceiling(window):
    """List physical queue pressure and representative first jobs by output profile."""
    layout={}
    for item in pending(window)['pending']:
        profile=item['profile']
        group=layout.setdefault(profile,{'count':0,'first':item['job'],'before_restart':0})
        group['count']+=1
        group['before_restart']+=item['registered_generation']!=window['generation']
    available=window['budget']
    return {'profiles':layout,'capacity':{engine:available//units for engine,units in COST.items()},
            'generation':window['generation']}


def deliveries(window, profile, generation):
    found=[]
    for record in window['done'].values():
        if profile is not None and record['profile']!=profile:
            continue
        if generation is not None and record['generation']!=generation:
            continue
        found.append(review(record))
    return {'count':len(found),'charged':sum(item['cost'] for item in found),'receipts':found}


def candidates(window,slots):
    from pixrelay.measurements import integer

    limit=integer(slots,1,100,'preview count')
    queued=pending(window)['pending']
    picked=queued[:limit]
    totals={}
    for row in picked:
        profile=row['profile']
        totals[profile]=totals.get(profile,0)+1
    return {'next':picked,'remaining':len(queued)-len(picked),'profiles':totals,'generation':window['generation']}
