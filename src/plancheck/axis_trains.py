"""Reassemble axis ink in sheet mm, preserving original PDF object paths."""
from collections import defaultdict
from math import dist, hypot
from statistics import median


def _context(ref, obj):
    return ref[:-1], obj.layer_name


def _heads(items, labels):
    # Complete outlines, complementary semicircles and polygonal chains.
    chain = []
    points = []
    for ref, path, pts in items:
        if not pts:
            chain = []
            continue
        if not chain or path.style != style or dist(points[-1], pts[0]) > .035:
            chain, points = [], []
        style = path.style
        chain.append(ref)
        points.extend(pts)
        if len(chain) > 64:
            chain = []
            continue
        if dist(points[0], points[-1]) > .035:
            continue
        rim, chain = chain, []
        if len(points) < 5:
            continue
        xs, ys = zip(*points)
        x, y = (min(xs)+max(xs))/2, (min(ys)+max(ys))/2
        w, h = (max(xs)-min(xs))/2, (max(ys)-min(ys))/2
        if not 1 <= min(w,h) <= max(w,h) <= 9 or max(w,h) > 2.15*min(w,h):
            continue
        if any(not .53 < hypot((a-x)/w, (b-y)/h) < 1.4 for a,b in points):
            continue
        inside = [(key, text) for key, text, a,b in labels if hypot((a-x)/w,(b-y)/h) < .75]
        if inside and len(inside) <= 4:
            yield (x,y), w,h, ''.join(s for _,s in inside), rim+[k for k,_ in inside]


def _span(points):
    origin = points[0]
    a = max(points, key=lambda p: dist(origin,p))
    b = max(points, key=lambda p: dist(a,p))
    return a,b


def _offset(p,a,b):
    return abs((p[0]-a[0])*(b[1]-a[1])-(p[1]-a[1])*(b[0]-a[0]))/max(dist(a,b),1e-8)


def _runs(items, rims):
    # Paint order proposes candidates. Verify the entire carrier after fitting.
    refs, points = [], []
    for ref, path, pts in items:
        valid = pts and ref not in rims and not any(s.kind=='cubic' for s in path.segments)
        if valid and len(pts)>2:
            pairs=[]
            for j,s in enumerate(path.segments):
                if s.kind=='line' and j and dist(pts[j-1],pts[j])>.001:
                    pairs.extend(pts[j-1:j+1])
            pts=pairs
            valid=bool(pairs)
        if refs and (not valid or path.style != style or
                     any(_offset(p,a,b) > .09 + .012*dist(p,a)/dist(a,b) for p in pts)):
            if len(points)>=8:
                yield refs, points
            refs,points=[],[]
        if not valid:
            continue
        if not refs:
            a,b=_span(pts)
            if dist(a,b)<.01 or any(_offset(p,a,b)>.09 for p in pts):
                continue
            style=path.style
        refs.append(ref)
        points.extend(pts)
        if dist(a,pts[-1])>2*dist(a,b):
            b=pts[-1]
    if len(points)>=8:
        yield refs,points


def _matches(heads, point, far):
    for center,w,h,label,refs in heads:
        d=hypot((point[0]-center[0])/w,(point[1]-center[1])/h)
        if .72<d<1.85 and _offset(center,point,far)<.93*min(w,h) and dist(center,far)>dist(point,far):
            yield label,refs


def trains(paths,texts,sheet):
    labels=defaultdict(list)
    for ref,t in texts.items():
        s=t.text.strip()
        if s and len(s)<=10:
            x,y,z,w=sheet.bounds(t.bounds)
            labels[_context(ref,t)].append((ref,s,(x+z)/2,(y+w)/2))
    layers=defaultdict(list)
    for ref,path in paths.items():
        key=_context(ref,path)
        if key not in labels or path.clip_paths:
            continue
        pts=None
        if path.stroked and not path.style.fill_rule and not path.style.dash_array and 2<=len(path.segments)<=512:
            pts=[sheet.apply(s.points[-1]) for s in path.segments]
        layers[key].append((ref,path,pts))
    for key,items in layers.items():
        heads=list(_heads(items,labels[key]))
        if not heads:
            continue
        rims={r for *_,rs in heads for r in rs}
        dots=[]
        for r,p,pts in items:
            if p.style.fill_rule:
                x,y,u,v=sheet.bounds(p.bounds)
                if max(u-x,v-y)<=.3:
                    dots.append((r,((x+u)/2,(y+v)/2),p.style.fill_rgba))
        runs=[]
        for refs,points in _runs(items,rims):
            a,b=_span(points)
            if dist(a,b)<8 or max(_offset(p,a,b) for p in points)>.09:
                continue
            intervals = sorted(sorted((dist(a,x), dist(a,y))) for x,y in zip(points[::2],points[1::2]))
            gaps=[u-v for (_,v),(u,_) in zip(intervals,intervals[1:]) if u-v>.04]
            if len(gaps)<4 or max(gaps)>1.5*median(gaps)+.05:
                continue
            if len(refs)==len(intervals) and not any(.001<hi-lo<.1 for lo,hi in intervals):
                # Discard exporter padding at joins unless dots form part of the rhythm.
                if sum(hi-lo<.001 for lo,hi in intervals)<len(intervals)/10:
                    refs=[r for r,x,y in zip(refs,points[::2],points[1::2]) if dist(x,y)>.001]
            runs.append((refs,points,a,b))
        yield from _assemble(paths,heads,dots,runs)


def _assemble(paths,heads,dots,runs):
    labels=[{s for x,y in [(a,b),(b,a)] for s,_ in _matches(heads,x,y)} for _,_,a,b in runs]
    graph=defaultdict(set)
    connections=defaultdict(list)
    for i,(refs,points,a,b) in enumerate(runs):
        for j in range(i):
            other,_,c,d=runs[j]
            if paths[other[0]].style!=paths[refs[0]].style:
                continue
            if labels[i] and labels[j] and (labels[i]!=labels[j] or min(len(refs),len(other))>12):
                continue
            for x in (a,b):
                for y in (c,d):
                    if dist(x,y)<.045:
                        connections[i,x].append(j)
                        connections[j,y].append(i)
    for (i,x),near in connections.items():
        if len(near)==1:
            graph[i].add(near[0])
    seen=set()
    for i in range(len(runs)):
        if i in seen:continue
        stack=[i];members=set();matches=[];terminals=[]
        while stack:
            n=stack.pop()
            if n in seen:continue
            seen.add(n)
            refs,points,a,b=runs[n]
            stack.extend(j for j in graph[n] if n in graph[j])
            members.update(refs)
            for x,y in [(a,b),(b,a)]:
                terminals.append((x,y))
                matches.extend(_matches(heads,x,y))
        if not matches or len({s for s,_ in matches})>1:
            continue
        members.update(r for _,rs in matches for r in rs)
        for ref,p,color in dots:
            if color==paths[refs[0]].style.stroke_rgba and any(dist(p,x)<1.02 and _offset(p,x,y)<.04 for x,y in terminals):
                members.add(ref)
        yield tuple(sorted(members))
