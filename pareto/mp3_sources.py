"""Record the delivered source streams. No inference about upstream masters."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
import subprocess

import mp3_panel as p
from common_wf import assertf, readcsv, RESULT, X, sha, writerows
from paths_lab import DATA

PATH = p.PILOT/'resultados/delivered.csv'
PANELS = ('fit','historical','replica','external','transfer')
COHORT = RESULT/'cohorts'


def intended():
    for panel in PANELS:
        items = readcsv(COHORT/(panel+'-ss.csv'))
        keys = ['id','split','source','clip']
        for codec in ('ec','mn'):
            assertf([[r[k] for k in keys] for r in items] ==
                    [[r[k] for k in keys] for r in readcsv(COHORT/(panel+'-'+codec+'.csv'))],
                    ('Different cohort or PCM', panel,codec))
        label = panel in ('external','transfer')
        if label:
            sources = {q['id']:q for q in readcsv(RESULT/panel/'sources.csv') if q['format']}
            assertf(set(sources)=={q['id'] for q in items},panel)
        for r in items:
            i = r['id']
            if label:
                s = sources[i]
                assertf(s['source_sha']==r['source'] and s['pcm_sha']==r['clip'],i)
                fmt = s['format'].lower()
                origin = X/('source' if panel=='external' else 'extra/source')
                path = origin/i/fmt/(f"{int(s['order']):04d}."+fmt)
            else:
                fmt = 'mp3'
                path = DATA/i[-2:]/(str(int(i.split('_')[1]))+'.mp3')
            yield dict(panel=panel,split=r['split'],id=i,source=r['source'],container=fmt),path


def probe(task):
    row,path = task
    assertf(sha(path)==row['source'],('Source digest',row['id']))
    info = json.loads(subprocess.check_output([
        'ffprobe','-v','error','-select_streams','a:0','-show_entries',
        'stream=codec_name,bit_rate,channels,sample_rate:format=format_name','-of','json',path]))
    assertf(info['format']['format_name']==row['container'],row['id'])
    stream, = info['streams']
    return dict(row,codec=stream['codec_name'],rate=stream['sample_rate'],channels=str(stream['channels']),
                mp3_bps=stream['bit_rate'] if row['container']=='mp3' else '')


def verified(path=PATH):
    rows = readcsv(path)
    for r,(target,_) in zip(rows,intended(),strict=True):
        assertf(all(r[k]==v for k,v in target.items()),target['id'])
        fmt = r['container']
        assertf((r['codec'].startswith('pcm_') if fmt=='wav' else r['codec']==fmt)
                and r['mp3_bps']==('320000' if fmt=='mp3' else '')
                and int(r['rate'])>0 and int(r['channels'])>0,('Stream',target['id']))
    counts = Counter((q['split'],q['container']) for q in rows)
    assertf(counts=={('train','mp3'):525,('dev','mp3'):32,('test','mp3'):128,
                     ('replica','mp3'):127,('external','wav'):4,('external','flac'):58,
                     ('transfer','flac'):49},'Source counts')
    return {f'{split}_{fmt}':n for (split,fmt),n in sorted(counts.items())}


def main():
    cli=argparse.ArgumentParser()
    cli.add_argument('--probe', action='store_true',help='Read all 923 authorized input files with FFprobe')
    args=cli.parse_args()
    path=PATH
    if args.probe:
        path=p.RUN/'provenance/delivered.csv'
        with ThreadPoolExecutor(max_workers=3) as executor:
            writerows(path,executor.map(probe,intended()))
    print('Delivered formats',verified(path))
    if PATH.is_file() and args.probe:
        assertf(sha(PATH)==sha(path),'Input audit differs')


if __name__=='__main__':
    main()
