"""PDF-Ebenen per OCG-Referenz lesen und auf Arbeitskopien anwenden."""

from dataclasses import dataclass

import pikepdf

LayerId = tuple[int, int]
_PATH = {"m", "l", "c", "v", "y", "h", "re"}
_PAINT = {"S", "s", "f", "F", "f*", "B", "B*", "b", "b*"}
_TEXT = {"Tj", "TJ", "'", '"'}


@dataclass(frozen=True)
class PdfLayer:
    key: LayerId
    name: str
    visible: bool


def _groups(pdf):
    properties = pdf.Root.get("/OCProperties")
    groups = properties.get("/OCGs") if isinstance(properties, pikepdf.Dictionary) else None
    return tuple(
        group for group in groups
        if isinstance(group, pikepdf.Dictionary)
        and group.get("/Type") == pikepdf.Name.OCG
    ) if isinstance(groups, pikepdf.Array) else ()


def read_layers(pdf):
    groups = _groups(pdf)
    if not groups:
        return ()
    defaults = pdf.Root.OCProperties.get("/D", pikepdf.Dictionary())
    enabled = {group.objgen for group in defaults.get("/ON", ())}
    disabled = {group.objgen for group in defaults.get("/OFF", ())}
    base_on = defaults.get("/BaseState") != pikepdf.Name.OFF
    return tuple(
        PdfLayer(group.objgen, str(group.Name),
                 group.objgen not in disabled and (base_on or group.objgen in enabled))
        for group in groups if isinstance(group.get("/Name"), pikepdf.String)
    )


def write_layer_preview(source, destination, visibility):
    """Set the default visibility on a preview copy."""
    with pikepdf.open(source) as pdf:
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
        pdf.save(destination)
    return destination


class _LayerPruner:
    def __init__(self, pdf, removed):
        self.pdf = pdf
        self.removed = removed
        self.forms = set()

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

    def rewrite(self, owner, resources):
        properties = resources.get("/Properties", {})
        objects = resources.get("/XObject", {})
        scopes = []
        hidden_depth = 0
        output = []
        path_start = []
        clipping = False
        glyph_visibility = None

        for item in pikepdf.parse_content_stream(owner):
            op = str(item.operator)
            args = item.operands
            if op in ("BDC", "BMC"):
                layer = args[1] if op == "BDC" and args[0] == pikepdf.Name.OC else None
                if isinstance(layer, pikepdf.Name):
                    layer = properties.get(str(layer))
                remove_scope = self.selected(layer)
                scopes.append(remove_scope)
                hidden_depth += remove_scope
                if remove_scope:
                    continue
            elif op == "EMC":
                if not scopes:
                    raise ValueError("Nicht ausgeglichene PDF-Markierung (EMC).")
                remove_scope = scopes.pop()
                hidden_depth -= remove_scope
                if remove_scope:
                    continue

            if op == "Do":
                node = objects.get(str(args[0]))
                if hidden_depth or (node is not None and self.selected(node.get("/OC"))):
                    continue
                if node is not None and node.get("/Subtype") == pikepdf.Name.Form:
                    if node.objgen not in self.forms:
                        child_resources = node.get("/Resources")
                        if child_resources is None:
                            child_resources = resources
                        self.forms.add(node.objgen)
                        node.write(pikepdf.unparse_content_stream(self.rewrite(node, child_resources)))
                        node.Resources = self.filter_resources(child_resources)
            elif op in _TEXT:
                visible = not hidden_depth
                if glyph_visibility is not None and glyph_visibility != visible:
                    raise ValueError("Ein Textblock läuft über die Grenze einer ausgewählten PDF-Ebene.")
                glyph_visibility = visible
                if not visible:
                    continue
            elif op in ("BT", "ET"):
                glyph_visibility = None
            elif op in ("INLINE IMAGE", "sh") and hidden_depth:
                continue
            elif op in _PATH:
                path_start.append(len(output))
            elif op in ("W", "W*"):
                clipping = True
            elif op in _PAINT or op == "n":
                if hidden_depth and op in _PAINT:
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
        if scopes:
            raise ValueError("Nicht abgeschlossene PDF-Ebenenmarkierung.")
        return [item for item in output if item is not None]

    def clean_array(self, values):
        return pikepdf.Array(
            self.clean_array(item) if isinstance(item, pikepdf.Array) else item
            for item in values
            if not self.selected(item)
        )

    def run(self):
        for page in self.pdf.pages:
            resources = page.resources
            if "/Contents" in page.obj:
                page.Contents = self.pdf.make_stream(
                    pikepdf.unparse_content_stream(self.rewrite(page, resources))
                )
            page.Resources = self.filter_resources(resources)
            if "/Annots" in page.obj:
                page.Annots = pikepdf.Array(
                    annot for annot in page.Annots if not self.selected(annot.get("/OC"))
                )
        self.pdf.remove_unreferenced_resources()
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
        if not removed <= {group.objgen for group in _groups(pdf)}:
            raise ValueError("Die ausgewählten PDF-Ebenen haben sich seit dem Laden geändert.")
        _LayerPruner(pdf, removed).run()
        pdf.save(destination)
    return destination
