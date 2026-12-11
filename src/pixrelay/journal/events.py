"""Persist the effects of work-window changes for downstream audit."""
from pixrelay.measurements import integer
from .files import access


def bookmark(window):
    if window is None:
        return None
    return {'generation':window['generation'],'available':window['budget'],
            'delivered':len(window['done']),'adopted':dict(window.get('adopted',{})),
            'count':len(window['jobs'])}


def transact(path, operation, data, apply):
    with access(path) as state:
        name=data.get('window')
        before=bookmark(state['windows'].get(name))
        trial=data.get('run')
        fresh=operation=='diagnose' and trial not in state['trials']
        result=apply(state,operation,data)
        after=bookmark(state['windows'].get(name))
        if fresh or before!=after:
            history=state['events']
            history.append({'position':len(history)+1,'window':name,'trial':trial if fresh else None,
                            'action':operation,'job':data.get('job'),'before':before,'after':after})
        return result


def scroll(path, cursor, limit):
    start=integer(cursor,0,10**9,'event cursor')
    count=integer(limit,1,1000,'page length')
    with access(path) as state:
        selected=state['events'][start:start+count]
        return {'entries':selected,'cursor':start+len(selected),'more':start+len(selected)<len(state['events'])}


def trace_window(path,name):
    with access(path) as state:
        state['windows'][name]
        marks=[row for row in state['events'] if row['window']==name]
    epochs={}
    recent=None
    for row in marks:
        state=row['after']
        gen=state['generation']
        info=epochs.setdefault(str(gen),{'first_cursor':row['position'],'delivered':0,'spent':0})
        if row['action']=='deliver':
            info['delivered']+=1
            info['spent']+=row['before']['available']-state['available']
        recent=state
    return {'window':name,'traces':epochs,'latest':recent}


def verify_trial_receipts(path, window):
    with access(path) as state:
        results=state['windows'][window]['done']
        result=[]
        for job,receipt in results.items():
            trial=state['trials'].get(receipt['evidence'])
            if trial is None and receipt['evidence'] is None:
                continue
            report=trial['report'] if trial is not None else None
            matched=bool(report and report['generation']==receipt['generation'] and report['profile']==receipt['profile'])
            result.append({'job':job,'trial':receipt['evidence'],'matched':matched})
    return {'window':window,'checked':result,'mismatched':[line['job'] for line in result if not line['matched']]}
