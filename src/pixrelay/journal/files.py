"""A local atomic manifest keeps outfeed and charges in one commit."""
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from contextlib import contextmanager
from fcntl import flock, LOCK_EX


EMPTY={'format':1,'trials':{},'windows':{},'events':[]}


def encode(state):
    return json.dumps(state,separators=(',',':'),ensure_ascii=False,allow_nan=False)


def decode(body):
    state=json.loads(body)
    if not isinstance(state,dict) or state.get('format')!=1:
        raise ValueError('unsupported relay manifest format')
    if not isinstance(state.get('windows'),dict) or not isinstance(state.get('trials'),dict):
        raise ValueError('relay manifest cannot restore dispatch state')
    if not isinstance(state.get('events'),list):
        raise ValueError('relay manifest lacks its event stream')
    # Older journals kept one window-wide engine/evidence pair.  Migrate the
    # adopted trial into the per-profile map without touching delivered work.
    for window in state['windows'].values():
        if not isinstance(window,dict):
            raise ValueError('relay manifest cannot restore dispatch state')
        if 'adopted' not in window:
            adopted={}
            legacy_evidence=window.get('evidence')
            trial=state['trials'].get(legacy_evidence) if legacy_evidence else None
            if trial is not None:
                adopted[trial['report']['profile']]=legacy_evidence
            window['adopted']=adopted
    return state


def atomic_text(path, text):
    file=Path(path)
    temporary=None
    try:
        with NamedTemporaryFile(mode='w',encoding='utf-8',dir=file.parent,prefix='.relay-',delete=False) as output:
            temporary=Path(output.name)
            output.write(text)
            output.flush()
            os.fsync(output.fileno())
        temporary.replace(file)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


@contextmanager
def access(path):
    file=Path(path)
    with file.with_suffix(file.suffix+'.lock').open('a') as lock:
        flock(lock.fileno(), LOCK_EX)
        body=file.read_text(encoding='utf-8') if file.exists() else encode(EMPTY)
        state=decode(body)
        before=encode(state)
        yield state
        updated=encode(state)
        if updated!=before:
            atomic_text(file,updated)
