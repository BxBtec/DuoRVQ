"""Corpus integrity checks. No learned scores are read in this audit."""
from paths_lab import DATA,WORK,REPORT,TOKENS,put,sha,QUARANTINE
from corpus import rank
from streams import inspect
import argparse,csv,hashlib,io,json,re,unicodedata
from collections import defaultdict,Counter
import numpy as np
import soundfile as sf
from tokens import pcm


def check(condition,why):
    if not condition:
        raise ValueError(why)


def emit(file,items):
    s=io.StringIO()
    wr=csv.DictWriter(s,fieldnames=items[0].keys(),lineterminator='\n')
    wr.writeheader()
    wr.writerows(items)
    put(file,s.getvalue().encode())


def normalized(r):
    s=unicodedata.normalize('NFKD',r['credit'].rsplit(' by ',1)[-1]).casefold()
    return ''.join(ch for ch in s if ch.isalnum())


def profiles(a):
    # 4 observations/s. 62.5-ms Hann spectra pooled over 1/4-second slices.
    # This is a screening heuristic, not an audio identification service.
    # Invariant to a scalar gain, approximately invariant to a static EQ.
    n=12000
    y=a[:len(a)//n*n].astype('f').mean(axis=1).reshape(-1,4,3000)
    power=np.abs(np.fft.rfft(y*np.hanning(3000).astype('f')))**2
    cuts=np.array([2,5,9,16,26,45,75,128,224,384,640,960])
    energy=np.add.reduceat(power,cuts,axis=-1)[:,:,:-1].sum(axis=1)
    return np.log(energy+energy.mean()*1e-7+1e-10).astype('f')


def screen(vectors):
    # 12-s queries, every 12 s. Reference hop 1 s. Aggregate a pair by its
    # peak normalized correlation across all windows. The slower verification
    # step checks every quarter-second shift around the strongest alignment.
    # Fixed thresholds are only flags for human review, never exclusions.
    pairs=[]
    ids=list(vectors)
    if len(ids)<2:
        return []
    entries=[];starts=[];patches=[]
    for i,name in enumerate(ids):
        h=vectors[name]
        for j in range(0,len(h)-47,4):
            p=h[j:j+48].reshape(12,4,-1).mean(1)
            p-=p.mean(axis=0)
            patches.append((p/max(np.linalg.norm(p),1e-5)).ravel())
            entries.append(i)
            starts.append(j)
    patch=np.asarray(patches,dtype='f')
    starts=np.array(starts)
    entries=np.array(entries)
    queries=np.where((starts%48)==0)[0]
    keep={}
    # Retain the strongest match per query with another track.
    for i in range(0,len(queries),128):
        subset=queries[i:i+128]
        dots=patch[subset]@patch.T
        for r,v in zip(subset,dots):
            a=entries[r]
            v[entries==a]=-2
            j=int(np.argmax(v))
            b=entries[j]
            key=tuple(sorted([a,b]))
            if key not in keep or keep[key][0]<v[j]:
                keep[key]=(float(v[j]),int(starts[r]-starts[j])*(1 if a<b else -1))
    for ((a,b),(s,offset)) in sorted(keep.items(),key=lambda e:-e[1][0]):
        if len(pairs)>=20 and s<0.85:
            break
        h=vectors[ids[a]];g=vectors[ids[b]]
        best=-1; lag=0; length=0
        for d in range(offset-4,offset+5):
            x=h[max(d,0):];y=g[max(-d,0):]
            n=min(len(x),len(y))
            if n<44:continue
            x=x[:n]-x[:n].mean(0); y=y[:n]-y[:n].mean(0)
            val=float((x*y).sum()/max(np.linalg.norm(x)*np.linalg.norm(y),1e-5))
            if val>best:
                best=val;lag=d;length=n
        pairs.append(dict(a=ids[a],b=ids[b],peak12_s=round(s,6),offset_s=lag/4,
                          overlap_s=length/4,whole_overlap=round(best,6),
                          review=int(best>0.8 and length>=120)))
    return pairs


def waveform(pair,lookup):
    # Pearson at the lag estimated by the spectral diagnostic, on the entire
    # overlap of the two centered waveforms, per channel in float64.
    a,b=(pcm(lookup[pair[k]]) for k in ('a','b'))
    delta=round(48000*pair['offset_s'])
    x=a[max(delta,0):]
    y=b[max(-delta,0):]
    n=min(len(x),len(y))
    return [float(np.corrcoef(x[:n,k],y[:n,k])[0,1]) for k in range(2)]


def audit(opt):
    check(sha(WORK/'split.csv')==sha(REPORT/'muestra.csv'),'Wrong split')
    rows=list(csv.DictReader((WORK/'split.csv').open()))
    check(Counter(r['split'] for r in rows)=={'train':532,'dev':32,'test':128},'Wrong partition sizes')
    keys=defaultdict(set)
    observed=set()
    records=[]
    vectors={}
    for row in rows:
        p=DATA/row['path']
        name=row['id']
        split=row['split']
        found=p.is_file()
        if not found and opt.available:
            continue
        check(found and sha(p)==row['sha256'],p)
        for key in ('artist','album','sha256','artist_name'):
            value=normalized(row) if key=='artist_name' else row[key]
            keys[key,value].add(split)
        info=sf.info(p)
        status='use'
        if row['sha256'] in observed:
            check(split=='train','Duplicate in evaluation')
            status='duplicate'
        elif info.channels!=2:
            status='non_stereo'
        observed.add(row['sha256'])
        if name in QUARANTINE: check(split=='train' and status=='use',name)
        record=dict(id=name,artist=row['artist'],album=row['album'],split=split,
                    fit=int(split=='train' and status=='use' and name not in QUARANTINE),
                    sample_rate=info.samplerate,channels=info.channels,
                    source_frames=info.frames,source_sha256=row['sha256'],status=status,
                    pcm_frames='',pcm_sha256='',ecdc_sha256='',ss10_sha256='',ss_frames='',dual_mono='')
        if status=='use':
            if opt.acoustic:
                target=WORK/'spectral'/(name+'.npz')
                if not target.exists():
                    x=pcm(row)
                    digest=hashlib.sha256(x.tobytes()).hexdigest()
                    profile=profiles(x)
                    buf=io.BytesIO()
                    np.savez(buf,spec=profile,pcm_hash=digest,frames=len(x),mono=int(np.array_equal(x[:,0],x[:,1])))
                    put(target,buf.getvalue())
                with np.load(target) as d:
                    record['pcm_frames']=int(d['frames'])
                    record['pcm_sha256']=str(d['pcm_hash'])
                    record['dual_mono']=int(d['mono'])
                    vectors[name]=d['spec']
                keys['pcm',record['pcm_sha256']].add(split)
            if opt.tokens:
                for ext in ('ecdc','ss'):
                    b=TOKENS/split/(name+'.'+ext)
                    d=json.loads(b.with_suffix('.'+ext+'.json').read_text())
                    spec=inspect(b.read_bytes())
                    check(d['encoded_hash']==sha(b) and spec.length==b.stat().st_size,b)
                    check(d['frames']==spec.samples,b)
                    keys[ext,d['encoded_hash']].add(split)
                    if ext=='ecdc':
                        check(not opt.acoustic or record['pcm_sha256']==d['pcm_hash'],b)
                        record['pcm_frames']=d['frames']
                        record['pcm_sha256']=d['pcm_hash']
                        record['ecdc_sha256']=d['encoded_hash']
                        keys['pcm',d['pcm_hash']].add(split)
                        if split=='test':
                            check(len(spec.sizes)==1 or spec.sizes[-1]>1,b)
                    else:
                        record['ss_frames']=d['frames']
                        record['ss10_sha256']=d['encoded_hash']
                        check(0<=record['pcm_frames']-d['frames']<1920,b)
                        if record['pcm_frames']==d['frames']:
                            check(record['pcm_sha256']==d['pcm_hash'],b)
        records.append(record)
        if len(records)%100==0: print('verified',len(records),flush=True)
    bad=[(k,sorted(v)) for k,v in keys.items() if len(v)>1]
    check(not bad,bad)
    out=WORK/('audit-partial' if opt.available else 'audit')
    emit(out/'sources.csv',records)
    summary=dict(assigned=len(records),cross_split_matches=len(bad),exclusions=[
        dict(id=r['id'],split=r['split'],reason=r['status']) for r in records if r['status']!='use'])
    for split in ('train','dev','test'):
        part=[r for r in records if r['split']==split and r['status']=='use']
        summary[split]=dict(tracks=len(part),artists=len(set(r['artist'] for r in part)),
            nonstandard=[r['id'] for r in part if r['pcm_frames'] and r['pcm_frames']!=8640000],
            dual_mono=[r['id'] for r in part if r['dual_mono']==1])
    kept=[r for r in records if r['fit']]
    summary['fit']=dict(tracks=len(kept),artists=len(set(r['artist'] for r in kept)),
                        quarantined=sorted(QUARANTINE))
    if vectors and not opt.no_screen:
        overlaps=screen(vectors)
        by_id={r['id']:r for r in rows}
        for pair in overlaps:
            for k in ('a','b'):
                pair['split_'+k]=by_id[pair[k]]['split']
            pair['pearson_L'],pair['pearson_R']=waveform(pair,by_id) if pair['review'] else ('','')
        if overlaps:
            emit(out/'similarity.csv',overlaps)
        summary['review']=[r for r in overlaps if r['review']]
    put(out/'summary.json',json.dumps(summary,ensure_ascii=False,indent=2).encode())
    print(summary)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--available',action='store_true')
    p.add_argument('--acoustic',action='store_true')
    p.add_argument('--tokens',action='store_true')
    p.add_argument('--no-screen',action='store_true')
    audit(p.parse_args())
