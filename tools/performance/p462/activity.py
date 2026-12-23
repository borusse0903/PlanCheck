"""Show why page object activity is not a switch for hidden optional content."""
from io import BytesIO

import pikepdf
import pypdfium2 as pdfium
from pypdfium2 import raw


def ink(page):
    image = page.render()
    try:
        return bytes(image.buffer).count(0)
    finally:
        image.close()


def experiment(visible):
    buf = BytesIO()
    with pikepdf.new() as pdf:
        group = pdf.make_indirect(pikepdf.Dictionary(Type=pikepdf.Name.OCG, Name="Layer"))
        pdf.Root.OCProperties = pikepdf.Dictionary(
            OCGs=[group], D=pikepdf.Dictionary(ON=[group] if visible else [],
                                              OFF=[] if visible else [group]))
        page = pdf.add_blank_page(page_size=(120, 120))
        page.Resources = pikepdf.Dictionary(Properties=pikepdf.Dictionary(A=group))
        page.Contents = pdf.make_stream(b"/OC /A BDC 20 20 80 80 re f EMC")
        pdf.save(buf)
    with pdfium.PdfDocument(buf.getvalue()) as doc:
        page = doc[0]
        try:
            assert raw.FPDFPage_CountObjects(page) == 1
            obj = raw.FPDFPage_GetObject(page, 0)
            samples = [ink(page)]
            for enabled in (False, True):
                assert raw.FPDFPageObj_SetIsActive(obj, enabled)
                samples.append(ink(page))
            return samples
        finally:
            page.close()


if __name__ == "__main__":
    for state in (True, False):
        print(state, experiment(state))
