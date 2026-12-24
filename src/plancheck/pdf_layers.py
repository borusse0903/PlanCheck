"""PDF-Ebenen per OCG-Referenz lesen und auf Arbeitskopien anwenden."""

from contextlib import nullcontext
from dataclasses import dataclass

import re
import zlib

import pikepdf

from .plan_frame import FRAME_MARK, detach_frames

LayerId = tuple[int, int]
UNASSIGNED_LAYER: LayerId = (-1, 0)
_PATH = {"m", "l", "c", "v", "y", "h", "re"}
_PAINT = {"S", "s", "f", "F", "f*", "B", "B*", "b", "b*"}
_TEXT = {"Tj", "TJ", "'", '"'}


@dataclass(frozen=True)
class PdfLayer:
    key: LayerId
    name: str
    visible: bool

    @property
    def filter_key(self):
        return None if self.key == UNASSIGNED_LAYER else self.name


def _groups(pdf):
    properties = pdf.Root.get("/OCProperties")
    groups = properties.get("/OCGs") if isinstance(properties, pikepdf.Dictionary) else None
    return tuple(
        group for group in groups
        if isinstance(group, pikepdf.Dictionary)
        and group.get("/Type") == pikepdf.Name.OCG
    ) if isinstance(groups, pikepdf.Array) else ()


def read_layers(pdf, *, include_unassigned=False):
    groups = _groups(pdf)
    layers = ()
    if groups:
        defaults = pdf.Root.OCProperties.get("/D", pikepdf.Dictionary())
        enabled = {group.objgen for group in defaults.get("/ON", ())}
        disabled = {group.objgen for group in defaults.get("/OFF", ())}
        base_on = defaults.get("/BaseState") != pikepdf.Name.OFF
        layers = tuple(
            PdfLayer(group.objgen, str(group.Name),
                     group.objgen not in disabled and (base_on or group.objgen in enabled))
            for group in groups if isinstance(group.get("/Name"), pikepdf.String)
        )
    if include_unassigned and _has_unassigned_content(pdf):
        layers += (PdfLayer(UNASSIGNED_LAYER, "Ohne Ebenenzuordnung", True),)
    return layers


def _marked_instructions(owner, resources, *, operators=""):
    properties = resources.get("/Properties", {})
    active = 0
    stack = []
    for item in pikepdf.parse_content_stream(owner, operators=operators):
        op = str(item.operator)
        layer = None
        if op in ("BDC", "BMC"):
            optional = op == "BDC" and item.operands[0] == pikepdf.Name.OC
            protected = op == "BMC" and str(item.operands[0]) == "/" + FRAME_MARK
            if optional:
                layer = item.operands[1]
                if isinstance(layer, pikepdf.Name):
                    layer = properties.get(str(layer))
            stack.append((optional or protected, layer))
            active += optional or protected
        elif op == "EMC":
            if not stack:
                raise ValueError("Nicht ausgeglichene PDF-Markierung (EMC).")
            optional, layer = stack.pop()
            active -= optional
        yield item, op, layer, bool(active)
    if stack:
        raise ValueError("Nicht abgeschlossene PDF-Ebenenmarkierung.")


# Only a positive witness is decisive. Never interpret a partial token,
# string contents as operators, a comment, marked content, an image or a nested stream.
_FIRST_TEXT = re.compile(rb"\((?:[^()\\]++|\\[\s\S])*+\)[ \t\r\n\f]++Tj(?=[ \t\r\n\f])")
_PLAIN = re.compile(rb"(?:[-+.0-9]+|/[a-zA-Z0-9]+|[a-zA-Z]+\*?)(?=[ \t\r\n\f])")
_SAFE = set("q Q cm i w J j M gs g G rg RG k K W W* n Tc Tz Tf Tm BT Td".split()) | _PATH


def _free_paint_prefix(pdf):
    if not len(pdf.pages):
        return False
    stream = pdf.pages[0].obj.get("/Contents")
    if isinstance(stream, pikepdf.Array) and len(stream):
        stream = stream[0]
    if not isinstance(stream, pikepdf.Stream) or "/F" in stream:
        return False
    try:
        # Avoid inflating a complete CAD sheet just to read the first path.
        if stream.get("/Filter") != pikepdf.Name.FlateDecode or "/DecodeParms" in stream:
            return False
        data = zlib.decompressobj().decompress(stream.read_raw_bytes(), 8192)
    except (pikepdf.PdfError, zlib.error):
        return False
    pos = 0
    while pos < len(data):
        if data[pos] in b" \t\r\n\f":
            pos += 1
            continue
        if data[pos] == 40:
            return bool(_FIRST_TEXT.match(data, pos))
        token = _PLAIN.match(data, pos)
        if not token:
            return False
        pos = token.end()
        name = token.group().decode("ascii")
        if name in _PAINT:
            return True
        if name not in _SAFE and name[0] not in "/-+.0123456789":
            return False
    return False


def _has_unassigned_content(pdf):
    if _free_paint_prefix(pdf):
        return True
    # Keep marked-content nesting, inline images and every paint kind.
    operators = " ".join(sorted(_PAINT | _TEXT | {"BDC", "BMC", "EMC", "Do", "sh", "BI", "ID", "EI"}))
    visited = set()

    def visit(owner, resources):
        objects = resources.get("/XObject", {})
        for item, op, _, assigned in _marked_instructions(owner, resources, operators=operators):
            if assigned:
                continue
            if op in _PAINT or op in _TEXT or op in ("INLINE IMAGE", "sh"):
                return True
            if op != "Do":
                continue
            node = objects.get(str(item.operands[0]))
            if node is None or "/OC" in node:
                continue
            if node.get("/Subtype") != pikepdf.Name.Form:
                return True
            if node.objgen not in visited:
                visited.add(node.objgen)
                if visit(node, node.get("/Resources", resources)):
                    return True
        return False

    for page in pdf.pages:
        for annotation in page.get("/Annots", ()):
            if "/OC" not in annotation and not int(annotation.get("/F", 0)) & (1 | 2 | 32):
                return True
        if "/Contents" in page.obj and visit(page, page.resources):
            return True
    return False


def write_layer_preview(source, destination, visibility, highlighted=frozenset(), plan_mode="original",
                        *, protect_frame=True, prepared=None, white_preview=None):
    """Set optional-content visibility and highlight on a preview copy."""
    with (pikepdf.open(source) if prepared is None else nullcontext(prepared)) as pdf:
        if protect_frame:
            detach_frames(pdf, source)
        if visibility.get(UNASSIGNED_LAYER) is False:
            _LayerPruner(pdf, {UNASSIGNED_LAYER}).run()
        visibility = {key: active for key, active in visibility.items() if key != UNASSIGNED_LAYER}
        if visibility:
            groups = {group.objgen: group for group in _groups(pdf)}
            properties = pdf.Root.OCProperties
            defaults = properties.get("/D", pikepdf.Dictionary())
            for key, state in (("/ON", True), ("/OFF", False)):
                values = [group for group in defaults.get(key, ()) if group.objgen not in visibility]
                values.extend(groups[key] for key, active in visibility.items() if active == state)
                defaults[key] = pikepdf.Array(values)
            for entry in defaults.get("/AS", ()):
                if "/OCGs" in entry:
                    entry.OCGs = pikepdf.Array(
                        group for group in entry.OCGs if group.objgen not in visibility
                    )
                else:
                    entry.OCGs = pikepdf.Array(group for key, group in groups.items() if key not in visibility)
            properties.D = defaults
        if plan_mode != "original":
            from .pdf_content import ContentEditor

            editor = ContentEditor(pdf, plan_mode, frozenset())
            for page in pdf.pages:
                if "/Contents" in page.obj:
                    editor.rewrite_page(page)
        if highlighted:
            from .pdf_layer_highlight import LayerHighlighter

            painter = LayerHighlighter(pdf, highlighted)
            painter.run()
        pdf.save(destination)
        if highlighted and white_preview is not None:
            painter.switch_to_white()
            pdf.save(white_preview)
    return destination


class _LayerPruner:
    def __init__(self, pdf, removed):
        self.pdf = pdf
        self.removed = removed - {UNASSIGNED_LAYER}
        self.drop_unassigned = UNASSIGNED_LAYER in removed
        self.active_forms = set()
        self.forms = {}

    def selected(self, node):
        if not isinstance(node, pikepdf.Dictionary):
            return False
        kind = node.get("/Type")
        if kind == pikepdf.Name.OCG:
            return node.objgen in self.removed
        if kind == pikepdf.Name.OCMD:
            layers = node.get("/OCGs")
            if self.references_removed(layers) or self.references_removed(node.get("/VE")):
                raise ValueError("Die Auswahl betrifft eine zusammengesetzte PDF-Ebenenregel (OCMD).")
        return False

    def references_removed(self, node):
        if isinstance(node, pikepdf.Array):
            return any(self.references_removed(item) for item in node)
        return isinstance(node, pikepdf.Dictionary) and node.objgen in self.removed

    def filter_resources(self, resources):
        result = pikepdf.Dictionary(resources)
        if "/Properties" in resources:
            result.Properties = pikepdf.Dictionary({
                name: value for name, value in resources.Properties.items() if not self.selected(value)
            })
        return result

    def form_variant(self, node, resources, assigned):
        own_resources = node.get("/Resources")
        child_resources = resources if own_resources is None else own_resources
        key = (node.objgen, assigned)
        if own_resources is not None and key in self.forms:
            return self.forms[key]
        if node.objgen in self.active_forms:
            raise ValueError("Zyklisches Form XObject bei der Ebenenfilterung.")
        self.active_forms.add(node.objgen)
        try:
            stream, updated_resources = self.rewrite(node, child_resources, assigned)
            clone = self.pdf.make_stream(pikepdf.unparse_content_stream(stream))
            for name, value in node.items():
                if name not in ("/Length", "/Filter", "/DecodeParms", "/Resources"):
                    clone[name] = value
            clone.Resources = updated_resources
        finally:
            self.active_forms.remove(node.objgen)
        if own_resources is not None:
            self.forms[key] = clone
        return clone

    def rewrite(self, owner, resources, inherited_assignment=False):
        objects = resources.get("/XObject", {})
        replacements = pikepdf.Dictionary(objects) if objects else pikepdf.Dictionary()
        aliases = {}
        hidden_depth = 0
        output = []
        path_start = []
        clipping = False
        glyph_visibility = None

        for item, op, layer, assigned in _marked_instructions(owner, resources):
            if op == "BDC" and self.selected(layer):
                hidden_depth += 1
                continue
            if op == "EMC" and self.selected(layer):
                hidden_depth -= 1
                continue

            in_layer = assigned or inherited_assignment
            hidden = hidden_depth or (self.drop_unassigned and not in_layer)
            if op == "Do":
                name = str(item.operands[0])
                node = objects.get(name)
                if hidden_depth or (node is not None and self.selected(node.get("/OC"))):
                    continue
                assigned_object = in_layer or (node is not None and "/OC" in node)
                if node is not None and node.get("/Subtype") == pikepdf.Name.Form:
                    key = (name, assigned_object)
                    if key not in aliases:
                        clone = self.form_variant(node, resources, assigned_object)
                        index = len(replacements)
                        while f"/PCLayer{index}" in replacements:
                            index += 1
                        alias = pikepdf.Name(f"/PCLayer{index}")
                        replacements[str(alias)] = clone
                        aliases[key] = alias
                    item = pikepdf.ContentStreamInstruction([aliases[key]], pikepdf.Operator("Do"))
                elif self.drop_unassigned and not assigned_object:
                    continue
            elif op in _TEXT:
                visible = not hidden
                if glyph_visibility is not None and glyph_visibility != visible:
                    raise ValueError("Ein Textblock läuft über die Grenze einer ausgewählten PDF-Ebene.")
                glyph_visibility = visible
                if not visible:
                    continue
            elif op in ("BT", "ET"):
                glyph_visibility = None
            elif op in ("INLINE IMAGE", "sh") and hidden:
                continue
            elif op in _PATH:
                path_start.append(len(output))
            elif op in ("W", "W*"):
                clipping = True
            elif op in _PAINT or op == "n":
                if hidden and op in _PAINT:
                    if clipping:
                        item = pikepdf.ContentStreamInstruction([], pikepdf.Operator("n"))
                    else:
                        for index in path_start:
                            output[index] = None
                        path_start.clear()
                        continue
                path_start.clear()
                clipping = False
            output.append(item)
        updated_resources = self.filter_resources(resources)
        if replacements:
            updated_resources.XObject = replacements
        return [item for item in output if item is not None], updated_resources


    def clean_array(self, values):
        return pikepdf.Array(
            self.clean_array(item) if isinstance(item, pikepdf.Array) else item
            for item in values
            if not self.selected(item)
        )

    def run(self, *, preview=False):
        sparse_only = preview and self.drop_unassigned and not self.removed
        for page in self.pdf.pages:
            resources = page.resources
            if "/Contents" in page.obj:
                result = None
                if preview and self.drop_unassigned and not self.removed:
                    from .preview_filter import sparse_preview
                    result = sparse_preview(self, page, resources)
                if result is None:
                    sparse_only = False
                    stream, resources = self.rewrite(page, resources)
                    data = pikepdf.unparse_content_stream(stream)
                else:
                    data, resources = result
                if preview:
                    from .preview_strokes import preview_stream
                    page.Contents = preview_stream(self.pdf, data)
                else:
                    page.Contents = self.pdf.make_stream(data)
            page.Resources = resources
            if "/Annots" in page.obj:
                page.Annots = pikepdf.Array(
                    annot for annot in page.Annots
                    if not self.selected(annot.get("/OC"))
                    and (not self.drop_unassigned or "/OC" in annot)
                )
        # Sweeping every operator again defeats the sparse pass. Keep unused
        # resource references only in the bounded private preview, never export.
        if not sparse_only:
            self.pdf.remove_unreferenced_resources()
        if not self.removed:
            return
        properties = self.pdf.Root.OCProperties
        properties.OCGs = self.clean_array(properties.OCGs)
        configurations = [properties.get("/D", pikepdf.Dictionary()), *properties.get("/Configs", ())]
        for config in configurations:
            for key in ("/ON", "/OFF", "/Order", "/Locked", "/RBGroups"):
                if key in config:
                    config[key] = self.clean_array(config[key])
            for entry in config.get("/AS", ()):
                if "/OCGs" in entry:
                    entry.OCGs = self.clean_array(entry.OCGs)


def write_without_layers(source, destination, removed):
    """Remove paint and optional-content entries for selected groups on a copy."""
    if not removed:
        return source
    with pikepdf.open(source) as pdf:
        if not removed <= ({group.objgen for group in _groups(pdf)} | {UNASSIGNED_LAYER}):
            raise ValueError("Die ausgewählten PDF-Ebenen haben sich seit dem Laden geändert.")
        detach_frames(pdf, source)
        _LayerPruner(pdf, removed).run()
        pdf.save(destination)
    return destination
