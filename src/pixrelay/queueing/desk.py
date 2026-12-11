"""Schedule owned jobs against a CPU allowance that survives decoder restarts.

Qualification is always checked against the job's output profile, the window's
host and the *current* host generation.  Adopting a trial never rewrites an
already delivered receipt: restarted work keeps its original engine, cost and
generation, while still-queued jobs are re-decided with fresh evidence.
"""
from pixrelay.crossover import analyze, inventory, rank_tests
from pixrelay.measurements import normalize
from pixrelay.rendering import contact_sheet, pixels, thumbnail

from .contracts import COST, request
from .routing import qualified_trial
from .views import candidates, deliveries, history, ceiling, overview, pending, requirements, versions


def operate(state,action,data):
    data=request(action,data)
    if action=='diagnose':
        parsed=normalize(data)
        report=analyze(parsed)
        prior=state['trials'].get(parsed['run'])
        if prior is not None and prior['input']!=parsed:
            raise ValueError('trial identifier already belongs to a different replay')
        state['trials'][parsed['run']]={'input':parsed,'report':report}
        return report
    if action=='evidence':
        if 'run' not in data:
            raise ValueError('provide the archived trial identifier')
        return state['trials'][data['run']]
    if action=='trial-rank':
        return rank_tests(state,data['rack'],data['profile'])
    if action=='trials':
        return inventory(state,data.get('rack'))
    name=data['window']
    windows=state['windows']
    if action=='start':
        if name in windows:
            raise ValueError('window already exists')
        windows[name]={'rack':data['rack'],'generation':1,'budget':data['budget'],'initial':data['budget'],
                       'jobs':{},'done':{},'adopted':{}}
        return windows[name]
    window=windows[name]
    if action=='restart':
        window['generation']+=1
        return {'rack':window['rack'],'generation':window['generation'],'budget':window['budget']}
    if action=='adopt':
        record=state['trials'][data['evidence']]
        evidence=record['report']
        if evidence['rack']!=window['rack'] or evidence['generation']!=window['generation']:
            raise ValueError('trial cannot select a renderer on this host generation')
        if not evidence['eligible']:
            raise ValueError('trial does not qualify the candidate decoder for profile '
                             f"{evidence['profile']}: "
                             + '; '.join(reason['code'] for reason in evidence['ineligible_reasons']))
        window['adopted'][evidence['profile']]=data['evidence']
        return {'profile':evidence['profile'],'engine':'candidate','evidence':data['evidence'],
                'adopted':dict(window['adopted'])}
    if action=='status':
        return window
    if action=='versions':
        return versions(window,state['trials'])
    if action=='ceiling':
        return ceiling(window)
    if action=='deliveries':
        return deliveries(window,data.get('profile'),data.get('generation'))
    if action=='candidates':
        return candidates(window,data.get('limit',10))
    if action=='pending':
        return pending(window)
    if action=='overview':
        return overview(window,state)
    if action=='history':
        return history(window)
    if action=='requirements':
        return requirements(window,state)
    if action=='sheet':
        return contact_sheet(window['done'].values())
    job=data['job']
    if action=='enqueue':
        if job in window['jobs']:
            raise ValueError('thumbnail job already exists')
        window['jobs'][job]={'profile':data['profile'],'pixels':pixels(data['pixels']),'generation':window['generation']}
        return window['jobs'][job]
    if action=='artifact' or job in window['done']:
        return window['done'][job]
    item=window['jobs'][job]
    run=qualified_trial(state,window,item['profile'])
    reserve=bool(data.get('reserve'))
    if run is None and reserve:
        raise ValueError('no current candidate qualification for profile '
                         f"{item['profile']}; allowance retained for a candidate delivery")
    engine='candidate' if run is not None else 'legacy'
    cost=COST[engine]
    if window['budget']<cost:
        raise ValueError('CPU allowance cannot finish thumbnail')
    result={'job':job,'engine':engine,'generation':window['generation'],'profile':item['profile'],
            'evidence':run if engine=='candidate' else None,'cost':cost,
            'image':thumbnail(item['pixels'],engine)}
    window['done'][job]=result
    window['budget']-=cost
    return result
