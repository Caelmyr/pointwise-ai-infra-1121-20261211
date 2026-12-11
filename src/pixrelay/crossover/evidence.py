"""Block-level decoder evidence.

The metering bench organizes replay rows by source image (``block``).  A block
is only informative when both cold-cache directions (L->N and N->L) were
counted, each with a single effective value.  The second decode of every pair
enjoys the same decoder-independent cache bonus, so the decoder comparison is
performed inside one block rather than across pooled decoder columns.

For an L->N row ``[a, b]`` and an N->L row ``[d, e]`` of the same image::

    a = L cold          b = N hot = N - c
    d = N cold          e = L hot = L - c

so the shared cache bonus is ``d - b == a - e`` and the decoder difference is
``L - N = mean(a - b, e - d)``.  Input difficulty and the shared counting
origin affect both decoders equally and never enter the block's net saving.

Evidence rules applied here:

* identical re-sends of the same direction collapse to one effective row;
* two different effective counts for the same block/direction cannot be
  reconciled, so the whole block is isolated as conflicting;
* null counts, missing directions, duplicates, arrival order and changes that
  only touch the cached second position never make evidence stronger.
"""
from collections import OrderedDict
from fractions import Fraction

from pixrelay.measurements import normalize

from .summaries import summarize

MIN_BLOCKS = 2


def block_evidence(batch):
    """Group normalized replay rows into per-block directional evidence."""
    data = normalize(batch)
    grouped = OrderedDict()
    for pair in data['pairs']:
        block = grouped.setdefault(pair['block'], {
            'block': pair['block'],
            'LN': [], 'NL': [],
            'void': {'LN': 0, 'NL': 0},
            'resends': 0,
        })
        if pair['ticks'] is None:
            block['void'][pair['order']] += 1
            continue
        ticks = tuple(pair['ticks'])
        if ticks in block[pair['order']]:
            # Same direction, same effective count: a plain re-send that
            # deduplicates instead of adding evidence.
            block['resends'] += 1
            continue
        block[pair['order']].append(ticks)

    rows = []
    for block in grouped.values():
        effective = {order: tuple(sorted(values)) for order, values in
                     (('LN', block['LN']), ('NL', block['NL']))}
        contradictory = any(len(values) > 1 for values in effective.values())
        missing = {order: len(values) == 0 for order, values in effective.items()}
        entry = {
            'block': block['block'],
            'resends': block['resends'],
            'void_counts': dict(block['void']),
            'effective': {order: [list(value) for value in values]
                          for order, values in effective.items()},
            'contradictory': contradictory,
            'missing_directions': sorted(order for order, absent in missing.items() if absent),
            'complete': False,
            'legacy_ticks': None,
            'candidate_ticks': None,
            'direction_saving': {'LN': None, 'NL': None},
            'cache_bonus': {'LN': None, 'NL': None},
            'net_saving': None,
        }
        if not contradictory and not any(missing.values()):
            a, b = effective['LN'][0]
            d, e = effective['NL'][0]
            saving_ln = a - b
            saving_nl = e - d
            entry.update({
                'complete': True,
                'legacy_ticks': {'LN': a, 'NL': e},
                'candidate_ticks': {'LN': b, 'NL': d},
                'direction_saving': {'LN': saving_ln, 'NL': saving_nl},
                'cache_bonus': {'LN': d - b, 'NL': a - e},
                # Each order contrasts the same two decoders on the same
                # image; averaging them removes the second-position bonus.
                'net_saving': Fraction(saving_ln + saving_nl, 2),
            })
        rows.append(entry)
    # Arrival order must not change the recomputed evidence.
    rows.sort(key=lambda row: row['block'])
    return {'run': data['run'], 'rack': data['rack'], 'generation': data['generation'],
            'profile': data['profile'], 'blocks': rows}


def _fraction_text(value):
    return None if value is None else str(value)


def evaluate(batch):
    """Verdict for one host generation and output profile."""
    evidence = block_evidence(batch)
    complete = [row for row in evidence['blocks'] if row['complete']]
    conflicts = [row['block'] for row in evidence['blocks'] if row['contradictory']]
    incomplete = [row['block'] for row in evidence['blocks']
                  if not row['complete'] and not row['contradictory']]
    savings = {row['block']: row['net_saving'] for row in complete}
    supported = sorted(block for block, saving in savings.items() if saving > 0)
    unsupported = sorted(block for block, saving in savings.items() if saving <= 0)
    net = Fraction(sum(savings.values()), len(savings)) if savings else None

    reasons = []
    if len(complete) < MIN_BLOCKS:
        reasons.append({'code': 'not_enough_complete_blocks',
                        'complete': len(complete), 'required': MIN_BLOCKS,
                        'detail': f'at least {MIN_BLOCKS} valid complete blocks are required'})
    if unsupported:
        reasons.append({'code': 'block_without_candidate_saving', 'blocks': unsupported,
                        'detail': 'every complete block must show a positive candidate saving'})

    blocks = []
    for row in evidence['blocks']:
        blocks.append({
            'block': row['block'],
            'status': ('conflicting' if row['contradictory'] else
                       'complete' if row['complete'] else 'incomplete'),
            'resends': row['resends'],
            'void_counts': row['void_counts'],
            'legacy_ticks': row['legacy_ticks'],
            'candidate_ticks': row['candidate_ticks'],
            'direction_saving': row['direction_saving'],
            'cache_bonus': row['cache_bonus'],
            'net_saving': _fraction_text(row['net_saving']),
        })
    eligible = not reasons
    cold_legacy=[row['legacy_ticks']['LN'] for row in complete]
    cold_candidate=[row['candidate_ticks']['NL'] for row in complete]
    return {
        'run': evidence['run'], 'rack': evidence['rack'],
        'generation': evidence['generation'], 'profile': evidence['profile'],
        'eligible': eligible,
        'speedup': _fraction_text(net),
        'net_saving': _fraction_text(net),
        # Dashboard means use only complete blocks' cold-cache costs, so
        # one-sided resends can no longer move the decoder average.
        'legacy': summarize(cold_legacy),
        'candidate': summarize(cold_candidate),
        'complete_blocks': len(complete),
        'required_blocks': MIN_BLOCKS,
        'supported_blocks': supported,
        'excluded_blocks': {'conflicting': conflicts, 'incomplete': incomplete},
        'pairs': sum(1 for row in evidence['blocks'] for value in row['effective'].values()
                     for _ in value),
        'blocks': blocks,
        'ineligible_reasons': reasons,
    }
