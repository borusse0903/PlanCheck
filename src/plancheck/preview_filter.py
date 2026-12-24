"""Preserve self-contained assigned content in unassigned-only preview filters."""
import re
from uuid import uuid4

import pikepdf

from .preview_strokes import _SPECIAL, _COMMENT, _STRING

# Only whitespace-delimited, flat optional content. Names, escaped strings,
# comments and binary images must never introduce structural boundaries.
_GROUP = re.compile(rb"/OC\s+/[^\s/()<>%\[\]{}]+\s+BDC(?=\s)")
_END = re.compile(rb"EMC(?=\s|$)")
# A path or text object must not cross a splice. Reject an unterminated
# path even if its endpoint appears in a different marked-content section.
_LAST = re.compile(rb"(?:er|[mlcyvh]|\*?W|[SsFfn]|\*?[Bbf])(?=\s|$)")
_TEXT = re.compile(rb"[BE]T(?=\s|$)")


def _spans(data):
    if b"BDC" not in data or b"\x00" in data or b"\v" in data:
        return
    from .preview_native import mask
    masked = mask(data)
    if masked is None:
        masked = bytearray(data)
        cursor = 0
        while hit := _SPECIAL.search(data, cursor):
            token = hit.group()
            pattern = {b"(": _STRING, b"%": _COMMENT}.get(token)
            literal = pattern and pattern.match(data, hit.start())
            if not literal:
                return
            cursor = literal.end()
            masked[hit.start():cursor] = (b"!" if token==b"(" else b" ") * (cursor - hit.start())
    tail = masked.rfind(b"/PlanCheckSheetBorder BMC")
    if tail >= 0:
        if (masked.count(b"BMC") != 1 or b"BDC" in masked[tail:]
                or masked[tail:].count(b"EMC") != 1):
            return
        del masked[tail:]
    starts = list(_GROUP.finditer(masked))
    ends = list(_END.finditer(masked))
    if (not starts or len(starts) != masked.count(b"BDC")
            or len(ends) != masked.count(b"EMC")
            or b"BMC" in masked or len(starts) != len(ends)):
        return
    cursor = 0
    for start, end in zip(starts, ends):
        if (start.start() and not masked[start.start()-1:start.start()].isspace()
                or not masked[end.start()-1:end.start()].isspace()):
            return
        if not cursor <= start.start() < start.end() < end.start():
            return
        if not _closed(masked[cursor:start.start()]) or not _closed(masked[start.start():end.end()]):
            return
        cursor = end.end()
    return [(a.start(),b.end()) for a,b in zip(starts,ends)]


def _closed(block):
    # Check the final path
    # instruction. Text can span graphics-state operators, check both ends.
    if b"BT" in block or b"ET" in block:
        active = False
        marks = list(_TEXT.finditer(block))
        if len(marks) != block.count(b"BT")+block.count(b"ET"):
            return False
        for match in marks:
            if match.start() and not block[match.start()-1:match.start()].isspace():
                return False
            if (match.group() == b"BT") == active:
                return False
            active = not active
        if active:
            return False
    # Reverse only this block so large runs usually stop at the final paint.
    reverse = block[::-1]
    for match in _LAST.finditer(reverse):
        if not match.start() or reverse[match.start()-1:match.start()].isspace():
            return match.group()[::-1] in (b"n",b"S",b"s",b"f",b"f*",b"F",b"B",b"B*",b"b",b"b*")
    return True


def sparse_preview(pruner, page, resources):
    """Return rebuilt bytes and resources or None to request the full walk."""
    original = page.obj.get("/Contents")
    if not isinstance(original, pikepdf.Stream):
        return None
    data = original.read_bytes()
    parts = _spans(data)
    if not parts or sum(b-a for a,b in parts) < len(data)//2:
        return None
    marker = b"/PC"+uuid4().hex.encode()+b" MP"
    compact = []
    cursor = 0
    for a,b in parts:
        compact.extend((data[cursor:a],marker))
        cursor=b
    compact.append(data[cursor:])
    stream = pruner.pdf.make_stream(b"".join(compact))
    ops, updated = pruner.rewrite(stream, resources)
    chunks = pikepdf.unparse_content_stream(ops).split(marker)
    if len(chunks) != len(parts)+1:
        return None
    output = [chunks[0]]
    for (a,b), chunk in zip(parts,chunks[1:]):
        output.extend((data[a:b], chunk))
    return b"".join(output), updated
