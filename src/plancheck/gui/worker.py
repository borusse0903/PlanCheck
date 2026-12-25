"""Private subprocess entry point. No GUI event loop or shared PDF handles."""
import gc
import json
from pathlib import Path
import pickle
import sys
import weakref

from .frame_base import FrameBases, generation


def execute(bases, operation, path, args, session=None):
    if operation == "native_check":
        from ..native_check import check
        return check()
    if operation == "inspect":
        return bases.inspect(path)
    if operation == "prepare_frames":
        bases.prepare(path, hint=args[0] if args else None)
        return None
    if operation == "preview":
        destination, state, marks, mode, protect, *extra = args
        before = bases.fallbacks
        bases.write(path, Path(destination), {tuple(k): v for k, v in state},
                    frozenset(map(tuple, marks)), mode, protect, *extra)
        return bases.fallbacks - before
    from .picking import pick_element, prepare_selection
    if operation in ("extract", "slice", "normalize", "claims"):
        from .picking import _selection_page
        if operation == "slice":
            from .picking import extract_slice
            state = extract_slice(path, *args)
            if state is None:
                return "more"
        else:
            state = _selection_page(path, *args)
        if session is not None:
            session.extracted = (generation(path), args[0], weakref.ref(state))
        if operation == "normalize" and state.prepare_claims(pause=True):
            return "normalizing"
        if operation == "claims":
            state.prepare_claims()
        return state.pending is None
    if operation == "prepare":
        prepare_selection(path, *args)
        return None  # The geometry index stays in this process.
    if operation == "pick":
        page, point, tolerance = args
        return pick_element(path, page, tuple(point), tolerance, session=session)
    raise ValueError("Unbekannter Auftrag")


def main():
    bases = FrameBases()
    output = sys.stdout.buffer
    sys.stdout = sys.stderr
    session = None
    for line in sys.stdin.buffer:
        try:
            op, filename, stamp, args = json.loads(line)
            path = Path(filename)
            if list(generation(path)[1:]) != stamp:
                raise RuntimeError("PDF wurde geändert. Bitte neu öffnen.")
            if op in ("normalize", "slice", "extract", "claims", "prepare", "pick") and session is None:
                from . import picking
                from ..normalize import StrokeCache
                from .. import extract
                extract._worker_index = {}
                picking._strokes = StrokeCache()
                session = picking.PickSession()
                # Millions of short-lived geometry values. Restrict the
                # adjusted collection cadence to this serial child process.
                gc.set_threshold(50000, 20, 20)
            value = execute(bases, op, path, args, session)
            if list(generation(path)[1:]) != stamp:
                raise RuntimeError("PDF wurde während der Berechnung geändert.")
            if op in ("normalize", "claims", "prepare") and value != "normalizing":
                session.prepared = (path, args[0], *stamp)
            data = pickle.dumps((value, None), protocol=5)
        except Exception as exc:
            data = pickle.dumps((None, str(exc) or type(exc).__name__))
        output.write(data)
        output.flush()
    if session is not None:
        for scan in picking._scans.values():
            scan.close()
        picking._scans.clear()
        session.close()


if __name__ == "__main__":
    main()
