"""Current screening dashboard uses the decoder timing columns."""
from fractions import Fraction

from pixrelay.measurements import normalize

from .summaries import raw_lanes, summarize


def analyze(batch):
    batch=normalize(batch)
    observed=raw_lanes(batch)
    legacy=observed['legacy']
    candidate=observed['candidate']
    saving=Fraction(sum(legacy)-sum(candidate),len(legacy)) if legacy else Fraction()
    return {'run':batch['run'],'rack':batch['rack'],'generation':batch['generation'],'profile':batch['profile'],
            'speedup':str(saving),'eligible':bool(len(legacy)>=4 and saving>0),'pairs':len(legacy),
            'legacy':summarize(legacy),'candidate':summarize(candidate)}
