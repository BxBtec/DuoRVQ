"""Write complete EC6X archives and read them in fresh standalone processes."""
from common_wf import at,lock
from ec6x_data import *
from concurrent.futures import ThreadPoolExecutor
import subprocess,tempfile,time,argparse

def baseline(r):
    p=fixed(r)
    meta=read(p.with_suffix('.lm.json'))
    b=p.with_suffix('.lm').read_bytes()
    header(b,'lm')
    assertf(meta['file_sha']==r['reference'] and meta['id']==r['id'] and meta['lm_sha']==hashb(b)
            and len(b)==meta['lm_bytes'] and len(meta['decoded_f32_sha'])==64, p)
    return dict(archive=hashb(b),bytes=len(b),lm_f32=meta['decoded_f32_sha'])

def historical(rows):
    old={r['id']:r for r in rows if r['panel']=='historical'}
    for name,h in read(PLAN)['historical_sources'].items():assertf(sha(ROOT/name)==h,name)
    saved={}
    for q in readcsv(HIST/'files.csv'):
        k=q['method']
        if k not in ('official',PROFILE):continue
        row=old[q['id']]
        assertf(q['artist']==row['artist'] and q['pcm_sha']==row['pcm'] and
                q['base_sha']==row['reference'] and float(q['seconds'])==180 and
                q['split']=='test' and q['codec']=='ec' and q['group']=='0',row['id'])
        path=WORK/'scores/test/ec'/row['id']/(k+'.bin')
        assertf(sha(path)==q['file_sha'] and path.stat().st_size==int(q['bytes']),path)
        if k=='official':
            meta=baseline(row)
            assertf(q['model_sha']==BASELINE and int(q['model_bytes'])==LM_SIZE and
                    q['verified']=='same_f32_pcm' and meta['lm_f32']==q['audio_sha']
                    and meta['archive']==q['file_sha'],path)
        else:
            assertf(q['model_sha']==BUNDLE and int(q['model_bytes'])==X_SIZE and q['mode']=='4519'
                    and q['verified']=='single' and q['model']=='final_pair320',path)
        assertf((row['id'],k) not in saved,path)
        saved[row['id'],k]=q
    assertf(len(saved)==2*len(old)==256 and tuple(sum(int(saved[t,k]['bytes']) for t in old)
        for k in ('official',PROFILE))==BENCH,'Historical comparison incomplete')
    return {i:saved[i,PROFILE]['file_sha'] for i in old}

def check_x(r,expected):
    q=receipt(r,'ec6x')
    if r['panel']=='historical':assertf(q['archive']==expected[r['id']],r['id'])
    return q

def one(r,expected):
    start=time.monotonic()
    if filenames(r,'ec6x')[1].is_file():
        check_x(r,expected)
        return
    p=check_fixed(r)
    print(at(),'begin',r['panel'],r['id'],flush=True)
    with tempfile.TemporaryDirectory(dir=HOME) as wd:
        dst=Path(wd)/'archive.rvq1'
        restored=Path(wd)/'recovered.ecdc'
        subprocess.run([READER,'pack',MUSIC,p,dst,'4519','0'],check=True,
                       stdout=subprocess.DEVNULL,timeout=900)
        b=dst.read_bytes()
        header(b,'ec6x')
        if r['panel']=='historical':assertf(hashb(b)==expected[r['id']],('Old archive differs',r['id']))
        subprocess.run([READER,'unpack',MUSIC,dst,restored],check=True,
                       stdout=subprocess.DEVNULL,timeout=900)
        assertf(restored.read_bytes()==p.read_bytes(),r['id'])
        commit(r,'ec6x',b,restored=sha(restored),reader=sha(READER))
    print(at(),'verified',r['panel'],r['id'],'seconds',round(time.monotonic()-start,1),flush=True)

def measure(jobs):
    check_inputs()
    rows=roster()
    expected=historical(rows)
    freeze(HOME/'ec6x-engine.json',dict(seal=SEAL,reader=sha(READER),driver=sha(Path(__file__)),
        shared=sha(CODE/'ec6x_data.py'),sources={p.name:sha(p) for p in sorted((CODE/'native').glob('*'))
                                             if p.suffix in ('.hpp','.cpp')}))
    first=next(r for r in rows if r['id']==CONTROL)
    one(first,expected)
    todo=sorted((r for r in rows if r['id']!=CONTROL),key=lambda r:hashb(r['id'].encode()))
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        for _ in pool.map(lambda r:one(r,expected),todo):pass
    for r in rows:check_x(r,expected)
    print(at(),'EC6X complete, 238 validation and 128 historical archive matches')

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('action',choices=['measure','verify'])
    p.add_argument('--jobs',type=int,default=4)
    p.add_argument('--record',action='store_true')
    a=p.parse_args()
    with lock('ec6x',HOME):
        if a.action=='measure':
            assertf(not a.record,'Use --record with verify only')
            measure(a.jobs)
        else:
            from ec6x_evidence import verify
            verify(a.record)
