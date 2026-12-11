from copy import deepcopy
import unittest

from pixrelay.queueing import operate
from fixtures import batch, put, ready


class TestQueue(unittest.TestCase):
    def setUp(self):
        self.state={'windows':{},'trials':{}}
        ready(self.exec)

    def exec(self, action, data):
        return operate(self.state,action,data)

    def call(self, action, **data):
        return self.exec(action,{'window':'desk',**data})

    def test_normal_output_preserves_budget_and_digest(self):
        put(self.exec)
        result=self.call('deliver',job='t1')
        self.assertEqual(result['engine'],'legacy')
        self.assertIsNone(result['evidence'])
        self.assertEqual(result['image']['sample'],100)
        self.assertEqual(self.call('artifact',job='t1'),result)
        self.assertEqual(self.call('overview')['charged'],5)
        self.assertEqual(self.call('pending')['available'],6)
        self.assertEqual(self.call('requirements')['required'],0)

    def test_same_output_can_be_retried_after_restart(self):
        put(self.exec)
        first=self.call('deliver',job='t1')
        self.assertEqual(self.call('restart')['generation'],2)
        self.assertEqual(self.call('deliver',job='t1'),first)
        self.assertEqual(self.call('status')['budget'],6)
        self.assertEqual(self.call('history')['receipts'][0]['generation'],1)
        self.assertEqual(self.call('deliveries',generation=1)['count'],1)
        self.assertEqual(self.call('deliveries',generation=2)['count'],0)

    def test_cannot_adopt_initial_wrong_rack_or_generation(self):
        for entry in (batch('foreign',rack='R2'),batch('future',generation=2),{**batch('empty'),'pairs':[]}):
            self.exec('diagnose',entry)
            with self.subTest(run=entry['run']),self.assertRaisesRegex(ValueError,'host generation'):
                self.call('adopt',evidence=entry['run'])
        self.assertEqual(self.call('status')['engine'],'legacy')
        self.assertEqual(self.call('versions')['trials'][0]['trial'],'empty')
        self.assertEqual(self.call('pending')['pending'],[])

    def test_cpu_rejection_leaves_no_artifact(self):
        for name in ('t1','t2','t3'):
            put(self.exec,job=name)
        self.call('deliver',job='t1')
        self.call('deliver',job='t2')
        changes=deepcopy(self.state)
        with self.assertRaisesRegex(ValueError,'allowance'):
            self.call('deliver',job='t3')
        self.assertEqual(self.state,changes)
        with self.assertRaises(KeyError):
            self.call('artifact',job='t3')
        self.assertEqual(self.call('ceiling')['capacity'],{'legacy':0,'candidate':0})

    def test_routing_reports_separate_waiting_work_and_receipts(self):
        self.exec('diagnose',batch())
        self.call('adopt',evidence='release')
        put(self.exec,job='t1')
        put(self.exec,job='t2')
        self.call('deliver',job='t2')
        self.assertEqual(self.call('sheet')['columns'],[{'job':'t2','engine':'candidate','generation':1}])
        self.assertEqual(self.call('overview')['by_profile']['index'],{'delivered':1,'waiting':1,'charged':3})
        self.assertEqual(self.call('pending')['pending'][0]['job'],'t1')
        self.assertEqual(self.call('requirements')['options']['legacy']['uses'],5)
        self.assertEqual(self.call('versions')['trials'][0]['selected'],True)
        self.assertEqual(self.call('candidates')['profiles'],{'index':1})

    def test_trial_is_immutable_under_new_body(self):
        sent=batch()
        first=self.exec('diagnose',sent)
        self.assertEqual(self.exec('diagnose',sent),first)
        with self.assertRaisesRegex(ValueError,'already'):
            self.exec('diagnose',{**sent,'generation':2})
        self.assertEqual(self.exec('evidence',{'run':'release'})['report'],first)
        self.assertEqual(self.exec('trials',{'rack':'R2'}),{'trials':[]})
        rank=self.exec('trial-rank',{'rack':'R1','profile':'index'})
        self.assertEqual(rank['history'][0]['positive'],1)

    def test_unknown_or_invalid_job_cannot_enter_manifest(self):
        with self.assertRaisesRegex(ValueError,'pixel'):
            put(self.exec,pixels=[-1,1,2,4])
        with self.assertRaisesRegex(ValueError,'identifier'):
            put(self.exec,job='t 1')
        with self.assertRaises(KeyError):
            self.call('deliver',job='missing')
        self.assertEqual(self.call('status')['jobs'],{})
        put(self.exec)
        with self.assertRaisesRegex(ValueError,'already'):
            put(self.exec)
        self.assertEqual(self.call('status')['budget'],11)
