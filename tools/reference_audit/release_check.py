"""Compile normalized click jobs for a private reference. No application imports."""
from collections import defaultdict
from pathlib import Path
import hashlib
import json
import sys


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def compile_jobs(folder):
    def read(name):
        return json.loads((folder / (name + '.json')).read_text(encoding='utf8'))

    groups, clicks, sets = map(read, ['Gruppen', 'Klicks', 'Kataloge'])
    sheets = {s['index']: s for s in read('Blaetter')}
    aliases = read('Zuordnung')
    require(set(aliases.values()) == set(groups), 'unmapped group')
    regular = {k for k, g in groups.items() if g['scope'] == 'regular'}
    positive, negative, core = set(), set(), defaultdict(int)
    by_id = {c['id']: c for c in clicks}
    require(len(by_id) == len(clicks), 'duplicate click')
    for name, ids in sets.items():
        require(len(ids) == len(set(ids)) and set(ids) <= by_id.keys(), name)
    require(set(sets['B']) <= set(sets['C']), 'core outside main')
    require(sorted(sum((sets[k] for k in 'ACDFG'), [])) == sorted(by_id), 'partition')
    jobs = {}
    for c in clicks:
        uid, plan = c['id'], c['plan']
        require(uid in sets[c['catalog']], uid)
        s = sheets[plan]
        x, y = c['xy']
        a, b, d, e, tx, ty = s['xyToView']
        w, h = s['viewSize']
        uv = [(a*x+d*y+tx)/w, (b*x+e*y+ty)/h]
        require(all(0 <= v <= 1 for v in uv), uid)
        for key in [c.get(f) for f in ('owner', 'target', 'exclude')] + c.get('alternatives', []):
            if key and key != 'axis':
                require(groups[key]['plan'] == plan, uid)
        if c['catalog'] == 'C':
            target, exclude = c['target'], c['exclude']
            require(target != exclude, uid)
            if exclude:
                if exclude != 'axis':
                    negative.add(exclude)
            else:
                positive.add(target)
            if uid in sets['B']:
                core[c['owner']] += 1
        device = tuple(round(v*100000) for v in uv)
        key = (plan, device, c.get('tolerance', .6))
        job = jobs.setdefault(key, dict(plan=plan, pageIndex=0, position=uv,
                                         device=list(device), tolerance=key[2], checks=[]))
        job['checks'].append(uid)
    require(regular == positive == negative == set(core), 'coverage')
    require(set(core.values()) == {4}, 'core size')
    for job in jobs.values():
        tests = [by_id[i] for i in job['checks'] if by_id[i]['catalog'] == 'C']
        targets = {c['target'] for c in tests if c['target']}
        excludes = {c['exclude'] for c in tests if c['exclude']}
        require(len(targets) <= 1 and not targets & excludes and
                not ('axis' in excludes and targets), job)
    return list(jobs.values())


def assess(group, equivalents, selected, markers, foreign=False):
    """Use normalized geometry IDs after bidirectional comparison."""
    required = {k for k, (_, mode) in group['parts'].items()
                if mode in ('Pflicht', 'Teilstrich')}
    eq = group['equivalence']
    allowed = set(equivalents[eq]['anyOf']) if eq else set()
    missing = required - set(selected)
    extra = set(selected) - group['parts'].keys()
    mark_error = bool(set(markers) - allowed or (allowed and not allowed.intersection(markers)))
    return not (missing or extra or mark_error or foreign)


if __name__ == '__main__':
    base = Path(sys.argv[1])
    jobs = compile_jobs(base)
    output = json.dumps(jobs, indent=1).encode()
    if len(sys.argv) > 2:
        Path(sys.argv[2]).write_bytes(output)
    print(len(jobs), hashlib.sha256(output).hexdigest())
