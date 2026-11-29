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


def tagged_tiling_patterns(pdf):
    """Return an in-memory PDF with paint provenance and its pattern signatures."""
    from .pdf_content import instruction

    signatures = {}
    digests = {}
    visited = set()

    def rewrite(owner, resources):
        patterns = resources.get("/Pattern", {})
        output = []
        path_start = None
        selected = None
        stack = []
        changed = False
        for item in pikepdf.parse_content_stream(owner):
            op = str(item.operator)
            if op == "q":
                stack.append(selected)
            elif op == "Q":
                selected = stack.pop() if stack else None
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
                    signatures[tag] = (
                        digests[pattern.objgen],
                        tuple(map(float, pattern.get("/BBox", ()))),
                        tuple(map(float, pattern.get("/Matrix", (1, 0, 0, 1, 0, 0))))[:4],
                        float(pattern.get("/XStep", 0)), float(pattern.get("/YStep", 0)),
                    )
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
            rewrite(page, page.resources)
    if not signatures:
        return None, signatures
    buffer = BytesIO()
    pdf.save(buffer)
    return buffer.getvalue(), signatures
