"""An untouched one-recording-per-artist extension of the existing catalogue."""
from paths_lab import REPORT, WORK, DATA, TOKENS, HERE, put, sha
from corpus import Slice, INDEX_START, META, bootstrap, download, rank
from audit import emit, normalized, profiles, waveform
from selection import require
from tokens import pcm
from pathlib import Path
import argparse, csv, io, zipfile, json, re, hashlib
import numpy as np
import soundfile as sf

BASE=WORK/'replica'
DIR=REPORT/'resultados/replica'
INDEX=DIR/'muestra.csv'
PREVIOUS=REPORT/'resultados/reinicios'
N=128

def read(path):
    with path.open(encoding='utf8',newline='') as f:return list(csv.DictReader(f))

def plan():
    bootstrap()
    with zipfile.ZipFile(Slice((DATA/'many-tail.zip').read_bytes(),INDEX_START)) as z:
        entries=[r for r in z.infolist() if re.fullmatch(
            r'manymusic-stim-zenodo/manymusic-dataset/audio/[0-9]+\.mp3', r.filename)]
    require(len(entries)==2559,'Unexpected archive')
    last=max(int(r['position']) for r in read(PREVIOUS/'muestra.csv'))
    with (DATA/'raw.tsv').open(encoding='utf8') as f:
        reader=csv.reader(f,delimiter='\t',quoting=csv.QUOTE_NONE)
        next(reader)
        meta={int(row[0][6:]):row for row in reader}
    hashes={s.split()[1]:s.split()[0] for s in (DATA/'tracks.txt').read_text().splitlines()}
    lines=(DATA/'licenses.txt').read_text(encoding='utf8').splitlines()
    credits={s:(lines[i+1].rsplit(' from Jamendo:',1)[0], lines[i+2].split()[-1])
             for i,s in enumerate(lines) if s.endswith('.mp3')}
    seen=set()
    rows=[]
    for i,entry in enumerate(entries):
        tid,artist,album,p,duration,*tags=meta[int(Path(entry.filename).stem)]
        title,license_url=credits[p]
        match={artist,album,hashes[p],'name:'+normalized(dict(credit=title))}
        if i>last and not seen.intersection(match) and float(duration)>=180:
            rows.append(dict(split='replica',id=tid,artist=artist,album=album,path=p,seconds=180,
                       sha256=hashes[p],credit=title,license=license_url,
                       genre=','.join(v[8:] for v in tags if v.startswith('genre---')),position=i))
            if len(rows)==N:break
        seen|=match
    require(len(rows)==N and len(set(r['id'] for r in rows))==N,'Not enough candidates')
    out=io.StringIO()
    w=csv.DictWriter(out,fieldnames=rows[0],lineterminator='\n')
    w.writeheader();w.writerows(rows)
    buf=out.getvalue().encode()
    if INDEX.exists():require(buf==INDEX.read_bytes(),'Manifest changed')
    else:put(INDEX,buf)
    print('Last previous',last,'manifest',len(rows),rows[0]['position'],rows[-1]['position'],
          sum(entries[r['position']].file_size for r in rows),sha(INDEX),flush=True)
    return rows,entries

def fingerprint(row):
    p=BASE/'features'/(row['id']+'.npz')
    if not p.exists():
        a=pcm(row)
        buf=io.BytesIO()
        np.savez(buf,spec=profiles(a),source=row['sha256'],mono=int(np.array_equal(a[:,0],a[:,1])),
                 frames=len(a),pcm_hash=hashlib.sha256(a.tobytes()).hexdigest())
        put(p,buf.getvalue())
    with np.load(p) as a:
        require(str(a['source'])==row['sha256'],p)
        return dict(id=row['id'],artist=row['artist'],source=row['sha256'],channels=2,
               frames=int(a['frames']),mono=int(a['mono']),pcm=str(a['pcm_hash'])),a['spec']

def find_matches(vectors,ids,lookup):
    # One 12 s probe every 12 s, against every reference with a 1 s hop.
    index=list(vectors)
    which=set(ids)
    starts=[]; keys=[]; patches=[]; queries=[]
    for i,key in enumerate(index):
        arr=vectors[key]
        for j in range(0,len(arr)-47,4):
            if key in which and j%48==0:queries.append(len(keys))
            keys.append(i);starts.append(j)
            patches.append(arr[j:j+48].reshape(12,4,-1).mean(1))
    patches=np.stack(patches)
    patches-=patches.mean(1,keepdims=True)
    patches=patches.reshape(len(patches),-1)
    patches/=np.maximum(1.e-5,np.linalg.norm(patches,axis=1,keepdims=True))
    keys=np.array(keys);starts=np.array(starts)
    print('Search',len(queries),len(patches),flush=True)
    results=[]
    for i in range(0,len(queries),64):
        ix=queries[i:i+64]
        sim=patches[ix]@patches.T
        for t,s in zip(ix,sim):
            s[keys==keys[t]]=-2
            u=int(np.argmax(s))
            a=index[keys[t]];b=index[keys[u]]
            best=-2.
            for d in range(int(starts[t]-starts[u])-4,int(starts[t]-starts[u])+5):
                x=vectors[a][max(d,0):];y=vectors[b][max(-d,0):]
                n=min(len(x),len(y))
                if n<44:continue
                x=x[:n]-x[:n].mean(0);y=y[:n]-y[:n].mean(0)
                r=float(np.sum(x*y)/max(np.linalg.norm(x)*np.linalg.norm(y),1.e-5))
                if r>best:best=r;offset=d;length=n
            require(best>=-1.01,'Missing overlap')
            pair=dict(a=a,b=b,start=starts[t]/4,peak=float(s[u]),offset_s=offset/4,
                      overlap=length/4,spectral=best,review=int(best>.8 and length>=80),left='',right='')
            if pair['review']:pair['left'],pair['right']=waveform(pair,lookup)
            results.append(pair)
    return results

def audit(rows):
    prev=read(REPORT/'muestra.csv')+read(PREVIOUS/'muestra.csv')
    lookup={r['id']:r for r in prev+rows}
    prior=[r for r in read(WORK/'audit/sources.csv') if r['status']=='use']
    vectors={};observed=set()
    for r in prior:
        with np.load(WORK/'spectral'/(r['id']+'.npz')) as z:
            require(str(z['pcm_hash'])==r['pcm_sha256'],r['id'])
            vectors[r['id']]=z['spec'];observed.add(str(z['pcm_hash']))
    for r in read(PREVIOUS/'fuentes.csv'):
        if int(r['channels'])!=2:continue
        q,v=fingerprint(lookup[r['id']])
        require(q['pcm']==r['pcm'],r['id'])
        vectors[r['id']]=v;observed.add(q['pcm'])
    require(len(vectors)==749,'Missing earlier source')
    out=[];ids=[]
    for r in rows:
        p=DATA/r['path']
        require(sha(p)==r['sha256'],p)
        info=sf.info(p)
        if info.channels!=2:
            q=dict(id=r['id'],artist=r['artist'],source=r['sha256'],channels=info.channels,
                   frames=0,mono='',pcm='',reason='channels')
        else:
            q,v=fingerprint(r)
            q['reason']='pcm' if q['pcm'] in observed else 'short' if q['frames']!=8640000 else ''
            if not q['reason']:
                observed.add(q['pcm']);ids.append(r['id']);vectors[r['id']]=v
        out.append(q)
    matches=find_matches(vectors,ids,lookup)
    require(len(matches)==15*len(ids),'Missing queries')
    flagged={r['a'] for r in matches if r['review']}
    for q in out:q['flag']=int(q['id'] in flagged)
    emit(DIR/'fuentes.csv',out)
    emit(DIR/'cruces.csv',matches)
    print('Source audit',len(ids),sum(q['mono']==1 for q in out),max(q['peak'] for q in matches),
          max(q['spectral'] for q in matches),sorted(flagged))
    for r in matches:
        if r['review']:print(r)

def cases():
    details=read(DIR/'fuentes.csv')
    valid={r['id'] for r in details if not r['reason']}
    rows=read(INDEX)
    require(len(rows)==len(details)==N and {q['id'] for q in rows}=={q['id'] for q in details},'Inventory')
    return sorted((q for q in rows if q['id'] in valid),key=lambda q:rank(q['artist']))

def create_ec(jobs):
    from tokens import init,run
    import multiprocessing as mp
    tasks=[(q,'ec') for q in cases()]
    if jobs==1:
        init('ec')
        for t in tasks:run(t)
    else:
        with mp.get_context('spawn').Pool(jobs,initializer=init,initargs=('ec',)) as pool:
            pool.map(run,tasks,chunksize=1)
    for r in read(DIR/'fuentes.csv'):
        if r['reason']:continue
        path=TOKENS/'replica'/(r['id']+'.ecdc')
        proof=json.loads(path.with_suffix('.ecdc.json').read_text())
        require(proof['encoded_hash']==sha(path) and proof['pcm_hash']==r['pcm'],path)
    print('Extracted',len(tasks))

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('step',choices=['plan','fetch','audit','ec'])
    p.add_argument('--jobs',type=int,default=3)
    a=p.parse_args()
    if a.step=='ec':create_ec(a.jobs)
    else:
        rows,entries=plan()
        if a.step=='fetch':download(rows,entries,min(a.jobs,3))
        if a.step=='audit':audit(rows)
