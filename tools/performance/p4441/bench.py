"""Run from a fresh temporary directory. Arguments: KillerPDF executable and PDF-Xploder checkout."""
import csv, os, random, sys, time, subprocess, tempfile
from pathlib import Path
import pikepdf
from PIL import Image, ImageStat

here = Path(__file__).resolve().parent
if sys.argv[1] == "pdfium":
    import pypdfium2
    with pypdfium2.PdfDocument("test.pdf") as doc:
        for i in range(len(doc)):
            doc[i].render(scale=2).to_pil().save(f"out/{i}.png")
    sys.exit()

exe, repo = sys.argv[1:]
rng = random.Random(4441)
paths = "0.5 w\n"
paths += "".join(f"{x} {y} m {x+23} {y+i%9} l S\n" for i in range(12000)
                 for x,y in [(rng.randrange(970),rng.randrange(680))])
commands = {
    "KillerPDF":[exe,"to-image","test.pdf","out","--dpi","144"],
    "PDF.js":["node",str(here/"raster.mjs"),repo],
    "PDFium":[sys.executable,str(here/"bench.py"),"pdfium"],
    "Poppler":["/usr/bin/pdftoppm","-r","144","-png","test.pdf","out/p"],
}
with open("runs.csv","x") as f:
    writer = csv.writer(f)
    writer.writerow(["pages","round","engine","wall_ms","cpu_ms","rss_KiB","mean_gray"])
    for n in [1,4]:
        with pikepdf.new() as pdf:
            stream = pdf.make_stream(paths.encode())
            for _ in range(n):
                pdf.add_blank_page(page_size=(1000,700)).obj.Contents = stream
            pdf.save("test.pdf")
        for r in range(6):
            order=list(commands)
            rng.shuffle(order)
            for name in order:
                with tempfile.TemporaryDirectory(dir=".") as d:
                    os.mkdir(d+"/out")
                    os.link("test.pdf",d+"/test.pdf")
                    start=time.perf_counter()
                    p=subprocess.Popen([sys.executable,str(here/"offline.py"),*commands[name]],cwd=d,stdout=subprocess.DEVNULL)
                    _,status,u=os.wait4(p.pid,0)
                    ms=1000*(time.perf_counter()-start)
                    p.returncode=os.waitstatus_to_exitcode(status)
                    assert not p.returncode, name
                    files=list(Path(d,"out").rglob("*.png"))
                    assert len(files)==n, files
                    for file in files:
                        with Image.open(file) as im:
                            assert im.size==(2000,1400), im.size
                            mean=ImageStat.Stat(im.convert("L")).mean[0]
                            assert 0<mean<255
                    writer.writerow([n,r,name,round(ms,2),round(1000*(u.ru_utime+u.ru_stime),2),u.ru_maxrss,round(mean,3)])
                    f.flush()
