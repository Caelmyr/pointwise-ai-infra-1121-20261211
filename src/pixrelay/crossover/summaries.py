"""Exact metering summaries that retain the identity of each run order."""
from fractions import Fraction


def summarize(values):
    if not values:
        return {'count':0,'low':None,'high':None,'mean':None,'spread':None}
    count=len(values)
    total=sum(values)
    mean=Fraction(total,count)
    variance=Fraction(sum(value**2 for value in values),count)-mean**2
    return {'count':count,'low':min(values),'high':max(values),'mean':str(mean),'spread':str(variance)}


def positions(pairs):
    groups={'LN':{'first':[],'second':[]},'NL':{'first':[],'second':[]}}
    for row in pairs:
        if row['ticks'] is None:
            continue
        first,second=row['ticks']
        group=groups[row['order']]
        group['first'].append(first)
        group['second'].append(second)
    return {order:{location:summarize(values) for location,values in part.items()} for order,part in groups.items()}


def raw_lanes(batch):
    raw={'legacy':[],'candidate':[]}
    for pair in batch['pairs']:
        if pair['ticks'] is None:
            continue
        lead,trail=pair['ticks']
        legacy,candidate=(lead,trail) if pair['order']=='LN' else (trail,lead)
        raw['legacy'].append(legacy)
        raw['candidate'].append(candidate)
    return raw
