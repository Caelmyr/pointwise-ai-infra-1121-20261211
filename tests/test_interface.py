from contextlib import redirect_stdout
from http.client import HTTPConnection
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import io
import json
import unittest

from pixrelay.interface import main
from pixrelay.interface.http import describe, server
from fixtures import batch, export_json


class TestInterface(unittest.TestCase):
    def setUp(self):
        directory=TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root=Path(directory.name)
        self.db=self.root/'relay.json'

    def cli(self,action,data=None,code=0):
        buf=io.StringIO()
        value=data if isinstance(data,str) else json.dumps(data or {})
        with redirect_stdout(buf):
            self.assertEqual(main(['--db',str(self.db),action,value]),code)
        return json.loads(buf.getvalue())

    def test_cli_file_probe_uses_archive_diagnostics(self):
        path=export_json(self.root/'run.json',batch())
        clean=self.cli('inspect','@'+path)
        self.assertEqual(clean['report']['speedup'],'5')
        self.assertFalse(self.db.exists())
        self.assertEqual(self.cli('diagnose','@'+path),clean['report'])
        self.assertEqual(self.cli('evidence',{'run':'release'})['input'],batch())
        self.assertEqual(self.cli('events')['entries'][0]['trial'],'release')

    def test_cli_failed_revision_or_duplicate_input_is_structured(self):
        self.assertIn('duplicate',self.cli('start','{"window":"desk","window":"demo"}',code=1)['error'])
        self.assertIn('identifier',self.cli('deliver',{'window':'desk','job':'illegal id'},code=1)['error'])
        self.assertIn('desk',self.cli('status',{'window':'desk'},code=1)['error'])
        self.assertFalse(self.db.exists())

    def test_workstation_routes_are_method_aware(self):
        routes=self.cli('routes')
        self.assertIn('/healthz',routes['GET'])
        self.assertIn('/deliver',routes['POST'])
        self.assertIn('/verify-trials',routes['GET'])
        self.assertIn('/diagnose',routes['POST'])
        self.assertFalse(set(routes['GET'])&set(routes['POST']))

    def test_bad_query_parameters_are_refused(self):
        self.assertEqual(describe('/events?cursor=2&limit=9'),('events',{'cursor':2,'limit':9}))
        with self.assertRaisesRegex(ValueError,'duplicate'):
            describe('/status?window=a&window=b')
        with self.assertRaisesRegex(ValueError,'named'):
            describe('/operation/deliver')
        with self.assertRaises(ValueError):
            describe('/events?cursor=inf')

    def test_cli_and_http_share_thumbnail_and_real_charge(self):
        with server(self.db,'127.0.0.1',0) as desk:
            thread=Thread(target=desk.serve_forever,kwargs={'poll_interval':0.005},daemon=True)
            thread.start()
            client=HTTPConnection('127.0.0.1',desk.server_port,timeout=2)
            def request(method,path,body=None):
                client.request(method,path,body=json.dumps(body).encode() if body is not None else None)
                reply=client.getresponse()
                return reply.status,json.loads(reply.read())
            try:
                self.assertEqual(request('GET','/healthz')[1]['service'],'pixrelay')
                self.cli('start',{'window':'desk','rack':'R1','budget':5})
                self.assertEqual(request('POST','/enqueue',{'window':'desk','job':'one','profile':'index',
                                                             'pixels':[32,48,96,224]})[0],200)
                receipt=request('POST','/deliver',{'window':'desk','job':'one'})[1]
                self.assertEqual(self.cli('artifact',{'window':'desk','job':'one'}),receipt)
                self.assertEqual(request('GET','/reconcile?window=desk')[1]['available'],0)
                self.assertEqual(request('GET','/deliver?window=desk')[0],404)
                self.assertEqual(request('POST','/deliver',[])[0],400)
            finally:
                client.close()
                desk.shutdown()
                thread.join(timeout=2)

    def test_preview_no_dispatch(self):
        self.assertEqual(self.cli('compare-render',{'pixels':[32,48,96,224]})['sample_change'],-68)
        report=self.cli('coverage-manifest',batch())
        self.assertEqual(report['covered'],['tile-a','tile-b'])
        self.assertFalse(self.db.exists())
