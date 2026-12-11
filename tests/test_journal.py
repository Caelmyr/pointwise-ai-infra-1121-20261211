from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from pixrelay.interface.service import execute
from pixrelay.journal import access, reconcile, release_lookup, restore_preview, save_image, scroll, snapshot, trace_window, verify_image, verify_trial_receipts
from fixtures import batch, put, ready


class TestJournal(unittest.TestCase):
    def setUp(self):
        directory=TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root=Path(directory.name)
        self.db=self.root/'desk.json'

    def desk(self,action,body):
        return execute(self.db,action,body)

    def test_separate_open_preserves_delivery_and_charge(self):
        ready(self.desk)
        put(self.desk)
        data={'window':'desk','job':'t1'}
        first=self.desk('deliver',data)
        self.assertEqual(execute(self.db,'deliver',data),first)
        audit=scroll(self.db,0,10)
        self.assertEqual([row['action'] for row in audit['entries']],['start','enqueue','deliver'])
        self.assertEqual(audit['cursor'],3)
        self.assertEqual(reconcile(self.db,'desk')['billed'],5)
        self.assertEqual(trace_window(self.db,'desk')['traces']['1']['delivered'],1)

    def test_concurrent_delivery_identifiers_are_idempotent(self):
        ready(self.desk)
        put(self.desk)
        target={'window':'desk','job':'t1'}
        with ThreadPoolExecutor(max_workers=2) as workers:
            results=list(workers.map(lambda _:self.desk('deliver',target),range(2)))
        self.assertEqual(results[0],results[1])
        result=reconcile(self.db,'desk')
        self.assertTrue(result['balanced'])
        self.assertEqual(result['available'],6)
        self.assertEqual(result['issued'],1)

    def test_failed_transaction_removes_no_state(self):
        ready(self.desk)
        before=self.db.read_bytes()
        with self.assertRaisesRegex(ValueError,'interrupted'):
            with access(self.db) as state:
                state['windows'].clear()
                raise ValueError('interrupted checkpoint')
        self.assertEqual(self.db.read_bytes(),before)
        self.assertEqual(restore_preview(self.db,'desk')['completed'],[])
        self.assertEqual(scroll(self.db,0,10)['cursor'],1)

    def test_export_and_review_of_actual_gray_bytes(self):
        ready(self.desk)
        put(self.desk)
        record=self.desk('deliver',{'window':'desk','job':'t1'})
        picture=self.root/'thumb.pgm'
        summary=save_image(self.db,picture,record)
        self.assertEqual(picture.read_bytes(),b'P2\n1 1\n255\n100\n')
        self.assertEqual(verify_image(picture),{'sample':100,'digest':summary['digest']})
        with self.assertRaisesRegex(ValueError,'overwrite'):
            save_image(self.db,self.db,record)
        with self.assertRaisesRegex(ValueError,'overwrite'):
            save_image(self.db,Path(str(self.db)+'.lock'),record)
        picture.write_bytes(b'P7\n1 1\n255\n100\n')
        with self.assertRaisesRegex(ValueError,'grayscale'):
            verify_image(picture)

    def test_stale_qualification_can_be_audited_after_generation_change(self):
        ready(self.desk)
        self.desk('diagnose',batch())
        self.desk('adopt',{'window':'desk','evidence':'release'})
        put(self.desk)
        first=self.desk('deliver',{'window':'desk','job':'t1'})
        put(self.desk,job='t2')
        self.desk('restart',{'window':'desk'})
        view=restore_preview(self.db,'desk')
        self.assertEqual(view['from_older_generation'],['t2'])
        self.assertEqual(view['completed'],['t1'])
        self.assertEqual(verify_trial_receipts(self.db,'desk')['checked'],[{'job':'t1','trial':'release','matched':True}])
        self.assertEqual(release_lookup(self.db,'desk','index')['digests'],[first['image']['digest']])
        self.assertEqual(trace_window(self.db,'desk')['traces']['2']['spent'],0)

    def test_unknown_format_cannot_be_replaced(self):
        payload=b'{"format":100,"windows":{},"trials":{}}'
        self.db.write_bytes(payload)
        with self.assertRaisesRegex(ValueError,'format'):
            ready(self.desk)
        self.assertEqual(self.db.read_bytes(),payload)
        self.assertEqual(list(self.root.glob('.relay-*')),[])

    def test_snapshot_and_pagination_keep_order(self):
        ready(self.desk)
        put(self.desk)
        self.desk('deliver',{'window':'desk','job':'t1'})
        path=self.root/'view.json'
        self.assertEqual(snapshot(self.db,'desk',path)['receipts'],1)
        self.assertIn('"available": 6',path.read_text())
        first=scroll(self.db,0,2)
        self.assertTrue(first['more'])
        rest=scroll(self.db,first['cursor'],1)
        self.assertFalse(rest['more'])
        self.assertEqual(rest['entries'][0]['job'],'t1')
        self.assertEqual(rest['entries'][0]['position'],3)
