"""Export immutable PGM receipts and audit their already charged work."""
import json
from pathlib import Path

from pixrelay.rendering import pgm, review
from .files import access, atomic_text


def save_image(db, filename, receipt):
    overview=review(receipt)
    target=Path(filename)
    source=Path(db)
    if target.resolve() in (source.resolve(),source.with_suffix(source.suffix+'.lock').resolve()):
        raise ValueError('image export cannot overwrite the relay journal')
    atomic_text(target,receipt['image']['content'])
    return {'path':str(target),**overview}


def verify_image(filename):
    with Path(filename).open('rb') as handle:
        raw=handle.read(41)
    if len(raw)>40:
        raise ValueError('thumbnail file exceeds extent')
    return pgm(raw.decode('ascii'))


def reconcile(path, name):
    with access(path) as state:
        window=state['windows'][name]
        receipts=window['done']
        billed=sum(value['cost'] for value in receipts.values())
        times={}
        for value in receipts.values():
            tag=str(value['generation'])
            group=times.setdefault(tag,{'spent':0,'items':[]})
            group['spent']+=value['cost']
            group['items'].append(value['job'])
        available=window['budget']
        return {'window':name,'issued':len(receipts),'available':available,'billed':billed,
                'balanced':window['initial']==billed+available,'generations':times}


def snapshot(path, name, target):
    if Path(target).resolve() in (Path(path).resolve(),Path(str(path)+'.lock').resolve()):
        raise ValueError('snapshot must use a separate file')
    with access(path) as state:
        keys=state['windows'][name]
        releases=[review(value) for value in keys['done'].values()]
        body={'rack':keys['rack'],'generation':keys['generation'],'receipts':releases,'available':keys['budget']}
    atomic_text(target,json.dumps(body,sort_keys=True,indent=2)+'\n')
    return {'path':str(target),'receipts':len(releases),'generation':body['generation']}


def release_lookup(path,name,profile):
    with access(path) as state:
        window=state['windows'][name]
        rendered=[review(value) for value in window['done'].values() if value['profile']==profile]
    return {'window':name,'profile':profile,'spent':sum(value['cost'] for value in rendered),
            'outputs':rendered,'digests':sorted({value['digest'] for value in rendered})}


def restore_preview(path,name):
    """Read the current restart plan and classify jobs by the state of their outputs."""
    with access(path) as state:
        window=state['windows'][name]
        generation=window['generation']
        result={'completed':[],'unissued':[],'from_older_generation':[]}
        for job,item in window['jobs'].items():
            if job in window['done']:
                result['completed'].append(job)
            else:
                result['unissued'].append(job)
                if item['generation']!=generation:
                    result['from_older_generation'].append(job)
    return {'window':name,'generation':generation,**result}
