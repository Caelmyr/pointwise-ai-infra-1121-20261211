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

    def test_cannot_adopt_wrong_rack_generation_or_unproven_trial(self):
        foreign=batch('foreign',rack='R2')
        future=batch('future',generation=2)
        empty={**batch('empty'),'pairs':[]}
        for entry in (foreign,future,empty):
            self.exec('diagnose',entry)
        with self.assertRaisesRegex(ValueError,'host generation'):
            self.call('adopt',evidence='foreign')
        with self.assertRaisesRegex(ValueError,'host generation'):
            self.call('adopt',evidence='future')
        with self.assertRaisesRegex(ValueError,'not_enough_complete_blocks'):
            self.call('adopt',evidence='empty')
        self.assertEqual(self.call('status')['adopted'],{})
        versions=self.call('versions')['trials']
        self.assertEqual([row['trial'] for row in versions],['empty','future'])
        self.assertFalse(any(row['selected'] for row in versions))
        self.assertFalse(any(row['usable_now'] for row in versions))
        self.assertEqual(self.exec('trials',{'rack':'R2'})['trials'][0]['run'],'foreign')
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

    def test_qualification_is_scoped_to_profile_and_current_generation(self):
        self.exec('diagnose',batch())
        other=batch('other-profile',profile='hover')
        self.exec('diagnose',other)
        weak={**batch('weak',profile='hover'),'pairs':batch()['pairs'][:2]}
        self.exec('diagnose',weak)
        self.call('adopt',evidence='release')
        self.call('adopt',evidence='other-profile')
        with self.assertRaisesRegex(ValueError,'not_enough_complete_blocks'):
            self.call('adopt',evidence='weak')
        put(self.exec,job='t1',profile='index')
        put(self.exec,job='t2',profile='hover')
        put(self.exec,job='t3',profile='plain')
        index_job=self.call('deliver',job='t1')
        hover_job=self.call('deliver',job='t2')
        plain_job=self.call('deliver',job='t3')
        self.assertEqual(index_job['engine'],'candidate')
        self.assertEqual(index_job['evidence'],'release')
        self.assertEqual(index_job['cost'],3)
        self.assertEqual(hover_job['engine'],'candidate')
        self.assertEqual(hover_job['evidence'],'other-profile')
        self.assertEqual(hover_job['cost'],3)
        self.assertEqual(plain_job['engine'],'legacy')
        self.assertIsNone(plain_job['evidence'])
        self.assertEqual(plain_job['cost'],5)
        overview=self.call('overview')
        self.assertEqual(overview['qualified_profiles'],['hover','index'])
        self.assertEqual(overview['engines'],
                         {'hover':'candidate','index':'candidate','plain':'legacy'})
        self.assertEqual(overview['by_profile']['index'],{'delivered':1,'waiting':0,'charged':3})
        self.assertEqual(overview['charged'],11)
        self.assertEqual(self.call('pending')['pending'],[])

    def test_stale_adoption_falls_back_to_legacy_after_restart(self):
        self.exec('diagnose',batch())
        self.call('adopt',evidence='release')
        put(self.exec,job='t1')
        before=self.call('deliver',job='t1')
        self.assertEqual(before['engine'],'candidate')
        put(self.exec,job='t2')
        self.call('restart')
        # The gen-1 trial stays archived but cannot route gen-2 work.
        self.assertEqual(self.call('versions')['trials'][0]['usable_now'],False)
        pending=self.call('pending')['pending']
        self.assertEqual(pending[0],{'job':'t2','profile':'index',
                                     'registered_generation':1,'stale_generation':True})
        fallback=self.call('deliver',job='t2')
        self.assertEqual(fallback['engine'],'legacy')
        self.assertIsNone(fallback['evidence'])
        self.assertEqual(fallback['generation'],2)
        self.assertEqual(self.call('status')['budget'],3)

    def test_reservation_blocks_legacy_drain_without_spending_allowance(self):
        put(self.exec)
        with self.assertRaisesRegex(ValueError,'no current candidate qualification'):
            self.call('deliver',job='t1',reserve=True)
        self.assertNotIn('t1',self.call('status')['done'])
        self.assertEqual(self.call('status')['budget'],11)
        # Without a reservation the same job still completes on the legacy path.
        delivered=self.call('deliver',job='t1')
        self.assertEqual(delivered['engine'],'legacy')
        self.assertEqual(self.call('status')['budget'],6)

    def test_routing_reports_separate_waiting_work_and_receipts(self):
        self.exec('diagnose',batch())
        self.call('adopt',evidence='release')
        put(self.exec,job='t1')
        put(self.exec,job='t2')
        self.call('deliver',job='t2')
        self.assertEqual(self.call('sheet')['columns'],[{'job':'t2','engine':'candidate','generation':1}])
        self.assertEqual(self.call('overview')['by_profile']['index'],
                         {'delivered':1,'waiting':1,'charged':3})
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
