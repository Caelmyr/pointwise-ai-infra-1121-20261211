from fractions import Fraction
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from pixrelay.exercise import bench, cache_surface, demo, influence, loss_trace, path_practice, replay, reordering, sizing
from pixrelay.journal import reconcile


class TestExercise(unittest.TestCase):
    def setUp(self):
        directory=TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path=Path(directory.name)/'desk.json'
        self.options={'blocks':5,'runs':4,'seed':70}

    def test_demo_writes_real_legacy_thumbnail(self):
        first=demo(self.path,self.options)
        self.assertFalse(first['existing'])
        self.assertEqual(first['done']['image']['sample'],74)
        self.assertEqual(demo(self.path,self.options),{'existing':True,'done':first['done']})
        self.assertEqual(reconcile(self.path,first['window'])['issued'],1)
        self.assertEqual(first['report']['pairs'],10)

    def test_benchmark_uses_actual_timings_and_memory(self):
        result=bench(self.options)
        self.assertEqual((result['blocks'],result['runs']),(5,4))
        self.assertAlmostEqual(result['seconds']*result['pairs_per_second'],40)
        self.assertGreater(result['p95_ms'],0)
        self.assertGreater(result['peak_bytes'],0)
        growth=sizing(self.options)
        self.assertEqual(growth['large']['blocks'],10)
        self.assertGreater(growth['p95_ratio'],0)
        self.assertGreater(growth['memory_ratio'],0)

    def test_replay_isolates_one_sided_blocks_without_reversing_verdict(self):
        result=replay(self.options)
        self.assertEqual(result,replay(self.options))
        self.assertEqual(result['seed'],70)
        self.assertEqual(result['experiment_count'],4)
        self.assertEqual(result['affected'],0)
        for row in result['runs']:
            self.assertEqual(row['partial_blocks'],5)
            self.assertEqual(len(row['excluded_blocks']),5)
            self.assertEqual(Fraction(row['partial_saving']),Fraction(row['complete_saving']))
            self.assertGreater(Fraction(row['complete_saving']),0)

    def test_shuffle_only_changes_input_order(self):
        example=reordering(self.options)
        self.assertEqual(example['changed'],0)
        self.assertEqual(len(example['samples']),4)
        self.assertEqual([item['pairs'] for item in example['samples']],[10]*4)

    def test_practice_charges_each_real_decoder_once(self):
        outcome=path_practice(self.path,self.options)
        retry=path_practice(self.path,self.options)
        self.assertEqual(outcome,retry)
        self.assertEqual(outcome['legacy']['image']['sample'],100)
        self.assertEqual(outcome['candidate']['image']['sample'],32)
        self.assertEqual(outcome['ledger']['available'],0)
        self.assertEqual(outcome['ledger']['charged'],8)

    def test_masked_timing_rows_preserve_other_pairs(self):
        drop=loss_trace(self.options)
        self.assertEqual(drop,loss_trace(self.options))
        self.assertEqual(drop['losses'],sum(row['dropped'] for row in drop['runs']))
        for row in drop['runs']:
            self.assertEqual(row['dropped'],row['timeouts'])
            self.assertEqual(row['survivors']+row['timeouts'],10)
            self.assertLessEqual(row['complete'],5)

    def test_ordered_outliers_and_position_credit(self):
        overview=influence(self.options)
        self.assertEqual(len(overview['runs']),4)
        for item in overview['runs']:
            self.assertLessEqual(Fraction(item['least']['estimate']),Fraction(item['most']['estimate']))
        observed=cache_surface(self.options)
        cases=observed['cases']
        self.assertEqual([row['position_credit'] for row in cases],[0,2,4,8,12,16])
        self.assertEqual({row['estimate'] for row in cases},{cases[0]['estimate']})
        self.assertTrue(all(row['eligible'] for row in cases))
        self.assertEqual(set(observed['invariant_estimates']),{cases[0]['estimate']})
