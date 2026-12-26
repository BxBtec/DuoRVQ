"""Audit P1 and regenerate the numerical analysis. Only the bootstrap uses NumPy."""
import argparse
import csv
import io
import math
import os
import statistics
from urllib.parse import quote
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path
import evidence as e
import benchmark as b
from common_wf import assertf, read, readcsv, sha, put, encode

PANELS = (*e.ORDER, 'validation')
TIMES = ('cpu', 'wall')
TIMERS = tuple(f'{arm}_{metric}_ns' for metric in TIMES for arm in b.ARMS)
INTEGER_KEYS = ('seq', 'repeat', *TIMERS)
COLUMNS = sorted((*INTEGER_KEYS, 'id', 'first', 'panel', 'device', 'plan', 'started', 'ended',
                  'lm_hash', 'ec6x_hash', 'lm_f32', 'ec6x_f32'))
SCALE = 10**9
PLAN = read(b.PLAN)
BOOT = PLAN['spec']['bootstrap']
TAILS = (.025, .975, 1/240, 239/240)
INTERVALS = ('lo95', 'hi95', 'lo_adjusted', 'hi_adjusted')


def receipts(path, rows, device_hash):
    """Require all prespecified observations in order, including the repeated tracks."""
    with path.open(encoding='utf-8', newline='') as f:
        reader = csv.DictReader(f, strict=True)
        assertf(reader.fieldnames == COLUMNS, 'Unexpected timing columns')
        data = list(reader)
    assertf(len(data) == b.N, 'Missing or extra observation')
    index = {r['id']: r for r in rows}
    assertf(len(index) == len(rows) == sum(b.PANELS.values()), 'Invalid archive roster')
    last = datetime.fromisoformat(PLAN['utc'])
    for record, task in zip(data, b.jobs(rows), strict=True):
        assertf(set(record) == set(COLUMNS) and all(record.values()), 'Missing or extra cell')
        for k in INTEGER_KEYS:
            v = record[k]
            assertf(v.isascii() and v.isdecimal() and str(int(v)) == v, ('Noncanonical integer', k))
            record[k] = int(v)
        b.validate(record, task, index[task['id']], e.SEAL, device_hash)
        start, end = (datetime.fromisoformat(record[k]) for k in ('started', 'ended'))
        assertf(all(t.utcoffset() == timedelta(0) for t in (start, end)), 'UTC clocks required')
        assertf(last <= start <= end, ('Overlapping receipts', task['seq']))
        wall = sum(record[arm+'_wall_ns'] for arm in b.ARMS)
        # Wall stamps have one-second resolution. The timed calls sit inside the pair.
        assertf((end-start).total_seconds()+1 >= wall/SCALE, ('Invalid elapsed time', task['seq']))
        last = end
    return data


def assemble(rows, data):
    """Keep integer nanoseconds through all sums and resampling."""
    index = {r['id']: r for r in e.archive_rows(rows)}
    passes = defaultdict(list)
    for t in data:
        r = dict(index[t['id']], first=t['first'])
        for k in TIMERS:
            r[k[:-3]] = t[k]
        passes[r['id']].append(r)
    first, medians = [], []
    assertf(set(index) == set(passes), 'Missing or extra track')
    for key in sorted(passes):
        reps = passes[key]
        assertf(len(reps) in (1, 3), ('Incomplete repetitions', key))
        first.append(reps[0])
        if len(reps) == 3:
            r = reps[0].copy()
            for k in TIMERS:
                r[k[:-3]] = statistics.median(p[k[:-3]] for p in reps)
            medians.append(r)
    assertf(all(len(e.select(medians, k)) == 12 for k in e.ORDER), 'Repeated subset size')
    return first, medians


def outcomes(records, metric):
    p = e.point(records, metric)
    p['joint_wins'] = sum(r['ec6x_bytes'] < r['lm_bytes'] and r['ec6x_'+metric] < r['lm_'+metric]
                          for r in records)
    if metric in TIMES:
        for arm in b.ARMS:
            for fn in ('sum', 'median'):
                p[arm+'_'+fn] /= SCALE
            p[arm+'_speed'] = b.DURATION * len(records) / p[arm+'_sum']
    return p


def bootstrap(part, unit):
    """One shared resample for all columns in a panel. Reset the seed per population."""
    import numpy as np
    keys = [a+'_'+k for k in e.VALUES for a in b.ARMS]
    clusters = defaultdict(lambda: [0]*len(keys))
    for row in part:
        counts = clusters[row[unit]]
        for i, key in enumerate(keys):
            counts[i] += row[key]
    count = len(clusters)
    matrix = np.asarray([clusters[k] for k in sorted(clusters)], dtype=np.int64)
    assertf(max(map(int, matrix.max(axis=0)))*count < 2**63, 'Sum may overflow')
    rng = np.random.default_rng(BOOT['seed'])
    draws = BOOT['draws']
    values = np.empty((draws, 3), dtype=np.float64)
    for j in range(0, draws, 1024):
        take = min(1024, draws-j)
        sample = rng.integers(0, count, size=(take, count))
        sums = matrix[sample].sum(axis=1)
        base, ours = sums[:, 0::2], sums[:, 1::2]
        values[j:j+take] = (base-ours).astype(np.float64)*100/base
    limits = np.quantile(values, TAILS, axis=0, method='linear')
    return {m: list(map(float, bounds)) for m, bounds in zip(e.VALUES, limits.T, strict=True)}


def read_limits(src):
    saved = {}
    for file in ('summary.csv', 'robustness.csv'):
        for row in readcsv(src/file):
            key = (row['panel'], row['unit'], row['metric'])
            if row['lo95']:
                assertf(key not in saved, 'Repeated interval')
                saved[key] = [float(row[k]) for k in INTERVALS if row[k]]
    return saved


def calculate(first, medians, saved=None):
    main = {}
    sensitivity = {}
    used = set()
    for panel in PANELS:
        part = e.select(first, panel)
        target = {m: outcomes(part, m) for m in e.VALUES}
        main[panel] = target
        extras = {}
        sensitivity[panel] = extras
        for unit in ('artist', 'group'):
            if panel == 'validation':
                break  # A fixed library has a ratio of totals, no pooled population interval.
            dest = target if unit == 'artist' else {m: outcomes(part, m) for m in e.VALUES}
            if unit == 'group':
                extras[unit] = dest
            if saved is None:
                new = bootstrap(part, unit)
            for metric, p in dest.items():
                label = (panel, unit, metric)
                used.add(label)
                adjust = panel in b.VALIDATION and unit == 'artist' and metric != 'wall'
                ci = saved[label] if saved is not None else new[metric][:4 if adjust else 2]
                assertf(len(ci) == (4 if adjust else 2) and all(math.isfinite(x) for x in ci)
                        and ci[0] <= ci[1] and (not adjust or ci[2] <= ci[0] <= ci[1] <= ci[3]),
                        ('Invalid bootstrap limits', label))
                assertf(all(p['min']-1e-8 <= x <= p['max']+1e-8 for x in ci),
                        ('Impossible bounds', label))
                p['units'] = len({r[unit] for r in part})
                p['ci'] = ci[:2]
                if adjust:
                    p['adjusted'] = ci[2:]
        repeated = e.select(medians, panel)
        groups = {'first_lm': [r for r in part if r['first']=='lm'],
                  'first_ec6x': [r for r in part if r['first']=='ec6x'],
                  'repeat_first': [r for r in part if r['id'] in {x['id'] for x in repeated}],
                  'repeat_median': repeated}
        for label, subset in groups.items():
            extras[label] = {m: outcomes(subset, m) for m in TIMES}
    assertf(saved is None or set(saved) == used, 'Unexpected interval')
    return main, sensitivity


def decide(summary, models):
    smaller = models['ec6x_bytes'] < models['lm_bytes']
    points = {k: smaller and all(t[m]['ec6x_sum'] < t[m]['lm_sum'] for m in ('bytes', 'cpu'))
              for k, t in summary.items()}
    bounds = {k: {m: summary[k][m]['adjusted'][0] > 0 for m in ('bytes', 'cpu')}
              for k in b.VALIDATION}
    return dict(smaller_distributed_predictor=smaller, strictly_smaller_totals=points,
                positive_lower_limits=bounds, supported=smaller and all(
                    points[k] and all(v.values()) for k, v in bounds.items()))


def analyse(src, recompute=False):
    rows, models, machine = e.inputs(src)
    obs = receipts(src/'timings.csv', rows, sha(src/'device.json'))
    first, medians = assemble(rows, obs)
    base = e.old_summary(rows)
    main, extra = calculate(first, medians, None if recompute else read_limits(src))
    for k, stats in base.items():
        assertf(all(main[k]['bytes'][key] == stats[key] for key in ('lm_sum', 'ec6x_sum', 'n', 'wins')),
                'File endpoint changed')
    decision = dict(plan=e.SEAL, receipts=sha(src/'timings.csv'), device=sha(src/'device.json'),
                    warmup=sha(src/'warmup.json'), models=sha(src/'models.json'),
                    start=obs[0]['started'], end=obs[-1]['ended'], first_pairs=len(first),
                    repeated_tracks=len(medians), verified_outputs=len(obs)*2, **decide(main, models))
    for r in first:
        for k in TIMERS:
            r[k[:-3]] /= SCALE
    return dict(version=2, models=models, chip=machine['cpu'], records=first,
                summary=main, sensitivity=extra, decision=decision,
                historical=e.history_table(rows))


def csv_table(items):
    buf = io.StringIO()
    fields = ['panel','unit','metric','cost_unit','n','units','lm_sum','ec6x_sum',
              'lm_median','ec6x_median','lm_speed','ec6x_speed','gain','wins','ties',
              'losses','joint_wins','min','median','max', *INTERVALS]
    w = csv.DictWriter(buf, fieldnames=fields, lineterminator='\n')
    w.writeheader()
    for panel, unit, stats in items:
        for metric, p in stats.items():
            row = dict(panel=panel, unit=unit, metric=metric, cost_unit='B' if metric=='bytes' else 's', **p)
            limits = row.pop('ci', []) + row.pop('adjusted', [])
            row.update(zip(INTERVALS, limits))
            for k, v in row.items():
                if isinstance(v, float):
                    row[k] = f'{v:.10f}'
            w.writerow(row)
    return buf.getvalue().encode()


def documents(data, dest=e.DATA):
    from report import markdown
    main = [(p, 'library' if p=='validation' else 'artist', data['summary'][p]) for p in PANELS]
    other = [(p, u, v) for p in PANELS for u, v in data['sensitivity'][p].items()]
    body = markdown(data)
    if dest.resolve() == (b.RUN/'export').resolve():
        for rel in ('../plan.json', '../protocol.md', '../mp3/REPORT.md', '../../REPRODUCE.md',
                    '../../publicacion/resultados/ec6x/pairs.csv', '../../preprint/preprint.md',
                    '../../preprint/supplement.md'):
            link = os.path.relpath((e.DATA/rel).resolve(), dest.resolve())
            body = body.replace(']('+rel+')', ']('+quote(link)+')')
    return {'summary.csv': csv_table(main), 'robustness.csv': csv_table(other),
            'decision.json': encode(data['decision']), 'REPORT.md': body.encode()}


def validated(src=e.DATA, recompute=False):
    data = analyse(src, recompute)
    for name, raw in documents(data, src).items():
        assertf(raw == (src/name).read_bytes(), ('Derived evidence differs', name))
    return data


def main():
    p = argparse.ArgumentParser()
    p.add_argument('action', choices=('audit', 'stats', 'analyze'))
    a = p.parse_args()
    if a.action == 'analyze':
        src = b.RUN/'export'
        assertf(src.resolve() != e.DATA.resolve(), 'Never overwrite the distributed evidence')
        data = analyse(src, True)
        for name, raw in documents(data, src).items():
            put(src/name, raw)
        validated(src)
        print('Analysis written to', src)
    else:
        data = validated(recompute=a.action == 'stats')
    v = data['summary']['validation']
    print(f"P1 verified {data['decision']['verified_outputs']} decoded waveform digests.")
    print(f"Validation savings on {v['cpu']['n']} tracks, " +
          ', '.join(f"{m} {v[m]['gain']:.6f}%" for m in e.VALUES))
    print('Three-collection decision', data['decision']['supported'])


if __name__ == '__main__':
    main()
