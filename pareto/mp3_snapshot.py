"""Bind the paper and README to checked P2 inputs without shipping any decoded stream."""
import argparse
from mp3_panel import b, DIR, RUN
from common_wf import encode, put, readcsv, sha, RESULT, assertf
from mp3_report import short
import mp3_groups
from mp3_stats import analyze, documents, verified, csv_bytes

PAPER=RESULT/'formats/paired.json'


def comparison(d):
    # One input row for the paired tables, including both distinct comparators.
    pairs=[]
    for x in d['tracks']:
        row={k:x[k] for k in ('id','group','primary')}
        for v in ('original','mp3'):
            for side in ('lm','ec6x'):
                row[v+'_'+side+'_bytes']=x[v+'_'+side]
            row[v+'_duorvq_saving_pct']=x[v+'_pct']
        row['duorvq_shift_pp']=x['shift_pp']
        q=d['ss']['records'][x['id']]
        for fmt,v in [('wav','original'),('mp3','mp3')]:
            for k,side in [('lag','past'),('now','current')]:
                row[v+'_ss_'+side+'_mean_bytes']=q[fmt+'_'+k]
            row[v+'_ss_saving_pct']=q[fmt+'_pct']
        row['ss_shift_pp']=q['shift_pp']
        pairs.append(row)
    return csv_bytes(pairs)


def snapshot(d):
    ss=d['ss']
    paper=dict(estimates=d['estimates'],formats=d['formats'],cpu=d['cpu'],models=d['models'],
               by_initial_sign=mp3_groups.breakdown(ss))
    paper['tracks']=[]
    for t in d['tracks']:
        q=ss['records'][t['id']]
        r={k:t[k] for k in ('id','primary','original_pct','mp3_pct','shift_pp')}
        r.update({'ss_'+k:q[k] for k in ('wav_pct','mp3_pct','shift_pp')})
        paper['tracks'].append(r)
    paper['timing']=[x for x in d['timing'] if x['subset']=='all']
    paper['ss']={k:v for k,v in ss.items() if k not in ('records','summary')}
    paper['ss']['summary']={k:v for k,v in ss['summary'].items() if k.split('/')[1] in
                            ('pueblo20','originales4','pares16','grupos18','prueba8') and
                            k.split('/')[2] in ('wav','mp3')}
    p1=b.HERE/'results/summary.csv'
    paper['p1']={r['metric']:r for r in readcsv(p1) if r['panel']=='validation' and r['unit']=='library'}
    paper['p1_panels']={k:{r['metric']:r for r in readcsv(p1) if r['panel']==k and r['unit']=='artist'}
                         for k in ('historical','replica','external','transfer')}
    paper['p1_decision']=b.read(b.HERE/'results/decision.json')
    paper['p1_sha']=sha(p1)
    return encode(paper)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--generate',action='store_true',help='Write candidates in the work directory only')
    args=parser.parse_args()
    d=analyze(DIR,recompute=True) if args.generate else verified()
    data=snapshot(d)
    readme=short(d)
    if args.generate:
        out=RUN/'recomputed'
        for name,body in documents(d).items():
            put(out/name,body)
        put(out/'paired.json',data)
        put(out/'paired.csv',comparison(d))
        put(out/'by_initial_sign.csv',csv_bytes(mp3_groups.as_rows(d['ss'])))
        put(out/'README-mp3.md',(readme+'\n').encode())
        print('Rebuilt P2 tables, report and paper inputs in',out)
        return
    assertf((mp3_groups.PILOT/'by_initial_sign.csv').read_bytes()==csv_bytes(mp3_groups.as_rows(d['ss'])),
            'Post-hoc pilot groups differ')
    assertf((DIR/'paired.csv').read_bytes()==comparison(d),'Side-by-side comparison differs')
    assertf(PAPER.read_bytes()==data,'Paper differs from observed P2 data')
    assertf((b.ROOT/'README.md').read_text().count(readme)==1,'P2 summary differs')
    print('Paper data and README agree with P1, P2 and the SpectroStream pilot.')


if __name__=='__main__':
    main()
