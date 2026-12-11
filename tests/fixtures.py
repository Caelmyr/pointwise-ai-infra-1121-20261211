from pathlib import Path
import json


def batch(run='release', generation=1, profile='index', rack='R1'):
    return {'run':run,'rack':rack,'generation':generation,'profile':profile,'pairs':[
        {'block':'tile-a','order':'LN','ticks':[15,2]},
        {'block':'tile-a','order':'NL','ticks':[10,7]},
        {'block':'tile-b','order':'LN','ticks':[25,12]},
        {'block':'tile-b','order':'NL','ticks':[20,17]}]}


def ready(desk, name='desk', stock=11):
    return desk('start',{'window':name,'rack':'R1','budget':stock})


def put(desk, job='t1', name='desk', profile='index', pixels=None):
    return desk('enqueue',{'window':name,'job':job,'profile':profile,'pixels':[32,48,96,224] if pixels is None else pixels})


def export_json(path, body):
    Path(path).write_text(json.dumps(body),encoding='utf-8')
    return str(path)
