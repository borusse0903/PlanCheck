"""Pixel grids and a byte-bounded cache for the interactive PDF preview."""

from collections import OrderedDict
from dataclasses import dataclass
from math import ceil, floor, log2

TILE_EDGE = 640
TILE_BLEED = 3
CACHE_BYTES = 24 * 1024 * 1024


class TileCache:
    def __init__(self, budget=CACHE_BYTES):
        self.budget = budget
        self.bytes_used = 0
        self._images = OrderedDict()

    def get(self, key):
        image = self._images.get(key)
        if image is not None:
            self._images.move_to_end(key)
        return image

    def __contains__(self, key):
        return key in self._images

    def put(self, key, image, protected=()):
        size = image.sizeInBytes()
        if size > self.budget:
            return
        previous = self._images.pop(key, None)
        if previous is not None:
            self.bytes_used -= previous.sizeInBytes()
        # Prefetch and inactive pages must not displace currently visible ink.
        need = self.bytes_used + size - self.budget
        if need > 0 and key not in protected:
            disposable = sum(im.sizeInBytes() for k, im in self._images.items() if k not in protected)
            if disposable < need:
                return
        self._images[key] = image
        self.bytes_used += size
        while self.bytes_used > self.budget:
            victim = next((k for k in self._images if k not in protected), next(iter(self._images)))
            self.bytes_used -= self._images.pop(victim).sizeInBytes()

    def clear(self):
        self._images.clear()
        self.bytes_used = 0

    def levels(self, state):
        return sorted({key[1] for key in self._images if len(key) == 4 and key[0] == state})


@dataclass(frozen=True)
class TileGrid:
    level: int
    width: int
    height: int

    @classmethod
    def for_page(cls, page, level):
        scale = 2 ** (level / 2)
        return cls(level, ceil(page.width * scale), ceil(page.height * scale))

    @property
    def scale(self):
        return 2 ** (self.level / 2)

    def coordinates(self, fractions, margin=0):
        x0, y0, x1, y1 = fractions
        lo_x = max(0, floor(x0 * self.width / TILE_EDGE) - margin)
        lo_y = max(0, floor(y0 * self.height / TILE_EDGE) - margin)
        hi_x = min(ceil(self.width / TILE_EDGE), ceil(x1 * self.width / TILE_EDGE) + margin)
        hi_y = min(ceil(self.height / TILE_EDGE), ceil(y1 * self.height / TILE_EDGE) + margin)
        center_x = (x0 + x1) * self.width / (2 * TILE_EDGE)
        center_y = (y0 + y1) * self.height / (2 * TILE_EDGE)
        return sorted(((x, y) for y in range(lo_y, hi_y) for x in range(lo_x, hi_x)),
                      key=lambda pair: ((pair[0]+.5-center_x)**2 + (pair[1]+.5-center_y)**2, pair))

    def box(self, x, y, bleed=0):
        return (max(0, x*TILE_EDGE-bleed), max(0, y*TILE_EDGE-bleed),
                min(self.width, (x+1)*TILE_EDGE+bleed), min(self.height, (y+1)*TILE_EDGE+bleed))


def level_for_scale(scale):
    return min(8, ceil(2 * log2(scale)))
