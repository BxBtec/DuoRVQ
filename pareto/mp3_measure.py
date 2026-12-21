"""Recreate paired sources and encode each version independently under the P2 plan."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
import importlib.metadata
import importlib.util
import subprocess
import tempfile
import mp3_panel as p
from common_wf import assertf, sha, hashb, read, freeze, lock, put, at, writerows


def source_pair(r):
    import numpy as np
    import preparar as pilot
    import soundfile as sf
    i,s,rate=r['id'],r['source'],int(r['rate'])
    primary=p.X/'source'/i
    if r['primary']=='wav':
        raw=pilot.center(primary/'wav'/f"{int(s['order']):04d}.wav",s['source_sha'],rate)
    else:
        secondary=read(primary/'second.json')
        raw=pilot.center(primary/'wav'/f"{int(secondary['order']):04d}.wav",s['second_source_sha'],rate)
        other=pilot.center(primary/'flac'/f"{int(s['order']):04d}.flac",s['source_sha'],rate)
        assertf(np.array_equal(raw,other),('WAV vs FLAC',i))
        del other
    root=p.RUN/'data'/i
    root.mkdir(parents=True,exist_ok=True)
    # A seekable file carries the delay and padding information.
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        f=p.Path(tmp)/'clip.mp3'
        subprocess.run(['ffmpeg','-v','error','-y','-f','f32le','-ar',str(rate),'-ac','2',
                        '-i','pipe:0','-c:a','libmp3lame','-b:a','320k','-write_xing','1',str(f)],
                       input=raw.tobytes(),check=True)
        assertf(sha(f)==r['mp3_file'],('MP3 digest. Check FFmpeg and libmp3lame.',i))
        mp3,sr=sf.read(f,dtype='float32')
        assertf(rate==sr,i)
    offsets,corr=pilot.alignment(raw,mp3,rate)
    assertf('/'.join(map(str,offsets))==r['delay'] and abs(corr-float(r['min_corr']))<1e-6,i)
    x=pilot.resample(raw,rate)
    gain=min(1.0,0.88/(abs(x).max()+1.e-12))
    assertf(float(gain)==float(r['gain']),('Gain',i))
    a=pilot.quantize(x,gain)
    z=pilot.quantize(pilot.resample(mp3,rate),gain)
    assertf(a.shape==z.shape==(8640000,2) and hashb(a.tobytes())==r['wav_pcm']==r['flac_pcm']
            and hashb(z.tobytes())==r['mp3_pcm'],('Pilot PCM',i))
    return a,z


def toolchain():
    import soundfile as sf
    pkg=p.Path(importlib.util.find_spec('encodec').origin).parent
    for name,h in read(p.b.OUT/'engines.json')['meta']['code'].items():
        assertf(sha(pkg/name)==h,name)
    p.b.check_inputs()
    assertf(importlib.metadata.version('encodec')=='0.1.1','Expected encodec 0.1.1')
    assertf(p.READER.is_file(),'Build the reader with make dentro-lector')
    context=p.b.device()
    context.update(reader_executable=sha(p.READER),libsndfile=sf.__libsndfile_version__,
                   ffmpeg=subprocess.check_output(['ffmpeg','-version'],text=True).splitlines()[0],
                   plan=sha(p.PLAN))
    return context


def init():
    import ec6x_meta as meta
    meta.init()


def encode(r,version,pcm,seal):
    import ec6x_meta as meta
    import numpy as np
    from streams import separate
    torch=meta.torch
    folder=p.path(r['id'],version)
    folder.mkdir(exist_ok=True,parents=True)
    if (folder/'receipt.json').exists():
        return p.receipt(r,version,seal)
    def decode(blob):
        meta.observed.clear()
        y,sr=meta.encodec.decompress(blob)
        assertf(sr==48000 and tuple(y.shape)==p.b.SHAPE and y.dtype==torch.float32
                and bool(torch.isfinite(y).all()),'Waveform')
        assertf(meta.observed==[fixed],('Indices or scales',version,r['id']))
        return hashb(y.contiguous().numpy().tobytes())
    print(at(),'start',r['id'],version,flush=True)
    with torch.inference_mode():
        x=torch.from_numpy(np.array(pcm.T,dtype='float32',order='C')).div_(32768)
        fixed=meta.encodec.compress(meta.model,x,use_lm=False)
        assertf(separate(fixed)[1].shape==(p.ROWS,p.LEVELS),'RVQ shape')
        reference=decode(fixed)
        lm=meta.encodec.compress(meta.model,x,use_lm=True)
        p.header(lm,'lm')
        lm_out=decode(lm)
        lm_restored=hashb(meta.observed[0])
        assertf(lm_out==reference,('LM synthesis',r['id'],version))
        print(at(),'LM verified',r['id'],version,flush=True)
        with tempfile.TemporaryDirectory(dir=folder) as tmp:
            f=p.Path(tmp)/'fixed.ecdc'
            f.write_bytes(fixed)
            encoded=f.with_suffix('.bin')
            recovered=f.with_suffix('.restored')
            for args in (['pack',p.MUSIC,f,encoded,'4519','0'],['unpack',p.MUSIC,encoded,recovered]):
                subprocess.run([p.READER,*args],check=True,stdout=subprocess.DEVNULL,timeout=900)
            duo=encoded.read_bytes()
            p.header(duo,'ec6x')
            recovered=recovered.read_bytes()
        assertf(fixed==recovered,'EC6X exact restoration')
        duo_out=decode(recovered)
    q=dict(id=r['id'],version=version,seal=seal,pcm=hashb(pcm.tobytes()),fixed_bytes=len(fixed),
           reference=hashb(fixed),lm_restored=lm_restored,ec6x_restored=hashb(recovered),
           lm_hash=hashb(lm),ec6x_hash=hashb(duo),lm_bytes=len(lm),ec6x_bytes=len(duo),
           f32=reference,lm_f32=lm_out,ec6x_f32=duo_out)
    p.check_record(q,r,version,seal)
    for name,blob in [('fixed.ecdc',fixed),('lm.bin',lm),('ec6x.bin',duo)]:
        put(folder/name,blob)
    freeze(folder/'receipt.json',q)
    return p.receipt(r,version,seal)


def record(item):
    r,seal=item
    pair=source_pair(r)
    for v,x in zip(p.VERSIONS,pair,strict=True):
        encode(r,v,x,seal)
        print(at(),'verified',r['id'],v,flush=True)
    return r['id']


def validate(rows,seal,partial=False):
    from streams import separate
    recs=[]
    for r in rows:
        refs=[]
        for v in p.VERSIONS:
            d=p.path(r['id'],v)
            if partial and not (d/'receipt.json').is_file():
                continue
            recs.append(p.receipt(r,v,seal))
            refs.append(separate((d/'fixed.ecdc').read_bytes())[1])
        if len(refs)==2:
            assertf(refs[0].shape==refs[1].shape==(p.ROWS,p.LEVELS),'Index counts')
            diff=refs[0]!=refs[1]
            assertf(diff.any(),r['id'])
            for q in recs[-2:]:
                q.update({f'changed_l{k+1}':int(n) for k,n in enumerate(diff.sum(axis=0))})
    return recs


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['seal','source-test','measure','status','export'])
    parser.add_argument('--jobs',type=int,default=4)
    args=parser.parse_args()
    rows=p.roster()
    if args.action=='seal':
        assertf(not p.PLAN.exists() and not (p.RUN/'data').exists(),'Existing campaign')
        print('P2 seal',freeze(p.PLAN,dict(utc=at(),spec=p.spec(rows))))
        return
    seal=p.plan(rows)
    if args.action=='status':
        print(len(validate(rows,seal,partial=True)),'/ 40 verified files per system')
        return
    with lock('archives',p.RUN):
        if args.action=='source-test':
            for r in rows:
                source_pair(r)
                print(r['id'],'both PCM hashes and MP3 match',flush=True)
            return
        if args.action=='measure':
            assertf(args.jobs>=1,'Use at least one worker')
            freeze(p.RUN/'environment.json',toolchain())
            known=validate(rows,seal,partial=True)
            done={(r['id'],r['version']) for r in known}
            tasks=[(r,seal) for r in rows if any((r['id'],v) not in done for v in p.VERSIONS)]
            print(at(),len(done),'conditions recovered,',len(tasks),'tracks pending',flush=True)
            if tasks:
                with ProcessPoolExecutor(max_workers=args.jobs,mp_context=get_context('spawn'),initializer=init) as pool:
                    list(pool.map(record,tasks,chunksize=1))
        verified=validate(rows,seal)
        assertf(len(verified)==40,'P2 coverage')
        if args.action=='export':
            dst=p.RUN/'export'
            writerows(dst/'files.csv',verified)
            put(dst/'environment.json',(p.RUN/'environment.json').read_bytes())
        print(at(),'All 40 original and MP3 conditions verified.',flush=True)


if __name__=='__main__':
    main()
