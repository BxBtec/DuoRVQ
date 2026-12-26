"""Bind the per-track table and README to checked P2 inputs without shipping any decoded stream."""
import argparse
from mp3_panel import b, DIR, RUN
from common_wf import put, assertf
from mp3_report import short
from mp3_stats import analyze, documents, verified, csv_bytes


def comparison(d):
    # One row per recording, with both versions of the input.
    pairs=[]
    for x in d['tracks']:
        row={k:x[k] for k in ('id','group','primary')}
        for v in ('original','mp3'):
            for side in ('lm','ec6x'):
                row[v+'_'+side+'_bytes']=x[v+'_'+side]
            row[v+'_duorvq_saving_pct']=x[v+'_pct']
        row['duorvq_shift_pp']=x['shift_pp']
        pairs.append(row)
    return csv_bytes(pairs)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--generate',action='store_true',help='Write candidates in the work directory only')
    args=parser.parse_args()
    d=analyze(DIR,recompute=True) if args.generate else verified()
    readme=short(d)
    if args.generate:
        out=RUN/'recomputed'
        for name,body in documents(d).items():
            put(out/name,body)
        put(out/'paired.csv',comparison(d))
        put(out/'README-mp3.md',(readme+'\n').encode())
        print('Rebuilt P2 tables and report in',out)
        return
    assertf((DIR/'paired.csv').read_bytes()==comparison(d),'Per-track comparison differs')
    assertf((b.ROOT/'README.md').read_text().count(readme)==1,'P2 summary differs')
    print('README agrees with the P2 measurements.')


if __name__=='__main__':
    main()
