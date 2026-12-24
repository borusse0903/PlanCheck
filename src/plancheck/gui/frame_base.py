"""Private, bounded cache of frame-protected PDF bytes for the document worker."""
from collections import OrderedDict
from io import BytesIO
from pathlib import Path
import logging

import pikepdf

from ..pdf_layers import UNASSIGNED_LAYER, _LayerPruner, _groups, write_layer_preview
from ..plan_frame import detach_frames

# Temporary catalogue reference array, removed before a preview can be written.
_ORIGINS = "/PlanCheckLayerOrigins"


def generation(path):
    path = Path(path).resolve()
    st = path.stat()
    return path, st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns


def _build(path, hint=None):
    from .frame_hint import apply_hint
    with pikepdf.open(path) as pdf:
        if _ORIGINS in pdf.Root:
            raise ValueError("reserved catalogue entry")
        groups = _groups(pdf)
        keys = tuple(g.objgen for g in groups)
        if (0, 0) in keys or len(set(keys)) != len(keys):
            raise ValueError("ambiguous OCG references")
        if not apply_hint(pdf, hint):
            detach_frames(pdf, path, preview=True)
        pdf.Root[_ORIGINS] = pikepdf.Array(groups)
        data = BytesIO()
        pdf.save(data)
        return data.getvalue(), keys


class FrameBases:
    def __init__(self, budget=64 * 1024**2):
        self.budget = budget
        self.entries = OrderedDict()
        self.fallbacks = 0
        self.pruned = {}
        self.metadata = OrderedDict()

    def inspect(self, source):
        from .backend import inspect_plan
        key = generation(source)
        if key not in self.metadata:
            info = inspect_plan(source)
            if generation(source) != key:
                raise ValueError("file changed")
            self.metadata[key] = info
            if len(self.metadata) > 2:
                self.metadata.popitem(last=False)
        self.metadata.move_to_end(key)
        return self.metadata[key]

    def prepare(self, source, expected=None, hint=None):
        """Populate the same generation-checked LRU used by foreground writes."""
        path = Path(source)
        key = generation(path)
        if expected is not None and key != expected:
            raise RuntimeError("PDF wurde geändert. Bitte neu öffnen.")
        if key not in self.entries:
            value = _build(source, hint) if hint else _build(source)
            if generation(source) != key:
                raise ValueError("file changed")
            if len(value[0]) > self.budget:
                raise ValueError("base exceeds budget")
            self.entries[key] = value
            while len(self.entries) > 2 or self._size() > self.budget:
                if self.pruned:
                    self.pruned.pop(next(iter(self.pruned)))
                else:
                    self.entries.popitem(last=False)
        self.entries.move_to_end(key)

    def _size(self):
        return sum(len(x[0]) for x in self.entries.values()) + sum(map(len, self.pruned.values()))

    def _without_unassigned(self, key, data):
        # Keep the origin array through the extra save to remap renumbered OCGs.
        if key in self.pruned:
            return self.pruned[key]
        buf = BytesIO()
        with pikepdf.open(BytesIO(data)) as pdf:
            _LayerPruner(pdf, {UNASSIGNED_LAYER}).run(preview=True)
            pdf.save(buf)
        result = buf.getvalue()
        if self._size() + len(result) <= self.budget:
            self.pruned[key] = result
        return result

    def write(self, source, destination, visibility, highlighted, mode, protect, hint=None):
        if not protect:
            return write_layer_preview(source, destination, visibility, highlighted, mode,
                                       protect_frame=False)
        key = generation(source)
        requested = visibility
        try:
            self.prepare(source, key, hint)
            data, keys = self.entries[key]
            if visibility.get(UNASSIGNED_LAYER) is False:
                data = self._without_unassigned(key, data)
                visibility = {k: v for k, v in visibility.items() if k != UNASSIGNED_LAYER}
            with pikepdf.open(BytesIO(data)) as pdf:
                ids = tuple(g.objgen for g in pdf.Root[_ORIGINS])
                del pdf.Root[_ORIGINS]
                if (len(set(ids)) != len(keys) or len(ids) != len(keys)
                        or set(ids) != {g.objgen for g in _groups(pdf)}):
                    raise ValueError("OCG mapping lost")
                mapping = dict(zip(keys, ids))
                mapping[UNASSIGNED_LAYER] = UNASSIGNED_LAYER
                return write_layer_preview(source, destination,
                                           {mapping[k]: v for k, v in visibility.items()},
                                           frozenset(mapping[k] for k in highlighted), mode,
                                           protect_frame=False, prepared=pdf)
        except (ValueError, KeyError, TypeError, pikepdf.PdfError) as error:
            self.entries.pop(key, None)
            self.pruned.pop(key, None)
            self.fallbacks += 1
            logging.warning("Rahmenbasis nicht verwendbar (%s), Originalpfad", type(error).__name__)
            if generation(source) != key:
                raise RuntimeError("PDF wurde geändert. Bitte neu öffnen.") from error
            return write_layer_preview(source, destination, requested, highlighted, mode)
