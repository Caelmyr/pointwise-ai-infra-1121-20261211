from copy import deepcopy
import unittest

from pixrelay.rendering import checked_sheet, compare, contact_sheet, decode_sheet, difference_sheet, pgm, read_receipts, render_ranges, review, thumbnail, tone_bands, unpack


def used(value, engine, generation=1, name='pic'):
    return {'job':name,'engine':engine,'generation':generation,'profile':'index','cost':5 if engine=='legacy' else 3,
            'evidence':'qualification' if engine=='candidate' else None,'image':thumbnail(value,engine)}


class TestRendering(unittest.TestCase):
    def test_two_paths_yield_real_distinct_graymaps(self):
        source=[32,48,96,224]
        result=compare(source)
        self.assertTrue(result['different'])
        self.assertEqual(result['sample_change'],-68)
        self.assertEqual(result['contrast']['diagonals'],[192,48])
        self.assertEqual(unpack(result['legacy']),100)
        self.assertEqual(unpack(result['candidate']),32)
        self.assertEqual(pgm(result['candidate']['content'])['digest'],result['candidate']['digest'])

    def test_identity_for_flat_tiles(self):
        source=[64]*4
        outputs=compare(source)
        self.assertFalse(outputs['different'])
        self.assertEqual(outputs['sample_change'],0)
        self.assertEqual(outputs['contrast']['span'],0)
        self.assertEqual(outputs['legacy'],outputs['candidate'])
        self.assertEqual(outputs['legacy']['content'],'P2\n1 1\n255\n64\n')

    def test_graymap_rejects_wrong_extent_or_sample(self):
        image=thumbnail([0,4,16,128],'legacy')
        bad=deepcopy(image)
        bad['sample']=3
        with self.assertRaisesRegex(ValueError,'advertised'):
            unpack(bad)
        bad['sample']=image['sample']
        bad['digest']='changed'
        with self.assertRaisesRegex(ValueError,'checksum'):
            unpack(bad)
        with self.assertRaisesRegex(ValueError,'single'):
            pgm('P2\n2 1\n255\n55\n')

    def test_raster_rejects_out_of_range_noninteger_and_extent(self):
        for values in ([1,2,3],[1,2,3,True],[1,-1,4,0],[1,2,3,256],(1,2,3,4)):
            with self.subTest(values=values),self.assertRaises(ValueError):
                thumbnail(values,'legacy')
        with self.assertRaisesRegex(ValueError,'decoder'):
            thumbnail([0,0,0,0],'other')

    def test_contact_sheet_uses_delivered_generation_and_tone(self):
        a=used([32,48,96,224],'legacy',name='first')
        b=used([32,48,96,224],'candidate',generation=2,name='second')
        checked=checked_sheet([a,b])
        self.assertEqual(checked['generations'],[1,2])
        self.assertEqual(checked['preview']['samples'],[100,32])
        self.assertEqual(checked['preview']['brightest'],100)
        self.assertEqual(checked['sheet']['columns'][1]['job'],'second')
        other=contact_sheet([b,a])
        delta=difference_sheet(checked['sheet'],other)
        self.assertEqual(delta['absolute_difference'],136)
        self.assertEqual(delta['changed'][0]['delta'],-68)
        with self.assertRaisesRegex(ValueError,'checksum'):
            decode_sheet(dict(other,digest='changed'))

    def test_receipts_and_tone_band_counts(self):
        values=[used([0]*4,'legacy'),used([50]*4,'legacy'),used([200]*4,'candidate',2)]
        self.assertEqual(read_receipts(values)['legacy'],{'count':2,'charged':10,'samples':[0,50]})
        self.assertEqual(review(values[2])['generation'],2)
        bands=tone_bands([rec['image'] for rec in values],[50,120])['ranges']
        self.assertEqual([item['count'] for item in bands],[1,1,1])
        self.assertEqual(bands[1]['from'],50)
        with self.assertRaisesRegex(ValueError,'increasing'):
            tone_bands([values[0]['image']],[100,100])

    def test_render_range_includes_color_shift_bounds(self):
        profile=render_ranges([[2,2,2,2],[32,48,96,224],[255,0,0,0]])
        self.assertEqual(profile['unchanged'],1)
        self.assertEqual(profile['greatest_shift'],192)
        self.assertEqual(profile['tiles'][2],{'tile':3,'legacy':63,'candidate':255,'delta':192,'source_span':255})
