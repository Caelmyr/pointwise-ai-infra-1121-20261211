"""Dispatch desk names and action validation."""
from pixrelay.measurements import fields, integer, label

READ=('status','artifact','pending','history','overview','evidence','trials','trial-rank','sheet','requirements','versions','ceiling','deliveries','candidates')
WRITE=('start','enqueue','adopt','deliver','restart','diagnose')
COST={'legacy':5,'candidate':3}


def request(action,data):
    fields(data,())
    if action not in READ+WRITE:
        raise ValueError('unknown command')
    if action in ('diagnose','trials','evidence','trial-rank'):
        return data
    label(data.get('window'),'window')
    if action=='start':
        integer(data.get('budget'),1,10**9,'work allowance')
        label(data.get('rack'),'rack')
    if action in ('enqueue','deliver','artifact'):
        label(data.get('job'),'thumbnail job')
    if action=='deliver' and 'reserve' in data and not isinstance(data['reserve'],bool):
        raise ValueError('reserve must be a boolean')
    if action=='adopt':
        label(data.get('evidence'),'trial')
    if action=='enqueue':
        label(data.get('profile'),'output profile')
    return data
