"""Validate representation without deciding whether a statistical block is conclusive."""
import json
from pathlib import Path

from .contracts import MAX_PAIRS, MAX_PAYLOAD, Pair, fields, integer, label


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f'duplicate field {key}')
        result[key] = value
    return result


def document(text):
    return json.loads(text, object_pairs_hook=unique)


def open_document(path):
    with Path(path).open('rb') as handle:
        packed = handle.read(MAX_PAYLOAD + 1)
    if len(packed) > MAX_PAYLOAD:
        raise ValueError('measurement document is too large')
    return document(packed.decode('utf-8'))


def normalize(body):
    fields(body, ('run','rack','generation','profile','pairs'))
    records = body['pairs']
    if not isinstance(records,list) or len(records)>MAX_PAIRS:
        raise ValueError('provide a bounded list of timing pairs')
    return {'run':label(body['run'],'run'),'rack':label(body['rack'],'rack'),
            'generation':integer(body['generation'],1,10**9,'generation'),
            'profile':label(body['profile'],'profile'),'pairs':[Pair.parse(row).document() for row in records]}


def merge_batches(batches):
    if not isinstance(batches,list) or not batches:
        raise ValueError('merge needs one or more timing documents')
    source=normalize(batches[0])
    keys=('run','rack','generation','profile')
    for value in batches[1:]:
        other=normalize(value)
        if any(source[name]!=other[name] for name in keys):
            raise ValueError('timing fragments must share run, host generation and profile')
        if len(source['pairs'])+len(other['pairs'])>MAX_PAIRS:
            raise ValueError('combined measurement exceeds maximum pair length')
        source['pairs'].extend(other['pairs'])
    return source


def filter_elapsed(batch, first, last):
    from .contracts import MAX_TICK

    data=normalize(batch)
    low=integer(first,0,MAX_TICK,'minimum elapsed')
    high=integer(last,low,MAX_TICK,'maximum elapsed')
    chosen=[]
    for pair in data['pairs']:
        if pair['ticks'] is None:
            continue
        if all(low<=value<=high for value in pair['ticks']):
            chosen.append(pair)
    return {**data,'pairs':chosen}
