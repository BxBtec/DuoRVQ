"""Check that the tables of the preprint match the published measurements."""
import csv, json
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
NAME=dict(replica='Jamendo reserved',external='Pueblo Nuevo',transfer='blocSonic',historical='Jamendo original')


def rows(path):
    with (ROOT/path).open(newline='') as f:
        return list(csv.DictReader(f))


def n(v,d=2,sign=False):
    return f"{float(v):{'+' if sign else ''},.{d}f}".replace('-','−')


def band(r,key,d=2,low='_lo',high='_hi'):
    return f"[{n(r[key+low],d)}, {n(r[key+high],d)}]"


def main():
    text=(HERE/'preprint.md').read_text()
    extra=(HERE/'supplement.md').read_text()
    want=[]
    for r in rows('publicacion/resultados/ec6x/summary.csv'):
        p=r['panel']
        adjusted='–' if p=='historical' else band(r,'adjusted')
        want.append((text,f"| {NAME[p]} | {r['n']} | {n(r['lm_mean'],0)} | {n(r['ec6x_mean'],0)} | {n(r['saving_pct'])} | "
                          f"{band(r,'artist95')} | {adjusted} | {r['wins']} |"))
        want.append((extra,f"| {NAME[p]} | {n(r['lm_bytes'],0)} | {n(r['ec6x_bytes'],0)} | {n(r['median_pct'])} | {band(r,'loo',low='_min',high='_max')} |"))
    d=json.loads((ROOT/'publicacion/resultados/ec6x/decision.json').read_text())['validation_library']
    want.append((text,f"from {d['lm_bytes']:,} to {d['ec6x_bytes']:,} bytes, a saving of {n(d['saving_pct'])}%"))
    want.append((text,f"takes {d['ec6x_installed']:,} bytes with DuoRVQ and {d['lm_installed']:,}"))
    m=json.loads((ROOT/'pareto/results/models.json').read_text())
    want+=[(text,f"| Parameters | {m['lm_parameters']:,} | {m['ec6x_parameters']:,} |"),
           (text,f"| Installed file (B) | {m['lm_bytes']:,} | {m['ec6x_bytes']:,} |"),
           (text,f"float32 (B) | {m['lm_four_fp32_bytes']:,} |")]
    for r in rows('pareto/results/summary.csv'):
        if r['metric']=='cpu' and r['panel'] in ('replica','external','transfer'):
            want.append((text,f"| {NAME[r['panel']]} | {r['n']} | {n(r['gain'])} | {'['+n(r['lo_adjusted'])+', '+n(r['hi_adjusted'])+']'} |"))
        if r['metric']=='cpu' and r['panel']=='validation':
            want.append((text,f"{float(r['ec6x_sum'])/238:.2f} s of CPU per three-minute track, against {float(r['lm_sum'])/238:.2f} s"))
    e=json.loads((ROOT/'pareto/mp3/estimates.json').read_text())
    a=e['subsets']['all']
    lo,hi=e['intervals']['group']['shift_pp']
    want.append((text,f"from {n(a['original_pct'])}% to {n(a['mp3_pct'])}%, a change of {n(a['shift_pp'],3)} points "
                      f"with a 95% interval of [{n(lo,3)}, {n(hi,3,True)}]"))
    for r in rows('pareto/mp3/tracks.csv'):
        want.append((extra,f"| {r['id']} | {r['primary'].upper()} | {n(r['original_pct'],2,True)} | "
                           f"{n(r['mp3_pct'],2,True)} | {n(r['shift_pp'],3,True)} |"))
    for body,cell in want:
        if cell not in body:
            raise SystemExit('Text and data differ: '+cell)
    print('Preprint and supplement match',len(want),'rows and totals of the measurements')


if __name__=='__main__':
    main()
