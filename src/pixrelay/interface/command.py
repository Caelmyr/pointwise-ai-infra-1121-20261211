"""Local thumbnail diagnosis, dispatch and service entry point."""
import argparse
import json

from pixrelay.measurements import document, open_document
from .contracts import GET, LOCAL, POST
from .http import server
from .service import execute


def main(argv=None):
    parser=argparse.ArgumentParser(description='Thumbnail farm dispatch desk')
    parser.add_argument('--db',default='relay.json')
    parser.add_argument('--host',default='127.0.0.1')
    parser.add_argument('--port',type=int,default=22980)
    parser.add_argument('action',choices=GET+POST+LOCAL+('serve',))
    parser.add_argument('input',nargs='?',default='{}')
    args=parser.parse_args(argv)
    try:
        if args.action=='serve':
            with server(args.db,args.host,args.port) as instance:
                instance.serve_forever()
            return 0
        body=open_document(args.input[1:]) if args.input.startswith('@') else document(args.input)
        result=execute(args.db,args.action,body)
    except (KeyError,ValueError,OSError,TypeError) as error:
        print(json.dumps({'error':str(error)}))
        return 1
    except KeyboardInterrupt:
        return 0
    print(json.dumps(result,ensure_ascii=False))
    return 0
