from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from pixrelay.interface.service import execute
from fixtures import batch, put, ready


class TestDeliveryWorkflow(unittest.TestCase):
    def setUp(self):
        directory=TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root=Path(directory.name)
        self.db=self.root/'production.json'

    def call(self,action,**fields):
        return execute(self.db,action,fields)

    def desk(self,action,fields):
        return execute(self.db,action,fields)

    def test_two_windows_own_separate_receipts_and_cpu_balances(self):
        for window in ('one','two'):
            ready(self.desk,window,stock=10)
            put(self.desk,job='same',name=window,pixels=[1]*4 if window=='one' else [32]*4)
        first=self.call('deliver',window='one',job='same')
        self.assertEqual(first['image']['sample'],1)
        self.assertEqual(self.call('reconcile',window='two')['available'],10)
        with self.assertRaises(KeyError):
            self.call('artifact',window='two',job='same')
        second=self.call('deliver',window='two',job='same')
        self.assertEqual(second['image']['sample'],32)
        self.assertNotEqual(second['image']['digest'],first['image']['digest'])
        self.assertEqual(self.call('reconcile',window='one')['available'],5)
        self.assertEqual(self.call('reconcile',window='two')['available'],5)

    def test_unchanged_profile_can_run_after_qualification_with_fresh_generation(self):
        ready(self.desk,stock=10)
        self.call('diagnose',**batch())
        self.call('adopt',window='desk',evidence='release')
        put(self.desk)
        first=self.call('deliver',window='desk',job='t1')
        self.call('restart',window='desk')
        next_trial=batch('fresh',generation=2)
        self.call('diagnose',**next_trial)
        self.call('adopt',window='desk',evidence='fresh')
        put(self.desk,job='t2')
        later=self.call('deliver',window='desk',job='t2')
        self.assertEqual(later['evidence'],'fresh')
        self.assertEqual(later['generation'],2)
        self.assertEqual(first['image'],later['image'])
        self.assertEqual(self.call('artifact',window='desk',job='t1'),first)
        bill=self.call('reconcile',window='desk')
        self.assertEqual(bill['available'],4)
        self.assertEqual(bill['generations'],{'1':{'spent':3,'items':['t1']},'2':{'spent':3,'items':['t2']}})
        self.assertEqual(self.call('verify-trials',window='desk')['mismatched'],[])

    def test_invalid_raster_never_consumes_cpu_or_window_event(self):
        ready(self.desk)
        before=self.call('events')
        with self.assertRaisesRegex(ValueError,'pixel'):
            put(self.desk,pixels=[0,55,70,256])
        self.assertEqual(self.call('events'),before)
        self.assertEqual(self.call('pending',window='desk')['pending'],[])
        put(self.desk,pixels=[0,55,70,255])
        good=self.call('deliver',window='desk',job='t1')
        self.assertEqual(good['image']['sample'],95)
        self.assertEqual(self.call('reconcile',window='desk')['billed'],5)
        self.assertEqual(self.call('events')['cursor'],3)

    def test_workstation_file_verification_without_state_access(self):
        ready(self.desk)
        put(self.desk)
        got=self.call('deliver',window='desk',job='t1')
        destination=self.root/'outside.pgm'
        info=self.call('export',window='desk',job='t1',path=str(destination))
        unrelated=self.root/'unrelated.json'
        checked=execute(unrelated,'verify',{'path':str(destination)})
        self.assertFalse(unrelated.exists())
        self.assertEqual(checked['digest'],got['image']['digest'])
        self.assertEqual(info['digest'],checked['digest'])
        self.assertEqual(checked['sample'],100)
        self.assertEqual(self.call('events')['cursor'],3)

    def test_current_generation_pending_items_are_visible_in_original_order(self):
        ready(self.desk,stock=13)
        put(self.desk,job='ahead',profile='index')
        put(self.desk,job='wait',profile='hover')
        self.call('restart',window='desk')
        put(self.desk,job='latest',profile='index')
        view=self.call('candidates',window='desk',limit=2)
        self.assertEqual([row['job'] for row in view['next']],['ahead','wait'])
        self.assertEqual(view['remaining'],1)
        self.assertEqual(self.call('restore-preview',window='desk')['from_older_generation'],['ahead','wait'])
        report=self.call('ceiling',window='desk')
        self.assertEqual(report['capacity'],{'legacy':2,'candidate':4})
        self.assertEqual(report['profiles']['index']['before_restart'],1)
