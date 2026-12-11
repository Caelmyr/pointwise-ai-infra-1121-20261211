from fractions import Fraction
import unittest

from pixrelay.crossover import analyze, compare_cells, comparison, contrasts, coverage_by_order, inspection, stability, timing_buckets, timing_extremes
from fixtures import batch


class TestCrossover(unittest.TestCase):
    def test_complete_normal_report_and_source_metadata(self):
        report=analyze(batch())
        self.assertEqual(report['speedup'],'5')
        self.assertTrue(report['eligible'])
        self.assertEqual(report['pairs'],4)
        self.assertEqual(report['profile'],'index')
        self.assertEqual(report['legacy']['mean'],'16')
        self.assertEqual(report['candidate']['mean'],'11')
        self.assertEqual(report['generation'],1)

    def test_variance_stays_exact_at_large_offset(self):
        high=10**15-40
        doc=batch()
        original=analyze(doc)
        for entry in doc['pairs']:
            entry['ticks']=[value+high for value in entry['ticks']]
        result=analyze(doc)
        self.assertEqual(result['speedup'],original['speedup'])
        self.assertEqual(result['legacy']['spread'],'41')
        self.assertEqual(result['candidate']['spread'],'41')
        self.assertEqual(result['legacy']['mean'],str(high+16))

    def test_empty_and_timeout_are_not_imputed(self):
        sample={**batch(),'pairs':[{'block':'tile-a','order':'NL','ticks':None}]}
        result=analyze(sample)
        self.assertFalse(result['eligible'])
        self.assertEqual(result['pairs'],0)
        self.assertIsNone(result['legacy']['mean'])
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

    def test_leave_one_block_report_does_not_drop_rows_in_other_block(self):
        sample=batch()
        sample['pairs'].append({'block':'new','order':'NL','ticks':[20,0]})
        result=stability(sample)
        self.assertEqual(result['full'],'0')
        values={row['block']:row for row in result['rows']}
        self.assertEqual(Fraction(values['new']['estimate']),5)
        self.assertEqual(values['new']['other_pairs'],4)
        self.assertEqual(values['tile-a']['estimate'],'-10/3')
