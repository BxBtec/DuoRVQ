"""Verify individual ManyMusic members and retry failed transfers to seekable files."""
from common_wf import *
from corpus import bootstrap,URL,INDEX_START,Slice
from paths_lab import DATA
from roster import EARLY
from concurrent.futures import ThreadPoolExecutor,as_completed
import re,zipfile,argparse,subprocess,tempfile
def index():
    return zipfile.ZipFile(Slice((DATA/'many-tail.zip').read_bytes(),INDEX_START))
def span(start,stop):
    assertf(0<=start<stop<=INDEX_START and stop-start<=12*1024*1024,start)
    p=X/'jamendo'/f'{start}_{stop}.range'
    p.parent.mkdir(exist_ok=True,parents=True)
    if not p.exists():
        tmp=p.with_suffix('.part')
        # curl retries on a file it can truncate. stdout may contain both a partial and a complete response.
        result=subprocess.check_output(['curl','--proto','=https','--proto-redir','=https','-fsSL',
            '--retry','4','--retry-all-errors','--connect-timeout','35','--max-time','360','--retry-delay','10',
            '--speed-limit','2048','--speed-time','100','--range',f'{start}-{stop-1}',
            '--output',str(tmp),'--write-out','%{http_code}','--max-filesize',str(stop-start),URL])
        assertf(tmp.stat().st_size==stop-start and result==b'206',('Short read',start,stop,result))
        tmp.replace(p)
    buf=p.read_bytes()
    assertf(len(buf)==stop-start,p)
    return buf

def get(item):
    r,entry,end=item
    path=DATA/r['path']
    if path.is_file() and sha(path)==r['sha256']:return False
    assertf(not path.exists(),('Cached source has changed. Inspect separately.',r['id']))
    start=entry.header_offset
    size=12*1024*1024
    b=b''.join(span(s,min(s+size,end)) for s in range(start,end,size))
    with index() as z:
        z.fp=Slice(b,start)
        data=z.read(entry)
    assertf(hashb(data)==r['sha256'],r['id'])
    put(path,data)
    return True

def run(phase,workers):
    bootstrap()
    csvs=EARLY[2:] if phase=='replica' else EARLY[:2] if phase=='earlier' else EARLY
    rows=[r for p in csvs for r in readcsv(p)]
    with index() as z:
        names=[obj for obj in z.infolist() if re.fullmatch(
            r'manymusic-stim-zenodo/manymusic-dataset/audio/[0-9]+\.mp3',obj.filename)]
    assertf(len(names)==2559,'Different ManyMusic archive')
    tasks=[]
    for r in rows:
        pos=int(r['position'])
        assertf(re.fullmatch(r'\d\d/\d+\.mp3',r['path']) and
                Path(names[pos].filename).name==Path(r['path']).name,r['id'])
        tasks.append((r,names[pos],names[pos+1].header_offset))
    errors=[]
    count=0
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures={pool.submit(get,t):t[0]['id'] for t in tasks}
        for i,job in enumerate(as_completed(futures),1):
            try:
                if job.result():
                    count+=1
                    print(at(),i,len(tasks),'verified new',futures[job],flush=True)
            except Exception as e:
                errors.append(futures[job])
                print(at(),'failed',futures[job],str(e)[:180],flush=True)
    assertf(not errors,sorted(errors))
    assertf(all(sha(DATA/r['path'])==r['sha256'] for r in rows),'Recheck failed')
    print(at(),'All hashes match',len(rows),'new',count,flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('phase',choices=['replica','earlier','all'])
    p.add_argument('--jobs',type=int,choices=(1,2,3),default=2)
    args=p.parse_args()
    with lock('jamendo'):
        run(args.phase,args.jobs)
