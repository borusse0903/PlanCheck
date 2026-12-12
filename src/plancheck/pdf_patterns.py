"""Identify explicit tiling-pattern fills in PDF content streams."""

from hashlib import sha256
from io import BytesIO

import pikepdf

_COLOR_OPERATORS = {"g", "G", "rg", "RG", "k", "K", "cs", "CS", "sc", "SC", "scn", "SCN"}

def _pattern_digest(pattern):
    commands = [
        item for item in pikepdf.parse_content_stream(pattern)
        if str(item.operator) not in _COLOR_OPERATORS
        # Preserve nested patterns, which can change the hatch structure.
        or (str(item.operator) in {"scn", "SCN"} and item.operands
            and isinstance(item.operands[-1], pikepdf.Name))
    ]
    return sha256(pikepdf.unparse_content_stream(commands)).hexdigest()

def tiling_pattern(resources, operands):
    if not operands or not isinstance(operands[-1], pikepdf.Name):
        return None
    pattern = resources.get("/Pattern", {}).get(str(operands[-1]))
    if isinstance(pattern, pikepdf.Stream) and pattern.get("/PatternType") == 1:
        return pattern
    return None


def _cell_strokes(pattern):
    """Read only opaque solid polylines with an explicit positive stroke width."""
    if pattern.get("/PaintType") != 1:
        return None
    finished = []
    paths = []
    width, cap, join = None, 0, 0
    for args, operator in pikepdf.parse_content_stream(pattern):
        op = str(operator)
        if op == "m" and len(args) == 2:
            paths.append([tuple(map(float, args))])
        elif op == "l" and paths and len(args) == 2:
            paths[-1].append(tuple(map(float, args)))
        elif op == "w" and len(args) == 1:
            width = float(args[0])
        elif op == "J" and len(args) == 1 and args[0] in (0, 1, 2):
            cap = int(args[0])
        elif op == "j" and len(args) == 1 and args[0] in (0, 1, 2):
            join = int(args[0])
        elif op == "S" and paths and width and width > 0 and all(len(p) >= 2 for p in paths):
            finished.extend((tuple(points), width, cap, join) for points in paths)
            paths = []
        elif op not in {"G", "RG", "K"}:
            return None
    return tuple(finished) if finished and not paths else None


def tagged_tiling_patterns(pdf):
    """Return an in-memory PDF with paint provenance and its pattern signatures."""
    from .pdf_content import instruction

    signatures = {}
    digests = {}
    cells = {}
    visited = set()

    def rewrite(owner, resources, *, direct=False):
        patterns = resources.get("/Pattern", {})
        output = []
        path_start = None
        selected = None
        stack = []
        changed = False
        safe = direct
        for item in pikepdf.parse_content_stream(owner):
            op = str(item.operator)
            if op == "q":
                stack.append((selected, safe))
            elif op == "Q":
                selected, safe = stack.pop() if stack else (None, False)
            elif op in {"cm", "gs", "J", "j", "d", "M"}:
                safe = False
            elif op in {"cs", "rg", "g", "k", "sc"}:
                selected = None
            elif op == "scn":
                pattern = tiling_pattern(resources, item.operands) if patterns else None
                selected = pattern
            elif op == "Do":
                form = resources.get("/XObject", {}).get(str(item.operands[0]))
                if form is not None and form.get("/Subtype") == pikepdf.Name.Form and form.objgen not in visited:
                    visited.add(form.objgen)
                    rewrite(form, form.get("/Resources", resources))
            if op in {"m", "re"} and path_start is None:
                path_start = len(output)
            if op in {"f", "F", "f*", "B", "B*", "b", "b*", "S", "s", "n"}:
                if path_start is not None and selected is not None and op not in {"S", "s", "n"}:
                    pattern = selected
                    tag = f"PCPattern{len(signatures)}"
                    if pattern.objgen not in digests:
                        digests[pattern.objgen] = _pattern_digest(pattern)
                    matrix = tuple(map(float, pattern.get("/Matrix", (1, 0, 0, 1, 0, 0))))
                    bounds = tuple(map(float, pattern.get("/BBox", ())))
                    xstep, ystep = float(pattern.get("/XStep", 0)), float(pattern.get("/YStep", 0))
                    signature = digests[pattern.objgen], bounds, matrix[:4], xstep, ystep
                    if safe and pattern.objgen not in cells:
                        cells[pattern.objgen] = _cell_strokes(pattern)
                    stroke_cell = cells.get(pattern.objgen) if safe else None
                    signatures[tag] = signature, ((bounds, matrix, xstep, ystep, stroke_cell)
                                                  if stroke_cell else None)
                    output.insert(path_start, instruction("BMC", pikepdf.Name("/" + tag)))
                    output.extend((item, instruction("EMC")))
                    path_start = None
                    changed = True
                    continue
                path_start = None
            output.append(item)
        if changed:
            data = pikepdf.unparse_content_stream(output)
            if isinstance(owner, pikepdf.Page):
                owner.Contents = pdf.make_stream(data)
            else:
                owner.write(data)

    def has_patterns(resources, seen):
        if resources.get("/Pattern"):
            return True
        for form in resources.get("/XObject", {}).values():
            if form.get("/Subtype") == pikepdf.Name.Form and form.objgen not in seen:
                seen.add(form.objgen)
                if has_patterns(form.get("/Resources", resources), seen):
                    return True
        return False

    for page in pdf.pages:
        if "/Contents" in page.obj and has_patterns(page.resources, set()):
            rewrite(page, page.resources, direct=True)
    if not signatures:
        return None, signatures
    buffer = BytesIO()
    pdf.save(buffer)
    return buffer.getvalue(), signatures
