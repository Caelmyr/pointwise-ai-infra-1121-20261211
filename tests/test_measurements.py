import unittest
from tempfile import TemporaryDirectory
from pathlib import Path

from pixrelay.measurements import between, block_samples, coldest, coverage, document, filter_elapsed, manifest, merge_batches, normalize, open_document, provenance_by_block
from fixtures import batch, export_json


class TestMeasurements(unittest.TestCase):
    def setUp(self):
        self.sample=batch()

    def test_unknown_order_or_noninteger_tick(self):
        for value in (None, [1.2,5], [True,1], [100,-1], [4], [0,10**15+1]):
            with self.subTest(value=value):
                form={**self.sample,'pairs':[{'block':'01','order':'LN','ticks':value}]}
                if value is None:
                    self.assertIsNone(normalize(form)['pairs'][0]['ticks'])
                else:
                    with self.assertRaises(ValueError):
                        normalize(form)
        with self.assertRaisesRegex(ValueError,'LN or NL'):
            normalize({**self.sample,'pairs':[{'block':'01','order':'new','ticks':[1,2]}]})

    def test_coverage_distinguishes_drop_from_zero_and_conflict(self):
        rows=self.sample['pairs']
        self.sample['pairs'] += [rows[0],{'block':'tile-a','order':'LN','ticks':[0,0]},
                                 {'block':'tile-b','order':'NL','ticks':None}]
        result=coverage(self.sample)
        self.assertEqual(result['timeouts'],[{'block':'tile-b','order':'NL'}])
        self.assertEqual(result['blocks'][0]['orders'],{'LN':2,'NL':1})
        self.assertEqual(result['blocks'][0]['repeated_rows'],2)
        self.assertTrue(result['blocks'][0]['contradictory'])
        self.assertFalse(result['blocks'][1]['contradictory'])
        self.assertEqual(manifest(self.sample)['covered'],['tile-b'])
        self.assertEqual(manifest(self.sample)['conflicting'],['tile-a'])

    def test_merge_cannot_cross_restart_or_profile(self):
        left={**self.sample,'pairs':self.sample['pairs'][:1]}
        right={**self.sample,'pairs':self.sample['pairs'][1:]}
        self.assertEqual(merge_batches([left,right]),self.sample)
        self.assertEqual(len(left['pairs']),1)
        for delta in ({'profile':'hover'},{'generation':2},{'rack':'R2'},{'run':'other'}):
            with self.subTest(delta=delta):
                with self.assertRaisesRegex(ValueError,'share'):
                    merge_batches([left,{**right,**delta}])

    def test_compare_physical_block_identity(self):
        update={**batch('next',generation=2),'pairs':[self.sample['pairs'][0],{'block':'tile-d','order':'LN','ticks':[2,1]}]}
        result=between(self.sample,update)
        self.assertTrue(result['generation_changed'])
        self.assertEqual(result['kept'],[{'block':'tile-a','order':'LN'}])
        self.assertEqual(result['added'],[{'block':'tile-d','order':'LN'}])
        self.assertEqual(len(result['removed']),3)
        with self.assertRaisesRegex(ValueError,'matching'):
            between(self.sample,batch(profile='hover'))

    def test_utf8_input_and_duplicate_field(self):
        with TemporaryDirectory() as temp:
            path=Path(temp)/'batch.json'
            export_json(path,self.sample)
            self.assertEqual(open_document(path),self.sample)
            path.write_bytes(b'\xff')
            with self.assertRaises(UnicodeDecodeError):
                open_document(path)
        with self.assertRaisesRegex(ValueError,'duplicate'):
            document('{"pairs":[{"block":"01","block":"1"}]}')

    def test_sampled_range_keeps_original_pairs(self):
        self.assertEqual(coldest(self.sample,'LN',1)['samples'],[self.sample['pairs'][0]])
        self.assertEqual(coldest(self.sample,'NL',1)['examined'],2)
        actual=filter_elapsed(self.sample,7,20)
        self.assertEqual(actual['pairs'],[self.sample['pairs'][1],self.sample['pairs'][3]])
        self.assertEqual(actual['run'],'release')
        self.assertEqual(len(self.sample['pairs']),4)
        with self.assertRaisesRegex(ValueError,'maximum'):
            filter_elapsed(self.sample,7,2)

    def test_block_scan_retains_nonsequential_labels(self):
        row={'block':'001','order':'LN','ticks':[6,5]}
        self.sample['pairs'].append(row)
        self.assertEqual(block_samples(self.sample,'001')['rows'],[row])
        found=provenance_by_block(self.sample)
        self.assertEqual(found['generation'],1)
        self.assertEqual(found['blocks'][0],{'block':'001','valid':1,'void':0,'orders':['LN']})
        with self.assertRaises(KeyError):
            block_samples(self.sample,'1')
