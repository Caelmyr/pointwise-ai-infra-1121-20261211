"""End-to-end rules from the biased-replay and host-generation scenarios."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from http.client import HTTPConnection
from threading import Thread

from pixrelay.interface.http import server
from pixrelay.interface.service import execute

ROOT = Path(__file__).resolve().parents[1]
BIASED = ROOT / 'examples' / 'replay-biased.json'
FRESH = ROOT / 'examples' / 'replay-new-host-generation.json'
PIXELS = [32, 48, 96, 224]


class ReplayScenario(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.db = Path(directory.name) / 'relay.json'

    def call(self, action, **fields):
        return execute(self.db, action, fields)

    def load(self, path):
        return json.loads(path.read_text())

    def test_biased_replay_still_qualifies_from_block_evidence(self):
        report = self.call('diagnose', **self.load(BIASED))
        self.assertTrue(report['eligible'])
        self.assertEqual(report['net_saving'], '5')
        self.assertEqual(report['complete_blocks'], 2)
        # Recomputable direction evidence, not a pooled lane average.
        for block in report['blocks']:
            if block['status'] == 'complete':
                self.assertEqual(block['direction_saving'], {'LN': 13, 'NL': -3})
                self.assertEqual(block['cache_bonus'], {'LN': 8, 'NL': 8})
                self.assertEqual(block['net_saving'], '5')
        self.assertEqual(len(report['excluded_blocks']['incomplete']), 12)
        self.assertEqual(report['legacy']['mean'], '20')
        self.assertEqual(report['candidate']['mean'], '15')
        self.call('start', window='w', rack='r1', budget=11)
        adopted = self.call('adopt', window='w', evidence='trial')
        self.assertEqual(adopted['adopted'], {'index': 'trial'})
        self.call('enqueue', window='w', job='p1', profile='index', pixels=PIXELS)
        delivered = self.call('deliver', window='w', job='p1')
        self.assertEqual(delivered['engine'], 'candidate')
        self.assertEqual(delivered['cost'], 3)
        self.assertEqual(delivered['image']['sample'], 32)

    def test_unproven_profile_uses_legacy_or_holds_the_allowance(self):
        self.call('diagnose', **self.load(BIASED))
        self.call('start', window='w', rack='r1', budget=11)
        self.call('adopt', window='w', evidence='trial')
        # 'hover' has no evidence of its own: the index trial cannot adopt it.
        self.call('enqueue', window='w', job='h1', profile='hover', pixels=PIXELS)
        with self.assertRaisesRegex(ValueError, 'no current candidate qualification'):
            self.call('deliver', window='w', job='h1', reserve=True)
        self.assertEqual(self.call('pending', window='w')['pending'][0]['job'], 'h1')
        self.assertEqual(self.call('status', window='w')['budget'], 11)
        legacy = self.call('deliver', window='w', job='h1')
        self.assertEqual(legacy['engine'], 'legacy')
        self.assertEqual(legacy['cost'], 5)
        self.assertEqual(legacy['image']['sample'], 100)
        self.assertEqual(self.call('reconcile', window='w')['available'], 6)

    def test_restart_redecides_queued_jobs_with_current_generation_evidence(self):
        self.call('diagnose', **self.load(BIASED))
        self.call('start', window='w', rack='r1', budget=11)
        self.call('adopt', window='w', evidence='trial')
        for job in ('p1', 'p2', 'p3'):
            self.call('enqueue', window='w', job=job, profile='index', pixels=PIXELS)
        first = self.call('deliver', window='w', job='p1')
        self.assertEqual(first['generation'], 1)
        self.assertEqual(first['engine'], 'candidate')
        self.call('restart', window='w')
        # Budget, delivered work and its charge survive the restart untouched.
        self.assertEqual(self.call('status', window='w')['budget'], 8)
        self.assertEqual(self.call('artifact', window='w', job='p1'), first)
        pending = self.call('pending', window='w')
        self.assertEqual([row['job'] for row in pending['pending']], ['p2', 'p3'])
        self.assertTrue(all(row['stale_generation'] for row in pending['pending']))
        # Old-generation evidence is archived but no longer routes jobs.
        self.call('diagnose', **self.load(FRESH))
        queued_before_adopt = self.call('deliver', window='w', job='p2')
        self.assertEqual(queued_before_adopt['engine'], 'legacy')
        self.assertIsNone(queued_before_adopt['evidence'])
        self.assertEqual(queued_before_adopt['generation'], 2)
        with self.assertRaisesRegex(ValueError, 'host generation'):
            self.call('adopt', window='w', evidence='trial')
        self.call('adopt', window='w', evidence='fresh')
        last = self.call('deliver', window='w', job='p3')
        self.assertEqual(last['engine'], 'candidate')
        self.assertEqual(last['evidence'], 'fresh')
        self.assertEqual(last['cost'], 3)
        # 3 (p1) + 5 (legacy p2) + 3 (p3) = 11; each job charged exactly once.
        audit = self.call('reconcile', window='w')
        self.assertEqual(audit['available'], 0)
        self.assertEqual(audit['billed'], 11)
        self.assertEqual(audit['issued'], 3)
        self.assertEqual(audit['generations'],
                         {'1': {'spent': 3, 'items': ['p1']},
                          '2': {'spent': 8, 'items': ['p2', 'p3']}})

    def test_legacy_reservation_keeps_room_for_pending_candidate_work(self):
        self.call('diagnose', **self.load(BIASED))
        self.call('start', window='w', rack='r1', budget=8)
        self.call('adopt', window='w', evidence='trial')
        self.call('enqueue', window='w', job='soon', profile='index', pixels=PIXELS)
        self.call('enqueue', window='w', job='plain', profile='plain', pixels=PIXELS)
        # A legacy delivery would consume 5 and leave only 3, still enough for
        # one candidate; reserving refuses to spend on the unqualified profile.
        with self.assertRaisesRegex(ValueError, 'no current candidate qualification'):
            self.call('deliver', window='w', job='plain', reserve=True)
        self.call('deliver', window='w', job='soon')
        self.assertEqual(self.call('status', window='w')['budget'], 5)

    def test_readback_export_and_legacy_continue_path_after_process_reopen(self):
        self.call('diagnose', **self.load(BIASED))
        self.call('start', window='w', rack='r1', budget=11)
        self.call('adopt', window='w', evidence='trial')
        self.call('enqueue', window='w', job='p1', profile='index', pixels=PIXELS)
        self.call('enqueue', window='w', job='h1', profile='hover', pixels=PIXELS)
        delivered = self.call('deliver', window='w', job='p1')
        target = self.db.parent / 'p1.pgm'
        info = self.call('export', window='w', job='p1', path=str(target))
        # Reopen the journal through a fresh state object, like a restart.
        preview = self.call('restore-preview', window='w')
        self.assertEqual(preview['completed'], ['p1'])
        self.assertEqual(preview['unissued'], ['h1'])
        exported = execute(self.db, 'verify', {'path': str(target)})
        self.assertEqual(exported['digest'], info['digest'])
        self.assertEqual(exported['sample'], delivered['image']['sample'])
        # No candidate qualification for hover, but the allowance covers legacy.
        legacy = self.call('deliver', window='w', job='h1')
        self.assertEqual(legacy['engine'], 'legacy')
        self.assertEqual(self.call('reconcile', window='w')['available'], 3)
        self.assertEqual(self.call('verify-trials', window='w')['mismatched'], [])


class LegacyJournalMigration(unittest.TestCase):
    def test_old_window_wide_engine_journal_reopens_without_losing_receipts(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        db = Path(directory.name) / 'old.json'
        old_state = {
            'format': 1,
            'trials': {'trial': {'input': json.loads(BIASED.read_text()),
                                 'report': {'rack': 'r1', 'generation': 1,
                                            'profile': 'index', 'eligible': True}}},
            'windows': {'w': {'rack': 'r1', 'generation': 1, 'budget': 8, 'initial': 11,
                              'jobs': {'h1': {'profile': 'hover', 'pixels': PIXELS, 'generation': 1}},
                              'done': {'p1': {'job': 'p1', 'engine': 'candidate', 'generation': 1,
                                              'profile': 'index', 'cost': 3, 'evidence': 'trial',
                                              'image': None}},
                              'engine': 'candidate', 'evidence': 'trial'}},
            'events': [],
        }
        # Keep the migrated receipt structurally valid for review paths.
        from pixrelay.rendering import thumbnail
        old_state['windows']['w']['done']['p1']['image'] = thumbnail(PIXELS, 'candidate')
        db.write_text(json.dumps(old_state))
        overview = execute(db, 'overview', {'window': 'w'})
        self.assertEqual(overview['qualified_profiles'], ['index'])
        receipt = execute(db, 'artifact', {'window': 'w', 'job': 'p1'})
        self.assertEqual(receipt['cost'], 3)
        # The queued hover job must not be routed by the old window-wide engine.
        fallback = execute(db, 'deliver', {'window': 'w', 'job': 'h1'})
        self.assertEqual(fallback['engine'], 'legacy')
        self.assertEqual(execute(db, 'reconcile', {'window': 'w'})['available'], 3)


class HttpScenario(unittest.TestCase):
    def test_http_applies_the_same_qualification_and_restart_rules(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        db = Path(directory.name) / 'http.json'
        with server(db, '127.0.0.1', 0) as desk:
            thread = Thread(target=desk.serve_forever, kwargs={'poll_interval': 0.005}, daemon=True)
            thread.start()
            client = HTTPConnection('127.0.0.1', desk.server_port, timeout=2)

            def request(method, path, body=None):
                client.request(method, path,
                               body=json.dumps(body).encode() if body is not None else None)
                reply = client.getresponse()
                return reply.status, json.loads(reply.read())
            try:
                biased = json.loads(BIASED.read_text())
                self.assertEqual(request('POST', '/diagnose', biased)[0], 200)
                self.assertEqual(request('POST', '/start',
                                         {'window': 'w', 'rack': 'r1', 'budget': 11})[0], 200)
                self.assertEqual(request('POST', '/adopt',
                                         {'window': 'w', 'evidence': 'trial'})[1]['adopted'],
                                 {'index': 'trial'})
                request('POST', '/enqueue',
                        {'window': 'w', 'job': 'p1', 'profile': 'index', 'pixels': PIXELS})
                request('POST', '/enqueue',
                        {'window': 'w', 'job': 'h1', 'profile': 'hover', 'pixels': PIXELS})
                status, body = request('POST', '/deliver',
                                       {'window': 'w', 'job': 'h1', 'reserve': True})
                self.assertEqual(status, 400)
                self.assertIn('no current candidate qualification', body['error'])
                status, body = request('POST', '/deliver', {'window': 'w', 'job': 'p1'})
                self.assertEqual(body['engine'], 'candidate')
                request('POST', '/restart', {'window': 'w'})
                status, body = request('GET', '/restore-preview?window=w')
                self.assertEqual(body['from_older_generation'], ['h1'])
                status, body = request('POST', '/deliver', {'window': 'w', 'job': 'h1'})
                self.assertEqual(body['engine'], 'legacy')
                status, body = request('GET', '/reconcile?window=w')
                self.assertEqual(body['available'], 3)
            finally:
                client.close()
                desk.shutdown()
                thread.join(timeout=2)


if __name__ == '__main__':
    unittest.main()
