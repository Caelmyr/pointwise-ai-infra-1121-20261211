"""Qualification lookup shared by the desk and its read-only views."""


def qualified_trial(state, window, profile):
    """Return the adopted run id for a profile when its evidence is still valid.

    A trial only routes jobs when it belongs to the same host (rack), the
    current generation and the job's output profile, and still reports a
    positive block-level candidate saving.
    """
    run=window.get('adopted',{}).get(profile)
    if run is None:
        return None
    record=state['trials'].get(run)
    if record is None:
        return None
    report=record['report']
    current=(report['eligible'] and report['rack']==window['rack']
             and report['generation']==window['generation'] and report['profile']==profile)
    return run if current else None
