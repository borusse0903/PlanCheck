"""Recolour selected optional content on temporary preview PDFs."""

import pikepdf

from .pdf_content import instruction
from .pdf_layers import UNASSIGNED_LAYER, _marked_instructions, _PAINT, _TEXT

HIGHLIGHT_RED = "#e60000"
_RGB = (230 / 255, 0, 0)
_COLOUR_SPACES = {"cs", "CS"}
_DEVICE_COLOURS = {"g", "G", "rg", "RG", "k", "K"}
_SPACE_COLOURS = {"sc", "SC", "scn", "SCN"}
_DEFAULT = ((instruction("g", 0),), (instruction("G", 0),))
_RED = (instruction("rg", *_RGB), instruction("RG", *_RGB))


class LayerHighlighter:
    def __init__(self, pdf, selected):
        self.pdf = pdf
        self.selected = selected
        self.forms = {}
        self.white_streams = []
        self.active = set()

    def _matches(self, node):
        if isinstance(node, pikepdf.Dictionary):
            if node.get("/Type") == pikepdf.Name.OCG:
                return node.objgen in self.selected
            if node.get("/Type") == pikepdf.Name.OCMD:
                return self._matches(node.get("/OCGs")) or self._matches(node.get("/VE"))
        if isinstance(node, pikepdf.Array):
            return any(self._matches(item) for item in node)
        return False

    def _stream(self, commands):
        stream = self.pdf.make_stream(pikepdf.unparse_content_stream(commands))
        # Match only commands inserted by this highlighter, never source colours.
        white = [instruction("g", 1) if item is _RED[0] else
                 instruction("G", 1) if item is _RED[1] else item for item in commands]
        if any(a is not b for a, b in zip(commands, white)):
            self.white_streams.append((stream, pikepdf.unparse_content_stream(white)))
        return stream

    def switch_to_white(self):
        for stream, data in self.white_streams:
            stream.write(data)

    def run(self):
        for page in self.pdf.pages:
            if "/Contents" in page.obj:
                commands, resources = self._rewrite(page, page.resources, False, False, _DEFAULT)
                page.Contents = self._stream(commands)
                page.Resources = resources

    def _form(self, node, resources, assigned, selected, colours):
        own = node.get("/Resources")
        key = (node.objgen, assigned, selected, pikepdf.unparse_content_stream(sum(colours, ())))
        if own is not None and key in self.forms:
            return self.forms[key]
        if node.objgen in self.active:
            raise ValueError("Zyklisches Form XObject in der Ebenenvorschau.")
        self.active.add(node.objgen)
        try:
            commands, updated = self._rewrite(node, resources if own is None else own, assigned, selected, colours)
            clone = self._stream(commands)
            for name, value in node.items():
                if name not in ("/Length", "/Filter", "/DecodeParms", "/Resources"):
                    clone[name] = value
            clone.Resources = updated
        finally:
            self.active.remove(node.objgen)
        if own is not None:
            self.forms[key] = clone
        return clone

    def _image_tint(self, item, resources, objects=None):
        # An isolated alpha mask retains image transparency without decoding the image.
        mask = self.pdf.make_stream(pikepdf.unparse_content_stream([item]))
        mask.Type = pikepdf.Name.XObject
        mask.Subtype = pikepdf.Name.Form
        mask.BBox = pikepdf.Array([0, 0, 1, 1])
        mask.Group = pikepdf.Dictionary(S=pikepdf.Name.Transparency, I=True, CS=pikepdf.Name.DeviceRGB)
        mask.Resources = pikepdf.Dictionary()
        if "/ColorSpace" in resources:
            mask.Resources.ColorSpace = resources.ColorSpace
        if objects:
            mask.Resources.XObject = objects
        return pikepdf.Dictionary(SMask=pikepdf.Dictionary(S=pikepdf.Name.Alpha, G=mask))

    def _rewrite(self, owner, resources, inherited, selected, colours):
        resources = pikepdf.Dictionary(resources)
        objects = pikepdf.Dictionary(resources.get("/XObject", {}))
        states = pikepdf.Dictionary(resources.get("/ExtGState", {}))
        aliases = {}
        masks = {}
        stack = []
        marked = []
        output = []
        for item, op, layer, assigned in _marked_instructions(owner, resources):
            if op in ("BDC", "BMC"):
                marked.append(selected)
                selected = selected or self._matches(layer)
            elif op == "EMC":
                selected = marked.pop()
            elif op == "q":
                stack.append(colours)
            elif op == "Q" and stack:
                colours = stack.pop()
            elif op in _COLOUR_SPACES | _DEVICE_COLOURS | _SPACE_COLOURS:
                index = int(op.isupper())
                previous = colours[index]
                retained = previous[:1] if op in _SPACE_COLOURS and str(previous[0].operator) in _COLOUR_SPACES else ()
                new = retained + (item,)
                colours = (colours[0], new) if index else (new, colours[1])

            in_layer = inherited or assigned
            highlight = selected or (not in_layer and UNASSIGNED_LAYER in self.selected)
            if highlight and op in _PAINT | _TEXT:
                output.extend((*_RED, item, *sum(colours, ())))
                continue
            if op == "Do":
                name = str(item.operands[0])
                node = objects.get(name)
                if node is not None:
                    optional = node.get("/OC")
                    object_assigned = in_layer or optional is not None
                    object_selected = selected or self._matches(optional)
                    if node.get("/Subtype") == pikepdf.Name.Form:
                        key = (name, object_assigned, object_selected, pikepdf.unparse_content_stream(sum(colours, ())))
                        if key not in aliases:
                            alias = self._name(objects)
                            objects[str(alias)] = self._form(node, resources, object_assigned, object_selected, colours)
                            aliases[key] = alias
                        item = instruction("Do", aliases[key])
                    elif node.get("/Subtype") == pikepdf.Name.Image and (
                        object_selected or (not object_assigned and UNASSIGNED_LAYER in self.selected)
                    ):
                        if name not in masks:
                            alias = self._name(states)
                            states[str(alias)] = self._image_tint(item, resources, pikepdf.Dictionary({name: node}))
                            masks[name] = alias
                        output.extend(self._paint_mask(masks[name]))
                        continue
            if highlight and op == "INLINE IMAGE":
                alias = self._name(states)
                states[str(alias)] = self._image_tint(item, resources)
                output.extend(self._paint_mask(alias))
                continue
            output.append(item)
        if objects:
            resources.XObject = objects
        if states:
            resources.ExtGState = states
        return output, resources

    @staticmethod
    def _paint_mask(name):
        return (instruction("q"), instruction("gs", name), _RED[0],
                instruction("re", 0, 0, 1, 1), instruction("f"), instruction("Q"))

    @staticmethod
    def _name(resources):
        index = len(resources)
        while f"/PCHighlight{index}" in resources:
            index += 1
        return pikepdf.Name(f"/PCHighlight{index}")
