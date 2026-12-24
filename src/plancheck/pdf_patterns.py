"""Identify explicit tiling-pattern fills in PDF content streams."""

from decimal import Decimal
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

def _preview_pattern_digest(pattern):
    # CAD exports can round an otherwise identical curve differently in
    # neighboring pattern resources. Keep paint operators and colors.
    commands = [
        (str(item.operator), tuple(round(float(value), 5) if isinstance(value, Decimal)
                                   else str(value) for value in item.operands))
        for item in pikepdf.parse_content_stream(pattern)
    ]
    return sha256(repr(commands).encode()).hexdigest()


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


def _marked_stroke_pattern(pdf, pattern, highlight_rgb):
    from .pdf_content import instruction

    commands = []
    strokes = False
    uncolored = pattern.get("/PaintType") == 2
    for item in pikepdf.parse_content_stream(pattern):
        op = str(item.operator)
        if uncolored and op in {"f", "F", "f*", "B", "B*", "b", "b*", "Do", "sh", "INLINE IMAGE"}:
            return None
        if op in {"S", "s", "B", "B*", "b", "b*"}:
            commands.append(instruction("RG", *(round(Decimal(c) / 255, 6) for c in highlight_rgb)))
            strokes = True
        commands.append(item)
    if not strokes:
        return None
    clone = pdf.make_stream(pikepdf.unparse_content_stream(commands))
    for key in ("/Type", "/PatternType", "/PaintType", "/TilingType", "/BBox", "/XStep",
                "/YStep", "/Matrix", "/Resources"):
        if key in pattern:
            clone[key] = pattern[key]
    clone.PaintType = 1
    return clone


def tagged_tiling_patterns(pdf, *, serial=False, highlights=frozenset(), highlight_rgb=(230, 0, 0)):
    """Return an in-memory PDF with paint provenance and its pattern signatures."""
    from .pdf_content import instruction

    signatures = {}
    digests = {}
    preview_digests = {}
    cells = {}
    visited = set()

    def register(pattern, safe):
        tag = f"PCPattern{len(signatures)}"
        if pattern.objgen not in digests:
            digests[pattern.objgen] = _pattern_digest(pattern)
            preview_digests[pattern.objgen] = _preview_pattern_digest(pattern)
        matrix = tuple(map(float, pattern.get("/Matrix", (1, 0, 0, 1, 0, 0))))
        bounds = tuple(map(float, pattern.get("/BBox", ())))
        xstep, ystep = float(pattern.get("/XStep", 0)), float(pattern.get("/YStep", 0))
        signature = digests[pattern.objgen], bounds, matrix[:4], xstep, ystep
        if safe and pattern.objgen not in cells:
            cells[pattern.objgen] = _cell_strokes(pattern)
        stroke_cell = cells.get(pattern.objgen) if safe else None
        signatures[tag] = signature, ((bounds, matrix, xstep, ystep, stroke_cell)
                                      if stroke_cell else None), matrix[4:], preview_digests[pattern.objgen]
        return tag

    def rewrite(owner, resources, *, direct=False):
        patterns = resources.get("/Pattern", {})
        output = []
        path_start = None
        selected = None
        selected_paint = None
        color_space = None
        stack = []
        changed = False
        safe = direct
        for item in pikepdf.parse_content_stream(owner):
            op = str(item.operator)
            if op == "q":
                stack.append((selected, selected_paint, color_space, safe))
            elif op == "Q":
                selected, selected_paint, color_space, safe = stack.pop() if stack else (None, None, None, False)
            elif op in {"cm", "gs", "J", "j", "d", "M"}:
                safe = False
            elif op in {"cs", "rg", "g", "k", "sc"}:
                selected = None
                if op == "cs":
                    color_space = item
            elif op == "scn":
                pattern = tiling_pattern(resources, item.operands) if patterns else None
                selected = pattern
                selected_paint = item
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
                    tag = register(pattern, safe)
                    output.insert(path_start, instruction("BMC", pikepdf.Name("/" + tag)))
                    uncolored = pattern.get("/PaintType") == 2
                    marked_pattern = (_marked_stroke_pattern(pdf, pattern, highlight_rgb)
                           if tag in highlights and (not uncolored or color_space is not None) else None)
                    if marked_pattern is not None:
                        if direct:
                            name = owner.add_resource(marked_pattern, pikepdf.Name.Pattern, prefix="PCSelectedHatch")
                        else:
                            form_resources = pikepdf.Dictionary(owner.get("/Resources", resources))
                            form_patterns = pikepdf.Dictionary(form_resources.get("/Pattern", patterns))
                            name = pikepdf.Name("/PCSelectedHatch")
                            while name in form_patterns:
                                name = pikepdf.Name(str(name) + "_")
                            form_patterns[name] = marked_pattern
                            form_resources.Pattern = form_patterns
                            owner.Resources = form_resources
                        paint = [instruction("scn", name)]
                        if uncolored:
                            paint.insert(0, instruction("cs", pikepdf.Name.Pattern))
                        output[path_start + 1:path_start + 1] = paint
                        output.append(item)
                        if uncolored:
                            output.append(color_space)
                        output.append(selected_paint)
                    else:
                        output.append(item)
                    output.append(instruction("EMC"))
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

    if serial and not highlights and len(pdf.pages) == 1:
        page = pdf.pages[0]
        if page.resources.get("/Pattern") and isinstance(page.obj.get("/Contents"), pikepdf.Stream):
            fast = _direct_fills(page)
            if fast is not None:
                source, records = fast
                parts = []
                cursor = 0
                for start, end, pattern, safe in records:
                    tag = register(pattern, safe)
                    parts.extend((source[cursor:start], b"/" + tag.encode("ascii") + b" BMC\n",
                                  source[start:end], b"\nEMC\n"))
                    cursor = end
                parts.append(source[cursor:])
                page.Contents = pdf.make_stream(b"".join(parts))
                buffer = BytesIO()
                pdf.save(buffer)
                return buffer.getvalue(), signatures
    for page in pdf.pages:
        if "/Contents" in page.obj and has_patterns(page.resources, set()):
            rewrite(page, page.resources, direct=True)
    if not signatures:
        return None, signatures
    buffer = BytesIO()
    pdf.save(buffer)
    return buffer.getvalue(), signatures

def _direct_fills(page):
    """Only flat, unambiguous fills. No changes until all resources match."""
    from .preview_native import fills, library
    if not hasattr(library(), "pc_fills"):
        return None
    try:
        for obj in page.resources.get("/XObject", {}).values():
            if obj.get("/Subtype") == pikepdf.Name.Form:
                content = obj.read_bytes()
                if b"scn" in content or b"Do" in content or b"BI" in content:
                    return None
        data = page.Contents.read_bytes()
        records = []
        for a, b, start, end, safe in fills(data) or ():
            name = data[a:b]
            if not name[1:].isalnum() or not (b <= start < end <= len(data)):
                return None
            pattern = tiling_pattern(page.resources, [pikepdf.Name(name.decode("ascii"))])
            if pattern is None:
                return None
            records.append((start, end, pattern, safe))
        if records:
            return data, records
    except (ValueError, TypeError, pikepdf.PdfError):
        return None
    return None
