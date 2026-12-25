"""Opt-in synthetic check, without opening any user document."""
import io
import json
import os

from . import preview_native as native


def check():
    lib = native.library()
    result = dict(pid=os.getpid(), status=native.reason, calls={})
    if not lib:
        return result
    import pikepdf
    import pypdfium2 as pdfium
    from pypdfium2 import raw
    from .gui.frame_hint import _pair

    result["revision"] = lib.pc_revision()
    data = b"10 10 m 155 10 l S 155 10 m 300 10 l S 300 10 m 300 200 l S 300 200 m 10 200 l S 10 200 m 10 10 l S "
    stream = io.BytesIO()
    with pikepdf.new() as pdf:
        page = pdf.add_blank_page(page_size=(310, 210))
        page.Contents = pdf.make_stream(data)
        other = pdf.add_blank_page()
        other.Contents = pdf.make_stream(b"0 0 m 64 64 l S\n" * 2048)
        pdf.save(stream)
    calls = result["calls"]
    calls["pc_mask"] = native.mask(data) == data
    calls["pc_offsets"] = len(native.offsets(bytearray(data)) or []) == 5
    calls["pc_fills"] = bool(native.fills(b"/Pattern cs /P scn 0 0 m 3 3 l 2 4 l f"))
    with pdfium.PdfDocument(stream.getvalue()) as pdf:
        page = pdf[0]
        calls["pc_pair"] = _pair(page, data) is not None
        calls["pc_candidates"] = native.candidates(page, raw, 5, (30, 30, 50, 50)) == list(range(5))
        read = native.line_reader(raw)
        calls["pc_lines"] = read(raw.FPDFPage_GetObject(page, 0)) == [((10, 10), (155, 10))]
        other = pdf[1]
        calls["pc_roots"] = native.layer_runs(other, 0, 2048, raw) == [(0, 2048, None)]
        boxes = native.root_boxes(other, 2048, raw)
        calls["pc_boxes"] = boxes is not None and len(boxes[0]) == 2048
    return result


def main():
    from pathlib import Path
    from .gui.process_lane import Worker
    worker = Worker()
    try:
        results = [check(), worker.call("native_check", Path(__file__).resolve())]
    finally:
        worker.stop(close=True)
    print(json.dumps(results, indent=2))
    return 0 if all(set(r["calls"]) == set(native.SYMBOLS) and all(r["calls"].values())
                    for r in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
