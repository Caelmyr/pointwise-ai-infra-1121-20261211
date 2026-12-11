from fractions import Fraction
import unittest

from pixrelay.crossover import analyze, block_evidence, compare_cells, comparison, contrasts, coverage_by_order, inspection, stability, timing_buckets, timing_extremes
from fixtures import batch


class TestCrossover(unittest.TestCase):
    def test_complete_block_report_and_source_metadata(self):
        report=analyze(batch())
        self.assertEqual(report['net_saving'],'5')
        self.assertEqual(report['speedup'],'5')
        self.assertTrue(report['eligible'])
        self.assertEqual(report['pairs'],4)
        self.assertEqual(report['profile'],'index')
        self.assertEqual(report['complete_blocks'],2)
        self.assertEqual(report['supported_blocks'],['tile-a','tile-b'])
        tile=report['blocks'][0]
        self.assertEqual(tile['legacy_ticks'],{'LN':15,'NL':7})
        self.assertEqual(tile['candidate_ticks'],{'LN':2,'NL':10})
        self.assertEqual(tile['direction_saving'],{'LN':13,'NL':-3})
        self.assertEqual(tile['cache_bonus'],{'LN':8,'NL':8})
        self.assertEqual(report['generation'],1)

    def test_block_evidence_is_recomputable_direction_by_direction(self):
        evidence=block_evidence(batch())
        tile=[row for row in evidence['blocks'] if row['block']=='tile-b'][0]
        # LN [25,12]: L=25, N=12+8=20 ; NL [20,17]: N=20, L=17+8=25
        self.assertEqual(tile['cache_bonus'],{'LN':8,'NL':8})
        self.assertEqual(tile['net_saving'],Fraction(5))
        self.assertEqual(tile['direction_saving'],{'LN':13,'NL':-3})

    def test_second_position_cache_change_does_not_move_the_verdict(self):
        source=batch()
        shifted={**source,'pairs':[]}
        for row in source['pairs']:
            cold,hot=row['ticks']
            shifted['pairs'].append({**row,'ticks':[cold,hot+4]})
        before=analyze(source)
        after=analyze(shifted)
        self.assertEqual(after['net_saving'],before['net_saving'])
        self.assertEqual(after['eligible'],before['eligible'])
        self.assertEqual(after['supported_blocks'],before['supported_blocks'])
        tile=after['blocks'][0]
        self.assertEqual(tile['cache_bonus'],{'LN':4,'NL':4})

    def test_variance_stays_exact_at_large_offset(self):
        high=10**15-40
        doc=batch()
        original=analyze(doc)
        for entry in doc['pairs']:
            entry['ticks']=[value+high for value in entry['ticks']]
        result=analyze(doc)
        self.assertEqual(result['net_saving'],original['net_saving'])
        tile=result['blocks'][0]
        self.assertEqual(tile['legacy_ticks'],{'LN':high+15,'NL':high+7})
        self.assertEqual(tile['candidate_ticks'],{'LN':high+2,'NL':high+10})

    def test_empty_and_timeout_are_not_imputed(self):
        sample={**batch(),'pairs':[{'block':'tile-a','order':'NL','ticks':None}]}
        result=analyze(sample)
        self.assertFalse(result['eligible'])
        self.assertEqual(result['pairs'],0)
        self.assertIsNone(result['net_saving'])
        self.assertEqual(result['ineligible_reasons'][0]['code'],'not_enough_complete_blocks')
        compare=timing_extremes(sample)
        self.assertEqual(compare['valid'],0)
        self.assertEqual(compare['total'],1)
        self.assertIsNone(compare['second']['spread'])

    def test_inspection_exposes_position_specific_opposition(self):
        source=batch()
        display=inspection(source)
        self.assertEqual(display['timings']['LN']['first']['mean'],'20')
        self.assertEqual(display['timings']['NL']['second']['mean'],'12')
        keys=contrasts(source)['differences']
        self.assertEqual(keys,[{'block':name,'lane_differences':{'LN':[13],'NL':[-3]}}
                               for name in ('tile-a','tile-b')])
        self.assertEqual(compare_cells(source,'tile-a')['observed']['NL']['mean'],'-3')

    def test_row_permutation_does_not_change_current_observations(self):
        before=batch()
        next_view={**before,'pairs':before['pairs'][::-1]}
        self.assertEqual(analyze(before),analyze(next_view))
        self.assertEqual(contrasts(before),contrasts(next_view))
        self.assertEqual(timing_buckets(before,10),timing_buckets(next_view,10))
        counts=coverage_by_order(next_view)['orders']
        self.assertEqual(counts['LN']['observed'],2)
        self.assertEqual(counts['NL']['conflicts'],0)

    def test_half_timing_bucket_keeps_exact_total(self):
        source=batch()
        bucket=timing_buckets(source,10)
        self.assertEqual(bucket['bins']['legacy'],[{'from':0,'count':1},{'from':10,'count':2},{'from':20,'count':1}])
        self.assertEqual(sum(row['count'] for row in bucket['bins']['candidate']),4)
        changed=batch('more')
        changed['pairs'][0]['ticks'][0]+=1
        self.assertEqual(comparison(source,changed)['saving_change'],'1/4')
        with self.assertRaisesRegex(ValueError,'same thumbnail'):
            comparison(source,batch(profile='hover'))

    def test_biased_one_sided_resends_cannot_reverse_block_savings(self):
        import json
        from pathlib import Path
        biased=json.loads(Path(__file__).resolve().parents[1]
                          .joinpath('examples','replay-biased.json').read_text())
        report=analyze(biased)
        self.assertTrue(report['eligible'])
        self.assertEqual(report['net_saving'],'5')
        self.assertEqual(report['supported_blocks'],['tile-a','tile-b'])
        excluded=report['excluded_blocks']
        self.assertEqual(excluded['conflicting'],[])
        self.assertEqual(len(excluded['incomplete']),12)

    def test_identical_resend_dedupes_but_conflicting_counts_isolate_block(self):
        rows=batch()['pairs']
        doc={**batch(),'pairs':rows+[
            rows[0],                                              # exact re-send of tile-a LN
            {'block':'tile-a','order':'LN','ticks':[15,3]},      # different effective count
            {'block':'tile-b','order':'LN','ticks':None},        # null never adds evidence
        ]}
        report=analyze(doc)
        by_block={row['block']:row for row in report['blocks']}
        self.assertEqual(by_block['tile-a']['status'],'conflicting')
        self.assertEqual(by_block['tile-a']['resends'],1)
        self.assertEqual(by_block['tile-b']['status'],'complete')
        self.assertEqual(by_block['tile-b']['void_counts'],{'LN':1,'NL':0})
        self.assertEqual(report['excluded_blocks']['conflicting'],['tile-a'])
        self.assertEqual(report['complete_blocks'],1)
        self.assertFalse(report['eligible'])
        self.assertEqual(report['ineligible_reasons'][0]['code'],'not_enough_complete_blocks')

    def test_leave_one_block_report_uses_block_level_mean(self):
        sample=batch()
        sample['pairs'].append({'block':'new','order':'NL','ticks':[20,7]})
        result=stability(sample)
        self.assertEqual(result['full'],'5')
        values={row['block']:row for row in result['rows']}
        self.assertIsNone(values['new']['estimate'])
        self.assertEqual(values['new']['other_blocks'],2)
        self.assertEqual(values['tile-a']['estimate'],'5')
        self.assertEqual(values['tile-b']['other_blocks'],1)

    def test_one_positive_block_is_not_enough_to_qualify(self):
        single={**batch(),'pairs':batch()['pairs'][:2]+[
            {'block':'tile-b','order':'LN','ticks':[25,12]},
            {'block':'tile-b','order':'NL','ticks':[20,20]}]}
        report=analyze(single)
        self.assertTrue(report['eligible'])
        self.assertEqual(report['supported_blocks'],['tile-a','tile-b'])
        only_one={**batch(),'pairs':batch()['pairs'][:2]}
        verdict=analyze(only_one)
        self.assertFalse(verdict['eligible'])
        self.assertEqual(verdict['complete_blocks'],1)
