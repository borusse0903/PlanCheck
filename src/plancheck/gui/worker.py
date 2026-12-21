"""Private subprocess entry point. No GUI event loop or shared PDF handles."""
import json
from pathlib import Path
import pickle
import sys

from .frame_base import FrameBases, generation


def execute(bases, operation, path, args):
    if operation == "inspect":
        from .backend import inspect_plan
        return inspect_plan(path)
    if operation == "prepare_frames":
        bases.prepare(path)
        return None
    if operation == "preview":
        destination, state, marks, mode, protect = args
        before = bases.fallbacks
        bases.write(path, Path(destination), {tuple(k): v for k, v in state},
                    frozenset(map(tuple, marks)), mode, protect)
        return bases.fallbacks - before
    from .picking import pick_element, prepare_selection
    if operation == "prepare":
        prepare_selection(path, *args)
        return None  # The geometry index stays in this process.
    if operation == "pick":
        page, point, tolerance = args
        return pick_element(path, page, tuple(point), tolerance)
    raise ValueError("Unbekannter Auftrag")


def main():
    bases = FrameBases()
    output = sys.stdout.buffer
    sys.stdout = sys.stderr
    for line in sys.stdin.buffer:
        try:
            op, filename, stamp, args = json.loads(line)
            path = Path(filename)
            if list(generation(path)[1:]) != stamp:
                raise RuntimeError("PDF wurde geändert. Bitte neu öffnen.")
            value = execute(bases, op, path, args)
            if list(generation(path)[1:]) != stamp:
                raise RuntimeError("PDF wurde während der Berechnung geändert.")
            data = pickle.dumps((value, None), protocol=5)
        except Exception as exc:
            data = pickle.dumps((None, str(exc) or type(exc).__name__))
        output.write(data)
        output.flush()


if __name__ == "__main__":
    main()
