"""Inspect the running test interpreter, never load a second DLL."""

import hashlib
import json
from pathlib import Path
import sys

from plancheck.preview_native import library

probe = library()
symbols = ("pc_mask", "pc_offsets", "pc_candidates", "pc_boxes", "pc_roots", "pc_fills")
state = {name: hasattr(probe, name) for name in symbols}
path = Path(probe._name) if probe else None
print(
    json.dumps(
        dict(
            executable=sys.executable,
            module=str(path) if path else None,
            sha256=hashlib.sha256(path.read_bytes()).hexdigest() if path else None,
            symbols=state,
        )
    )
)
sys.exit(0 if all(state.values()) else 1)
