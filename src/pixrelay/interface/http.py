"""Serve thumbnail receipts and dispatch jobs on a trusted local workstation."""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qsl, urlsplit

from pixrelay.measurements import MAX_PAYLOAD, document

from .contracts import GET, POST
from .service import execute


def describe(path):
    query=urlsplit(path)
    if query.path.count('/')!=1:
        raise ValueError('expected one named relay operation')
    fields={}
    for key,value in parse_qsl(query.query,keep_blank_values=True,max_num_fields=10):
        if key in fields:
            raise ValueError('duplicate query key '+key)
        fields[key]=int(value) if key in ('cursor','limit','generation') else value
    return query.path[1:],fields


def handler(path):
    class Relay(BaseHTTPRequestHandler):
        def log_message(self, _format, *args):
            pass

        def respond(self,status,body):
            packed=json.dumps(body,ensure_ascii=False).encode('utf-8')
            self.send_response(status)
            self.send_header('Content-Type','application/json; charset=utf-8')
            self.send_header('Content-Length',str(len(packed)))
            self.end_headers()
            self.wfile.write(packed)

        def call(self,method):
            try:
                route,body=describe(self.path)
                if route not in (GET if method=='GET' else POST):
                    self.respond(404,{'error':'relay route was not found'})
                    return
                if method=='POST':
                    length=int(self.headers.get('Content-Length','0'))
                    if not 1<=length<=MAX_PAYLOAD:
                        raise ValueError('invalid request size')
                    body=document(self.rfile.read(length).decode('utf-8'))
                outcome=execute(path,route,body)
            except KeyError as error:
                self.respond(404,{'error':str(error)})
            except (ValueError,TypeError) as error:
                self.respond(400,{'error':str(error)})
            except OSError:
                self.respond(503,{'error':'relay manifest is unavailable'})
            else:
                self.respond(200,outcome)

        def do_GET(self):
            self.call('GET')

        def do_POST(self):
            self.call('POST')
    return Relay


def server(path,host,port):
    return ThreadingHTTPServer((host,port),handler(path))
