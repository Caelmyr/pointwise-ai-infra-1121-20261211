"""Separate diagnostic and output resources from local filesystem conveniences."""
from pixrelay.queueing import READ, WRITE

GET=tuple(sorted(set(READ)|{'healthz','routes','events','reconcile','trace-window','verify-trials','release-lookup','restore-preview'}))
POST=tuple(sorted(set(WRITE)|{'inspect','contrast','timing-extremes','compare','merge-input','check-block',
                              'compare-input','compare-render','coverage-manifest','coldest','filter-elapsed',
                              'stability','timing-buckets','decode-sheet','sheet-delta','range-render','review-images','cells','order-coverage','block-provenance','tone-bands','checked-sheet'}))
LOCAL=('demo','bench','fuzz','reorder','export','verify','snapshot','sizing','practice','loss-trace','influence','cache-surface')


def routes():
    return {'GET':['/'+name for name in GET],'POST':['/'+name for name in POST]}
