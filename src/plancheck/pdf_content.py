"""Bearbeitung von Basisinhalten unter Erhalt der PDF-Ressourcen und Operatoren."""

from dataclasses import dataclass, replace

import pikepdf

from .model import Affine
from .pdf_patterns import tiling_pattern

_PATH = {"m", "l", "c", "v", "y", "h", "re"}
_STROKE = {"S", "s", "B", "B*", "b", "b*"}
_FILL = {"f", "F", "f*", "B", "B*", "b", "b*"}
_PAINT = _STROKE | _FILL | {"n"}
_TEXT_SHOW = {"Tj", "TJ", "'", '"'}
PLAN_GRAY = (187 / 255, 187 / 255, 190 / 255)
_DEVICE_SPACE = {"/DeviceGray", "/DeviceRGB", "/DeviceCMYK"}


def instruction(operator, *operands):
    return pikepdf.ContentStreamInstruction(list(operands), pikepdf.Operator(operator))


def _gray(space, operands):
    values = [float(value) for value in operands]
    if space == "/DeviceGray" and len(values) == 1:
        return values[0]
    if space == "/DeviceRGB" and len(values) == 3:
        return sum(component * weight for component, weight in zip(values, (0.2126, 0.7152, 0.0722)))
    if space == "/DeviceCMYK" and len(values) == 4:
        c, m, y, k = values
        return 1 - sum(
            min(1, component + k) * weight
            for component, weight in zip((c, m, y), (0.2126, 0.7152, 0.0722))
        )
    raise ValueError("Ungültige Gerätefarbe")



def _paper_white(space, operands):
    """Recognize white knockout paint, including CAD white rounded to 254/255."""
    values = tuple(float(value) for value in operands)
    threshold = 254 / 255 - 1e-6
    if space in ("/DeviceGray", "/DeviceRGB"):
        return min(values) >= threshold
    if space == "/DeviceCMYK":
        c, m, y, k = values
        return max(c, m, y) + k <= 1 - threshold
    return False


@dataclass(frozen=True)
class _State:
    matrix: Affine = Affine()
    stroke_space: str = "/DeviceGray"
    fill_space: str = "/DeviceGray"
    fill_gray: float | None = 0.0
    patterned_fill: bool = False
    text_render_mode: int = 0


def _path_parts(commands):
    """Return the path's line and curve pieces in a common coordinate space."""
    parts = []
    for op, values, matrix in commands:
        points = [matrix.apply((x, y)) for x, y in zip(values[::2], values[1::2])]
        if op == "m":
            start = cursor = points[0]
            fresh = True
            continue
        if op == "re":
            x, y, width, height = values
            left = [(x, y), (x + width, y), (x + width, y + height), (x, y + height)]
            corners = [matrix.apply(point) for point in left]
            start = cursor = corners[0]
            fresh = True
            parts.extend(
                ("line", a, (b,), index == 0, index == 3)
                for index, (a, b) in enumerate(zip(corners, corners[1:] + corners[:1]))
            )
            continue
        if op == "h":
            if cursor != start:
                parts.append(("line", cursor, (start,), fresh, True))
            elif parts and not fresh:
                kind, origin, end, begins, _ = parts[-1]
                parts[-1] = kind, origin, end, begins, True
            cursor = start
            fresh = True
            continue
        if op == "l":
            parts.append(("line", cursor, tuple(points), fresh, False))
        else:
            if op == "v":
                points.insert(0, cursor)
            elif op == "y":
                points.append(points[-1])
            parts.append(("curve", cursor, tuple(points), fresh, False))
        cursor = points[-1]
        fresh = False
    return parts


def _filtered_stroke(parts, visible, matrix):
    inverse = matrix.inverse()
    output = []
    previous = None
    complete_subpath = False
    for kind, origin, points, starts, closes in parts:
        if starts:
            previous = None
            complete_subpath = True
        if kind not in visible:
            previous = None
            complete_subpath = False
            continue
        if previous != origin:
            output.append(instruction("m", *inverse.apply(origin)))
        if closes and complete_subpath and kind == "line":
            output.append(instruction("h"))
        else:
            coords = [value for point in points for value in inverse.apply(point)]
            output.append(instruction("l" if kind == "line" else "c", *coords))
            if closes and complete_subpath:
                output.append(instruction("h"))
        previous = points[-1]
    return output


class ContentEditor:
    def __init__(self, pdf, mode, hidden):
        self.pdf = pdf
        self.mode = mode
        self.hidden = hidden
        self.warnings = set()
        self._forms = {}
        self._images = {}
        self._active = set()
        self._inline_count = 0

    def rewrite_page(self, page, grouped_paints=None):
        if self.mode == "original" and not self.hidden and not grouped_paints:
            return
        resources = pikepdf.Dictionary(page.resources)
        page.Resources = resources
        try:
            commands = self._rewrite(page, resources, _State(), grouped_paints)
            if self.mode == "gray":
                commands[:0] = [instruction("rg", *PLAN_GRAY), instruction("RG", *PLAN_GRAY)]
            page.Contents = self.pdf.make_stream(pikepdf.unparse_content_stream(commands))
        except (IndexError, UnboundLocalError) as error:
            raise ValueError("Unvollständiger Pfad im PDF-Stream") from error

    def _space(self, resource, resources):
        name = str(resource)
        if name in _DEVICE_SPACE:
            return name
        spaces = resources.get("/ColorSpace", pikepdf.Dictionary())
        resolved = spaces.get(name, resource)
        if isinstance(resolved, pikepdf.Array) and resolved and resolved[0] == pikepdf.Name.Pattern:
            return "/Pattern"
        return str(resolved)

    def _color(self, op, args, state, resources):
        named = {"g": "/DeviceGray", "rg": "/DeviceRGB", "k": "/DeviceCMYK"}
        field = "stroke_space" if op.isupper() else "fill_space"
        if op.lower() in named:
            space = named[op.lower()]
            new_state = replace(state, **{field: space})
            if field == "fill_space":
                new_state = replace(new_state, patterned_fill=False)
        elif op in {"cs", "CS"}:
            space = self._space(args[0], resources)
            updated = replace(state, **{field: space})
            if field == "fill_space":
                updated = replace(updated, patterned_fill=False, fill_gray=0.0 if space in _DEVICE_SPACE else None)
            color = instruction("RG" if op.isupper() else "rg", *PLAN_GRAY) if (
                self.mode == "gray" and space != "/Pattern"
            ) else None
            return color, updated
        elif op in {"sc", "SC", "scn", "SCN"}:
            space = getattr(state, field)
            new_state = state
            if not op.isupper():
                new_state = replace(state, patterned_fill=op == "scn" and tiling_pattern(resources, args) is not None)
        else:
            return None, state
        if self.mode == "original" or space == "/Pattern":
            return None, new_state
        paper_white = (
            space in _DEVICE_SPACE
            and self.mode in {"black", "gray"}
            and _paper_white(space, args)
        )
        if field == "fill_space" and self.mode in {"black", "gray"}:
            fill_gray = (1.0 if paper_white else _gray(space, args)) if space in _DEVICE_SPACE else None
            new_state = replace(new_state, fill_gray=fill_gray)
        if self.mode == "gray":
            color = (1, 1, 1) if paper_white and not op.isupper() else PLAN_GRAY
            return instruction("RG" if op.isupper() else "rg", *color), new_state
        if space not in _DEVICE_SPACE:
            self.warnings.add(f"Farbmodus für Farbraum {space[:100]} nicht angewendet")
            return None, new_state
        gray = float(paper_white) if self.mode == "black" else _gray(space, args)
        return instruction("G" if op.isupper() else "g", min(1, max(0, gray))), new_state

    def _gray_image(self, image, original=None):
        if image.image_mask:
            return None
        try:
            with image.as_pil_image() as decoded:
                pixels = decoded.convert("L")
                if self.mode == "black":
                    pixels = pixels.point(lambda value: 0 if value < 128 else 255)
                stream = self.pdf.make_stream(pixels.tobytes())
                stream.Type = pikepdf.Name.XObject
                stream.Subtype = pikepdf.Name.Image
                stream.Width, stream.Height = pixels.size
                stream.BitsPerComponent = 8
                stream.ColorSpace = pikepdf.Name.DeviceGray
                if original is not None:
                    for key in ("/Interpolate", "/SMask", "/Intent", "/OC"):
                        if key in original:
                            stream[key] = original[key]
                    mask = original.get("/Mask")
                    if isinstance(mask, pikepdf.Stream):
                        stream.Mask = mask
                    elif mask is not None:
                        self.warnings.add("Farbschlüsselmaske eines Bildes unverändert erhalten")
                        return None
                return stream
        except (OSError, ValueError, NotImplementedError, pikepdf.PdfError) as error:
            self.warnings.add(f"Bildfarbmodus nicht angewendet: {error}")
            return None

    def _inline_image(self, image, resources):
        source = self.pdf.make_stream(image.read_raw_bytes())
        for name, value in image.obj.items():
            if name != "/Length":
                source[name] = value
        source.Type = pikepdf.Name.XObject
        source.Subtype = pikepdf.Name.Image
        space = source.get("/ColorSpace")
        if isinstance(space, pikepdf.Name) and str(space) not in _DEVICE_SPACE:
            source.ColorSpace = resources.get("/ColorSpace", pikepdf.Dictionary()).get(str(space), space)
        return self._gray_image(pikepdf.PdfImage(source), source)

    def _xobject(self, obj, resources, state):
        subtype = obj.get("/Subtype")
        if subtype == pikepdf.Name.Image:
            if "image" in self.hidden:
                return None
            if self.mode == "original":
                return obj
            if obj.objgen not in self._images:
                self._images[obj.objgen] = self._gray_image(pikepdf.PdfImage(obj), obj)
            converted = self._images[obj.objgen]
            return obj if converted is None else converted
        if subtype != pikepdf.Name.Form:
            return obj
        if obj.objgen in self._active:
            raise ValueError("Zyklisches Form XObject kann nicht umgeschrieben werden")
        source_resources = obj.get("/Resources")
        inherited = source_resources is None
        if inherited:
            source_resources = resources
        key = (obj.objgen, state.stroke_space, state.fill_space, state.fill_gray, state.patterned_fill)
        if not inherited and key in self._forms:
            return self._forms[key]
        self._active.add(obj.objgen)
        try:
            form_resources = pikepdf.Dictionary(source_resources)
            rewritten = self._rewrite(obj, form_resources, replace(state, matrix=Affine()))
            clone = self.pdf.make_stream(pikepdf.unparse_content_stream(rewritten))
            for name, value in obj.items():
                if name not in ("/Length", "/Filter", "/DecodeParms", "/Resources"):
                    clone[name] = value
            clone.Resources = form_resources
        finally:
            self._active.remove(obj.objgen)
        if not inherited:
            self._forms[key] = clone
        return clone

    def _paint(self, block, commands, op, clipped, state):
        matrix = state.matrix
        stroke = op in _STROKE
        fill = op in _FILL and ("hatch" if state.patterned_fill else "area") not in self.hidden
        visible = {"line", "curve"} - self.hidden
        if not ({"line", "curve"} & self.hidden) or not stroke:
            kinds = set()
        else:
            kinds = {
                "curve" if name in {"c", "v", "y"} else "line"
                for name, _, _ in commands if name != "m"
            }
            if op in {"s", "b", "b*"}:
                kinds.add("line")
        evenodd = "*" if "*" in op else ""
        close = op in {"s", "b", "b*"}
        fill_color = []
        restore_color = []
        if fill and self.mode in {"black", "gray"} and state.fill_gray is not None:
            shade = state.fill_gray
            if self.mode == "gray":
                shade = max(max(PLAN_GRAY), (shade + 1) / 2)
                restore_color = [instruction("rg", *((1, 1, 1) if state.fill_gray == 1 else PLAN_GRAY))]
            else:
                restore_color = [instruction("g", float(state.fill_gray == 1))]
            fill_color = [instruction("g", shade)]
        if kinds & visible and kinds - visible:
            filtered_commands = commands
            if close:
                filtered_commands = [*commands, ("h", [], matrix)]
            stroke_parts = _filtered_stroke(_path_parts(filtered_commands), visible, matrix)
            clip_operators = [item for item in block if str(item.operator) in {"W", "W*"}]
            if clip_operators:
                block = [item for item in block if str(item.operator) not in {"W", "W*"}]
            result = [
                *block, *fill_color, instruction(f"f{evenodd}" if fill else "n"),
                *restore_color, *stroke_parts, instruction("S"),
            ]
            if clip_operators:
                clip_path = _filtered_stroke(_path_parts(commands), {"line", "curve"}, matrix)
                result.extend([*clip_path, *clip_operators, instruction("n")])
            return result
        if not visible or (kinds and not kinds & visible):
            stroke = False
        if stroke and fill:
            operator = ("b" if close else "B") + evenodd
        elif fill:
            operator = f"f{evenodd}"
        elif stroke:
            operator = "s" if close else "S"
        else:
            operator = "n"
        if operator == "n" and not clipped:
            return [item for item in block if str(item.operator) not in _PATH]
        return [*block, *fill_color, instruction(operator), *restore_color]

    def _rewrite(self, stream, resources, state, grouped_paints=None):
        grouped_paints = grouped_paints or {}
        output = []
        path = []
        commands = []
        stack = []
        clipped = False
        original_objects = resources.get("/XObject", pikepdf.Dictionary())
        objects = pikepdf.Dictionary(original_objects)
        # Install the dictionary only after traversal, so inherited resources are stable.
        names = {}
        for number, item in enumerate(pikepdf.parse_content_stream(stream)):
            op = str(item.operator)
            args = list(item.operands)
            target = path if commands else output
            if op in _PATH:
                commands.append((op, [float(value) for value in args], state.matrix))
                path.append(item)
                continue
            if op in _PAINT and commands:
                if number in grouped_paints:
                    output.extend(path)
                    kind = grouped_paints[number]
                    output.append(instruction("n") if kind == "frame" or kind in self.hidden else item)
                else:
                    output.extend(self._paint(path, commands, op, clipped, state))
                path, commands, clipped = [], [], False
                continue
            if op in {"W", "W*"} and commands:
                clipped = True
            if op == "q":
                stack.append(state)
            elif op == "Q":
                if stack:
                    state = stack.pop()
            elif op == "cm":
                state = replace(state, matrix=state.matrix.compose(Affine(*map(float, args))))
            if op == "Tr":
                state = replace(state, text_render_mode=int(args[0]))
            if op in _TEXT_SHOW:
                if number in grouped_paints:
                    if grouped_paints[number] in self.hidden:
                        target.extend((instruction("Tr", 3), item, instruction("Tr", state.text_render_mode)))
                        continue
                elif "text" in self.hidden:
                    continue
            if op == "Do":
                name = str(args[0])
                obj = original_objects.get(name)
                if obj is None:
                    raise ValueError(f"Unbekanntes PDF-XObject {name}")
                key = name, state.stroke_space, state.fill_space, state.fill_gray, state.patterned_fill
                if key not in names:
                    clone = self._xobject(obj, resources, state)
                    if clone is None:
                        names[key] = None
                    elif clone.objgen == obj.objgen:
                        names[key] = name
                    else:
                        new_name = self._resource_name(objects)
                        objects[new_name] = clone
                        names[key] = new_name
                if names[key] is not None:
                    target.append(instruction("Do", pikepdf.Name(names[key])))
                continue
            if op == "sh" and self.mode != "original":
                self.warnings.add("Farbmodus für PDF-Schattierung nicht angewendet")
            if op == "INLINE IMAGE":
                if "image" in self.hidden:
                    continue
                if self.mode != "original":
                    clone = self._inline_image(args[0], resources)
                    if clone is not None:
                        new_name = self._resource_name(objects)
                        objects[new_name] = clone
                        target.append(instruction("Do", pikepdf.Name(new_name)))
                        continue
            replacement, state = self._color(op, args, state, resources)
            target.append(item if replacement is None else replacement)
        output.extend(path)
        if objects:
            # Keep only called XObjects. Unused original images/forms would otherwise
            # remain embedded even when their visible occurrences have been filtered.
            used = {
                str(item.operands[0])
                for item in output if str(item.operator) == "Do"
            }
            resources.XObject = pikepdf.Dictionary({name: objects[name] for name in used})
        return output

    def _resource_name(self, objects):
        while True:
            self._inline_count += 1
            name = f"/PCX{self._inline_count}"
            if name not in objects:
                return name
