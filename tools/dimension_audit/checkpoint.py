"""Restartable offline measurement with a separate transaction per point."""
import json
import sqlite3
from contextlib import closing


def measure(database, revision, jobs, pick):
    """Revision identifies the document, code, options and measurement method."""
    with closing(sqlite3.connect(database)) as db:
        db.execute("CREATE TABLE IF NOT EXISTS results "
                   "(rev TEXT, point TEXT, outcome TEXT, PRIMARY KEY(rev, point))")
        for job in jobs:
            point = json.dumps([job['position'], job['tolerance']], allow_nan=False)
            key = revision, point
            cached = db.execute("SELECT outcome FROM results WHERE rev=? AND point=?", key).fetchone()
            if cached is None:
                value = json.dumps(pick(job), allow_nan=False)
                with db:
                    db.execute("INSERT INTO results VALUES (?,?,?)", (*key, value))
            else:
                value = cached[0]
            yield job, json.loads(value)


def classify_probe(overlap, geometry_complete, text_only, direct_match):
    """Report only line exclusion. A free line is no proof of semantic separation."""
    if overlap is not None and not 0 <= overlap <= 1:
        raise ValueError("Invalid coverage")
    if not direct_match:
        return "recheck"
    if text_only:
        return "text"
    if overlap is None:
        return "open"
    if overlap > .01:
        return "overlap"
    return "line_clear" if geometry_complete else "open"


def compare_order(pick, reset, target, primer):
    """Probe an isolated test session. Never use cached outcomes for the primer."""
    reset()
    cold = pick(target)
    reset()
    pick(primer)
    warm = pick(target)
    reset()
    replay = pick(target)
    return cold, warm, replay
