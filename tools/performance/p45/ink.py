"""Reproduce the vector-only line paint pass with controlled geometry."""

from plancheck.gui.backend import _draw_selected_lines, _HALO_MM, LineSelection
from PySide6.QtGui import QImage
from types import SimpleNamespace
import json, time, random

pos = SimpleNamespace(to_page=lambda x, y: (x, y))
rng = random.Random(45)
src = tuple(
    ((rng.randrange(950), rng.randrange(700)), (rng.randrange(950), rng.randrange(700)))
    for _ in range(500)
)
for shape in ["parallel", "cross"]:
    for count in [20, 100, 500]:
        segs = (
            src[:count]
            if shape == "cross"
            else tuple(((10, k + 2), (990, k + 2)) for k in range(count))
        )
        for width in [0.0, 0.5]:
            line = LineSelection(segs, stroke_paints=((width, 1, 0),) * count)
            for j in range(5):
                for flag in [j % 2, 1 - j % 2]:
                    image = QImage(1024, 768, QImage.Format.Format_RGB888)
                    image.fill(0xFFFFFF)
                    t = time.perf_counter()
                    cpu = time.process_time()
                    _draw_selected_lines(
                        image, pos, line, (230, 0, 0), flag * _HALO_MM * 72 / 25.4
                    )
                    print(
                        json.dumps(
                            [
                                shape,
                                count,
                                width,
                                j,
                                flag,
                                time.perf_counter() - t,
                                time.process_time() - cpu,
                            ]
                        ),
                        flush=True,
                    )
