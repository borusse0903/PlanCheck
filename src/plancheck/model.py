"""PDF-unabhängiges Modell für Analyse, Vergleich und Ausgabe."""

from dataclasses import dataclass, field
from typing import Literal

Point = tuple[float, float]
Bounds = tuple[float, float, float, float]
Color = tuple[int, int, int, int]


@dataclass(slots=True, frozen=True)
class Affine:
    a: float = 1
    b: float = 0
    c: float = 0
    d: float = 1
    e: float = 0
    f: float = 0

    def apply(self, point: Point) -> Point:
        x, y = point
        return self.a * x + self.c * y + self.e, self.b * x + self.d * y + self.f

    def compose(self, inner: "Affine") -> "Affine":
        e, f = self.apply((inner.e, inner.f))
        return Affine(
            self.a * inner.a + self.c * inner.b,
            self.b * inner.a + self.d * inner.b,
            self.a * inner.c + self.c * inner.d,
            self.b * inner.c + self.d * inner.d,
            e,
            f,
        )

    def inverse(self) -> "Affine":
        determinant = self.a * self.d - self.b * self.c
        if not determinant:
            raise ValueError("Singuläre PDF-Transformation")
        return Affine(
            self.d / determinant, -self.b / determinant,
            -self.c / determinant, self.a / determinant,
            (self.c * self.f - self.d * self.e) / determinant,
            (self.b * self.e - self.a * self.f) / determinant,
        )

    def bounds(self, box: Bounds) -> Bounds:
        left, bottom, right, top = box
        return bounds_of(tuple(self.apply(point) for point in (
            (left, bottom), (left, top), (right, bottom), (right, top),
        )))


def bounds_of(points: tuple[Point, ...]) -> Bounds:
    xs, ys = zip(*points)
    return min(xs), min(ys), max(xs), max(ys)


@dataclass(slots=True, frozen=True)
class Style:
    stroke_rgba: Color | None = None
    fill_rgba: Color | None = None
    stroke_width: float | None = None
    dash_array: tuple[float, ...] | None = None
    dash_phase: float | None = None
    line_cap: int | None = None
    line_join: int | None = None
    fill_rule: Literal["nonzero", "evenodd"] | None = None


@dataclass(slots=True, frozen=True)
class Segment:
    kind: Literal["move", "line", "cubic"]
    points: tuple[Point, ...]
    closes_subpath: bool


@dataclass(slots=True, frozen=True, kw_only=True)
class Element:
    object_path: tuple[int, ...]
    transform: Affine
    bounds: Bounds
    clip_paths: tuple[tuple[Segment, ...], ...] = ()
    layer_name: str | None = None


@dataclass(slots=True, frozen=True, kw_only=True)
class PathElement(Element):
    kind: Literal["path"] = field(default="path", init=False)
    segments: tuple[Segment, ...]
    stroked: bool
    style: Style
    tiling_pattern: tuple | None = None
    pattern_cell: tuple | None = None
    pattern_origin: Point | None = None
    pattern_preview_digest: str | None = None


@dataclass(slots=True, frozen=True, kw_only=True)
class TextElement(Element):
    kind: Literal["text"] = field(default="text", init=False)
    text: str
    font_size: float
    quad: tuple[Point, ...]
    render_mode: int | None
    style: Style
    font_name: str | None = None


@dataclass(slots=True, frozen=True, kw_only=True)
class ImageElement(Element):
    kind: Literal["image"] = field(default="image", init=False)
    pixel_size: tuple[int, int]
    quad: tuple[Point, ...]
    filters: tuple[str, ...]
    pixel_digest: str | None = None


@dataclass(frozen=True)
class DimensionAnnotation:
    endpoints: tuple[Point, Point]
    contents: str


@dataclass(frozen=True)
class Page:
    number: int
    bounds: Bounds
    rotation: int
    user_unit: float
    elements: tuple[PathElement | TextElement | ImageElement, ...]
    warnings: tuple[str, ...]
    frame_paths: tuple[tuple[int, ...], ...] | None = None
    dimension_annotations: tuple[DimensionAnnotation, ...] = ()


@dataclass(frozen=True)
class Document:
    pages: tuple[Page, ...]
    schema_version: int = field(default=1, init=False)
