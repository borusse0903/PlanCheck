"""Audit drawn dimension candidates and optionally read Haus A glyph crops locally."""

import argparse
from pathlib import Path
from time import perf_counter

from plancheck.extract import analyze_pdf
from plancheck.gui.dimension_ocr import check_drawn_dimension
from plancheck.gui.dimension_picking import drawn_dimensions
from plancheck.normalize import _sheet_transform


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plans", type=Path, nargs="+")
    parser.add_argument("--haus-ocr", action="store_true")
    args = parser.parse_args()
    for path in args.plans:
        start = perf_counter()
        page, = analyze_pdf(path, page_index=0).pages
        start_groups = perf_counter()
        groups = list(drawn_dimensions(page, _sheet_transform(page)))
        print(path.name, len(groups), sum(bool(label) for group in groups for label in group.labels),
              f"extraction {start_groups-start:.2f}s, dimension pass {perf_counter()-start_groups:.2f}s", flush=True)
        if args.haus_ocr:
            for group in groups:
                refs = [m.ref[0] for m in group.baselines]
                if not set(refs) & {7528, 7833, 8139}:
                    continue
                print(refs[0], [(refs[check.evidence.section_hint], check.evidence.original,
                                 check.evidence.alternatives, check.status, check.reading,
                                 round(check.scale.factor, 6) if check.scale else None, check.section)
                                for check in check_drawn_dimension(group)[:10]], flush=True)



if __name__ == "__main__":
    main()
