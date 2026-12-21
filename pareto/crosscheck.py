"""Check P1 from raw CSVs using frequency weights, manual quantiles and no study imports."""
import argparse
from collections import defaultdict
import csv
import hashlib
import json
import math
from pathlib import Path
from statistics import median
import numpy as np

HERE = Path(__file__).resolve().parent
ARCHIVES = HERE.parent/'publicacion/resultados/ec6x/pairs.csv'
SETS = dict(historical=128, replica=127, external=62, transfer=49)
VALIDATION = list(SETS)[1:]
COSTS = ['bytes', 'cpu', 'wall']


def rows(path):
    with path.open(newline='') as f:
        return list(csv.DictReader(f))


def check(test, label):
    if not test:
        raise ValueError(label)


def match(row, fields):
    check(set(row) == set(fields), 'Wrong columns')
    for k, v in fields.items():
        x = row[k]
        if isinstance(v, str):
            ok = x == v
        else:
            ok = math.isclose(float(x), float(v), rel_tol=1e-13, abs_tol=1.1e-10)
        check(ok, (k, x, v))


def limits(records, by, names):
    # One row per cluster, one pair of integer totals per cost.
    groups = sorted({r[by] for r in records})
    n = len(groups)
    matrix = np.zeros((n, 6), dtype=np.int64)
    for r in records:
        matrix[groups.index(r[by])] += [value for c in COSTS for value in r[c]]
    rg = np.random.Generator(np.random.PCG64(20261221))
    samples = []
    for _ in range(100):
        ids = rg.integers(n, size=(500,n), dtype=np.int64) + np.arange(500)[:,None]*n
        multiplicity = np.bincount(ids.ravel(), minlength=500*n).reshape(500,n)
        totals = multiplicity @ matrix
        samples.append(100*(1 - totals[:,1::2] / totals[:,0::2]))
    sorted_values = np.sort(np.vstack(samples), axis=0)
    result = {}
    for i, cost in enumerate(COSTS):
        result[cost] = dict(units=n)
        for label, q in zip(names, (.025, .975, 1/240, 239/240)):
            x = q*49999
            left = int(x)
            f = x-left
            result[cost][label] = (1-f)*sorted_values[left,i]+f*sorted_values[left+1,i]
    return result


def expected(records, cost, unit, panel):
    n = len(records)
    scale = 1 if cost == 'bytes' else 1e9
    a, x = zip(*(r[cost] for r in records))
    reductions = [100*(1-v/u) for u,v in zip(a,x)]
    saved = sum(u>v for u,v in zip(a,x))
    larger = sum(u<v for u,v in zip(a,x))
    return dict(panel=panel, unit=unit, metric=cost, cost_unit='B' if scale==1 else 's',
                n=n, units='', lm_sum=sum(a)/scale, ec6x_sum=sum(x)/scale,
                lm_median=median(a)/scale, ec6x_median=median(x)/scale,
                lm_speed='' if scale==1 else n*180*scale/sum(a),
                ec6x_speed='' if scale==1 else n*180*scale/sum(x),
                gain=100*(1-sum(x)/sum(a)), wins=saved, losses=larger, ties=n-saved-larger,
                joint_wins=sum(r[cost][0]>r[cost][1] and r['bytes'][0]>r['bytes'][1] for r in records),
                min=min(reductions), median=median(reductions), max=max(reductions),
                lo95='',hi95='',lo_adjusted='',hi_adjusted='')


def verify(src):
    raw = rows(src/'timings.csv')
    base = {(r['panel'],r['id']):r for r in rows(ARCHIVES)}
    check(len(base) == 366 and len(raw) == 462, 'Pair totals')
    groups = defaultdict(list)
    for i, t in enumerate(raw):
        key = t['panel'],t['id']
        ref = base[key]
        check(t['seq']==str(i+1) and int(t['repeat'])==len(groups[key]), 'Index')
        check(t['lm_f32']==t['ec6x_f32']==ref['fixed_f32']==ref['lm_f32'], key)
        check(all(t[k]==ref[k] for k in ['lm_hash','ec6x_hash']), key)
        groups[key].append(t)
    first, repeated, subset = [], [], []
    for k, values in groups.items():
        ref = base[k]
        row = {x:ref[x] for x in ('artist','group','panel')}
        row.update(first=values[0]['first'], bytes=(int(ref['lm_bytes']),int(ref['ec6x_bytes'])))
        for cost in COSTS[1:]:
            row[cost] = [int(values[0][a+'_'+cost+'_ns']) for a in ('lm','ec6x')]
        first.append(row)
        if len(values)>1:
            check(len(values)==3 and values[2]['first']==row['first']!=values[1]['first'], k)
            subset.append(row)
            copy = row.copy()
            for cost in COSTS[1:]:
                copy[cost] = [sorted(int(t[a+'_'+cost+'_ns']) for t in values)[1] for a in ('lm','ec6x')]
            repeated.append(copy)
    check(set(groups)==set(base) and len(repeated)==48, 'Coverage')
    tables = rows(src/'summary.csv') + rows(src/'robustness.csv')
    actual = {(r['panel'],r['unit'],r['metric']):r for r in tables}
    check(len(actual)==len(tables), 'Duplicate estimate')
    identity = json.loads((src/'decision.json').read_text())
    meta = json.loads((src/'models.json').read_text())
    smaller = meta['lm_bytes']>meta['ec6x_bytes']
    check(smaller==identity['smaller_distributed_predictor'], 'Installed size')
    accepted = smaller
    for p in [*SETS,'validation']:
        def keep(records):
            return [r for r in records if (r['panel']==p if p!='validation' else r['panel'] in VALIDATION)]
        full = keep(first)
        check(len(full)==SETS.get(p,238), p)
        variants = {'first_lm':[t for t in full if t['first']=='lm'],
                    'first_ec6x':[t for t in full if t['first']=='ec6x'],
                    'repeat_first':keep(subset), 'repeat_median':keep(repeated)}
        if p == 'validation':
            variants['library'] = full
        else:
            variants.update(artist=full, group=full)
        point = smaller
        for unit, sub in variants.items():
            primary = unit in ('library','artist')
            adjusted = p in VALIDATION and unit=='artist'
            indexes = ['lo95','hi95','lo_adjusted','hi_adjusted'] if adjusted else ['lo95','hi95']
            ci = limits(sub, unit, indexes) if unit in ('group','artist') else None
            for cost in COSTS if primary or unit=='group' else COSTS[1:]:
                wanted = expected(sub, cost, unit, p)
                if ci is not None:
                    wanted.update(ci[cost])
                    if cost=='wall':
                        wanted.update(lo_adjusted='', hi_adjusted='')
                if primary and cost!='wall':
                    point = point and wanted['gain']>0
                    if adjusted:
                        passed = bool(wanted['lo_adjusted']>0)
                        check(passed==identity['positive_lower_limits'][p][cost], 'Bound sign')
                        accepted = accepted and passed
                match(actual.pop((p,unit,cost)), wanted)
        check(point==identity['strictly_smaller_totals'][p], ('Point decision',p))
        if p in VALIDATION:
            accepted = accepted and point
    check(not actual and accepted==identity['supported'], 'Final decision')
    check(hashlib.sha256((src/'timings.csv').read_bytes()).hexdigest()==identity['receipts'], 'Receipt digest')
    print(f"Independent P1 check passed for {len(tables)} estimates and {len(raw)} pairs.")


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('src', type=Path, nargs='?', default=HERE/'results')
    verify(parser.parse_args().src)
