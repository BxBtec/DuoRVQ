"""Render a portable HTML report. All fonts, styles, data and plots work offline."""
import argparse, json
from pathlib import Path
import evidence as e
import study
import report
from benchmark import ROOT, HERE, RUN, put, hashb
from common_wf import assertf, readcsv, RESULT


def paired(study_data):
    # Keep the two contrasts separate and source the collection context from WF1.
    rows=readcsv(RESULT/'tables/main.csv')
    samples={q['cohort']:dict(n=int(q['artists']),saving_pct=float(q['saving_pct']))
             for q in rows if q['codec']=='ss'}
    assertf({k:v['n'] for k,v in samples.items()}==
            dict(historical=128,replica=127,external=62,transfer=49),'WF1 panels')
    from mp3_groups import breakdown
    return dict(study_data,cohorts=samples,by_initial_sign=breakdown(study_data['ss']))


def render(data):
    source=HERE/'web'
    body=(source/'page.html').read_text()
    safe=json.dumps(data,ensure_ascii=False,allow_nan=False,separators=(',',':'),sort_keys=True)
    safe=safe.replace('<',r'\u003c').replace('>',r'\u003e').replace('&',r'\u0026')
    for tag,content in (('CSS',(source/'style.css').read_text()),
                        ('JS',(source/'mp3.js').read_text()+'\n'+(source/'app.js').read_text()),('DATA',safe)):
        token='@@'+tag+'@@'
        assertf(body.count(token)==1,token)
        body=body.replace(token,content)
    assertf('@@' not in body and '<script src' not in body and '@import ' not in body,'External assets')
    return body.encode()


def main():
    parser=argparse.ArgumentParser()
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--dest',type=Path)
    mode.add_argument('--local',action='store_true',help='Use an independently measured local export')
    args=parser.parse_args()
    if args.local:
        args.dest=RUN/'export'/'index.html'
        assertf(args.dest.resolve()!=(ROOT/'index.html').resolve(),'Do not replace reference HTML')
    payload=study.validated(RUN/'export' if args.local else e.DATA)
    payload['local']=args.local
    if not args.local:
        import mp3_stats
        payload['mp3']=paired(mp3_stats.verified())
    body=render(payload)
    if args.dest:
        put(args.dest,body)
    else:
        assertf((ROOT/'index.html').read_bytes()==body,'HTML and measurements differ')
        assertf(report.readme(payload) in (ROOT/'README.md').read_text(),'README and measurements differ')
    print('Portable report',len(body),'bytes',hashb(body))


if __name__=='__main__': main()
