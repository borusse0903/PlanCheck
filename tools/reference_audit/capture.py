"""Explicit opt-in raw capture for a later baseline. Default is offline validation."""
import argparse
import hashlib
import json
from pathlib import Path
from time import perf_counter
from release_check import compile_jobs, require


def capture(jobs, paths, picker, stream):
    for job in jobs:
        start = perf_counter()
        hit = picker(paths[job['plan']], job['pageIndex'], tuple(job['position']), job['tolerance'])
        elapsed = perf_counter() - start
        selection, layer = hit if hit is not None else (None, None)
        row = dict(job, elapsed=elapsed, selectionType=type(selection).__name__,
                   layer=layer, selection=repr(selection),
                   objectPaths=getattr(selection, 'object_paths', None),
                   segments=repr(getattr(selection, 'segments', None)))
        stream.write(json.dumps(row, ensure_ascii=False) + '\n')
        stream.flush()


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('folder', type=Path)
    parser.add_argument('--execute-to', type=Path)
    args = parser.parse_args()
    base = args.folder
    queue = compile_jobs(base)
    require(queue == json.loads((base/'Auftraege.json').read_text()), 'queue changed')
    paths = {}
    for s in json.loads((base/'Blaetter.json').read_text()):
        path = base.parent/'p2'/'01-Originale'/s['file']
        require(hashlib.sha256(path.read_bytes()).hexdigest() == s['sha256'], 'source changed')
        paths[s['index']] = path
    print(len(queue), 'jobs verified')
    if args.execute_to:
        from PySide6.QtWidgets import QApplication
        from plancheck.gui.picking import pick_element
        app = QApplication.instance() or QApplication([])
        with args.execute_to.open('x', encoding='utf8') as stream:
            capture(queue, paths, pick_element, stream)
