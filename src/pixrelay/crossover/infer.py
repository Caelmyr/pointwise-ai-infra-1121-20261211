"""Screening dashboard built from per-block directional evidence."""
from .evidence import evaluate


def analyze(batch):
    """Decide whether the candidate decoder qualifies for one host/profile.

    The verdict is derived block by block: pooled per-decoder averages cannot
    distinguish a real decoder change from input difficulty or the shared
    second-position cache bonus.
    """
    return evaluate(batch)
