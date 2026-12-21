"""Render a portable HTML report. All fonts, styles, data and plots work offline."""
import argparse, json, re
from pathlib import Path
import evidence as e
from benchmark import ROOT, HERE, put, hashb
from common_wf import assertf


def render(data):
    source=HERE/'web'
    body=(source/'page.html').read_text()
    safe=json.dumps(data,ensure_ascii=False,allow_nan=False,separators=(',',':'),sort_keys=True)
    safe=safe.replace('<',r'\u003c').replace('>',r'\u003e').replace('&',r'\u0026')
    for tag,content in (('CSS',(source/'style.css').read_text()),
                        ('JS',(source/'app.js').read_text()),('DATA',safe)):
        token='@@'+tag+'@@'
        assertf(body.count(token)==1,token)
        body=body.replace(token,content)
    assertf('@@' not in body and '<script src' not in body and '@import ' not in body,'External assets')
    return body.encode()


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--dest',type=Path)
    args=parser.parse_args()
    payload=e.legacy_payload()
    body=render(payload)
    if args.dest: put(args.dest,body)
    else: assertf((ROOT/'index.html').read_bytes()==body,'HTML and measurements differ')
    print('Portable report',len(body),'bytes',hashb(body))


if __name__=='__main__': main()
