import csv
from statistics import median

for filename in ("runs.csv", "warm.csv"):
    with open(filename) as f:
        rows = list(csv.DictReader(f))
    for pages, name in sorted({(x.get("pages","warm"),x["engine"]) for x in rows}):
        rr = [x for x in rows if x.get("pages","warm")==pages and x["engine"]==name]
        assert [int(x.get("round",x.get("pass"))) for x in rr]==list(range(6))
        print(pages,name,end=" ")
        for key in (["ms"] if pages=="warm" else ["wall_ms","cpu_ms","rss_KiB"]):
            first,*data = [float(x[key]) for x in rr]
            print(key,first,median(data),min(data),max(data),end=" ")
        print()
