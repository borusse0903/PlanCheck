"""One open page, repeated full redraws without PNG encoding."""
import time
import pypdfium2

doc = pypdfium2.PdfDocument("test.pdf")
page = doc[0]
for i in range(6):
    start = time.perf_counter()
    bitmap = page.render(scale=2)
    print("PDFium", i, round((time.perf_counter()-start)*1000, 2), sep=",")
    bitmap.close()
doc.close()
