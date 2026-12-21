"""Private input-only processing. Select the deterministic member and audit its editions."""
from common_wf import *
from catalogue import D
import re,unicodedata,subprocess,zipfile,struct,zlib
from concurrent.futures import ThreadPoolExecutor,as_completed
from urllib.parse import quote
import argparse
import numpy as np
import soundfile as sf
from tokens import pcm
from corpus import Slice

PUB=D/'releases.csv'
SRC=X/'source'
SELECTION='adbabc60671e766c41f2d1d7977c656645d4fbfa11927c5b213cd24b37065f57'
MAX_CHUNK=32*1024*1024
def candidates():
    assertf(sha(PUB)==SELECTION,'Release list differs')
    return readcsv(PUB)
def sortname(q):
    return unicodedata.normalize('NFC',Path(q.filename).name).casefold(),q.filename
def allowed(member,fmt):
    names=Path(member.filename).parts
    return not member.is_dir() and names and not any(p.startswith('.') or p=='__MACOSX' for p in names) and (
        member.filename.casefold().endswith('.'+fmt) and not (member.flag_bits&1))

class Edition:
    def __init__(self,r,fmt):
        self.id=r['id']
        self.fmt=fmt
        assertf(r['archive']==self.id and re.fullmatch('pn[0-9]+[B]?',self.id),self.id)
        self.folder=SRC/self.id/fmt
        self.folder.mkdir(parents=True,exist_ok=True)
        self.size=int(r[fmt+'_size'])
        self.url='https://archive.org/download/'+self.id+'/'+quote(r[fmt],safe='')
        assertf(0<self.size<=2**31 and r[fmt].lower().endswith('.zip'),'Size or suffix')
        self.meta=r
        off=max(self.size-131072,0)
        self.tail=Slice(self.range(off,self.size),off)
        z=zipfile.ZipFile(self.tail)
        self.fp=z
        self.tracks=sorted([p for p in z.infolist() if allowed(p,fmt)],key=sortname)
        # zipfile checks complete member size, entry name, compression and CRC.
        self.ends=sorted([p.header_offset for p in z.infolist()]+[z.start_dir])
        assertf(len(z.infolist())<10000,'Unexpected catalogue size')

    def range(self,a,b):
        assertf(0<=a<b<=self.size,'Bounds')
        if b-a>MAX_CHUNK:return b''.join(self.range(i,min(i+MAX_CHUNK,b)) for i in range(a,b,MAX_CHUNK))
        path=self.folder/f'{a}_{b}.range'
        if not path.exists():
            tmp=path.with_suffix('.partial')
            cmd=['curl','--proto','=https','--proto-redir','=https','-fsSL','--connect-timeout','25',
                '--speed-limit','4096','--speed-time','90','--max-time','600',
                '--max-filesize',str(b-a),'--retry','3','--retry-delay','6','--retry-all-errors',
                '--range',f'{a}-{b-1}','--output',str(tmp),'--write-out','%{http_code}',self.url]
            print(at(),self.id,self.fmt,'range',a,b,'of',self.size,flush=True)
            code=subprocess.check_output(cmd).decode().strip()
            assertf(tmp.stat().st_size==b-a and (code=='206' or (a==0 and b==self.size and code=='200')),
                   (self.id,a,b,code,'Range transfer'))
            if not a and b==self.size:
                raw=tmp.read_bytes()
                assertf(hashlib.md5(raw).hexdigest()==self.meta[self.fmt+'_md5'] and
                     hashlib.sha1(raw).hexdigest()==self.meta[self.fmt+'_sha1'],'Whole ZIP transfer mismatch')
            tmp.replace(path)
        data=path.read_bytes()
        assertf(len(data)==b-a,path)
        return data

    def member(self,n):
        q=self.tracks[n]
        p=self.folder/(f'{n:04d}.'+self.fmt)
        assertf(q.file_size<=2**32 and q.compress_size<=self.size,'Member too large')
        if not p.is_file():
            a=q.header_offset
            b=next(x for x in self.ends if x>a)
            assertf(30+q.compress_size<=b-a<=q.compress_size+2**20,'Member bounds')
            original=self.range(a,b)
            self.fp.fp=Slice(original,a)
            buf=self.fp.read(q)
            assertf(len(buf)==q.file_size and zlib.crc32(buf)==q.CRC,'Member corrupt')
            put(p,buf)
        with p.open('rb') as h:
            check=0
            for block in iter(lambda:h.read(1048576),b''):check=zlib.crc32(block,check)
        assertf(p.stat().st_size==q.file_size and check==q.CRC,'File on disk changed')
        return p
    def close(self):self.fp.close()

def as_input(p,id_,h):
    return dict(path=str(p.resolve()),id=id_,split='external',sha256=h,seconds=180)
def full_hash(p):
    h=hashlib.sha256()
    with sf.SoundFile(p) as z:
        seen=0
        for block in z.blocks(blocksize=65536,dtype='int32',always_2d=True):
            h.update(np.ascontiguousarray(block,dtype='<i4').tobytes())
            seen+=len(block)
        assertf(seen==len(z),('Truncated samples',p))
    return h.hexdigest()
def bandwidth(p):
    with sf.SoundFile(p) as z:
        n=z.samplerate
        z.seek((len(z)-180*n)//2)
        h=np.hanning(n)
        low=high=0.
        for _ in range(18):
            a=z.read(n*10,dtype='float64').reshape(10,n,2)
            v=np.abs(np.fft.rfft(a*h[None,:,None],axis=1))**2
            low+=v[:,100:15000].sum()
            high+=v[:,17000:20000].sum()
    return float(10*np.log10((high+1e-30)/(low+1e-30)))
def characterize(ed,n,central):
    entry=ed.tracks[n]
    p=ed.member(n)
    info=dict(member=entry.filename,order=n,tracks=len(ed.tracks),edition=ed.fmt,crc32=f'{entry.CRC:08x}',
              origin=entry.header_offset,compressed=entry.compress_size,bytes=entry.file_size,
              source_sha=sha(p),reason='')
    try:a=sf.info(p)
    except sf.LibsndfileError as e:
        info.update(reason='unreadable member')
        return info
    info.update(format=a.format,subtype=a.subtype,rate=a.samplerate,channels=a.channels,frames=a.frames)
    valid={'flac':('FLAC',),'wav':('WAV','WAVEX','RF64')}[ed.fmt]
    if a.format not in valid or a.subtype not in ('PCM_16','PCM_24','PCM_32'):info.update(reason='format')
    elif a.channels!=2:info.update(reason='channel count')
    elif a.samplerate<44100:info.update(reason='low sample rate')
    elif a.frames<180*a.samplerate:info.update(reason='short')
    else:
        info['native_sha']=full_hash(p)
        if central:
            clip=pcm(as_input(p,ed.id,info['source_sha']))
            assertf(clip.shape==(8640000,2),p)
            if not clip.any():info['reason']='silent'
            elif np.array_equal(clip[:,0],clip[:,1]):info['reason']='dual mono'
            else:info.update(pcm_sha=hashb(clip.tobytes()),hf_db=bandwidth(p))
    return info

def recording(r):
    key=r['id']
    path=SRC/key/'primary.json'
    if path.exists():
        obj=read(path)
        assertf(obj['selection']==SELECTION and obj['id']==key,key)
        if obj['chosen']:assertf(sha(member_path(obj))==obj['chosen']['source_sha'],key)
        return obj
    ed=Edition(r,r['edition'])
    obj=dict(id=key,selection=SELECTION,chosen=None,examined=[],reason='no qualifying member')
    try:
        for n in range(len(ed.tracks)):
            x=characterize(ed,n,True)
            obj['examined'].append(x)
            if not x['reason']:
                obj.update(chosen=x,reason='')
                break
    finally:ed.close()
    save(path,obj)
    print(at(),key,'PRIMARY',obj['reason'] or obj['chosen']['member'],flush=True)
    return obj
def member_path(obs):
    c=obs['chosen']
    return SRC/obs['id']/c['edition']/(f"{c['order']:04d}."+c['edition'])
def basename(s):
    return ''.join(c for c in unicodedata.normalize('NFC',Path(s).stem).casefold() if c.isalnum())
def number(s):
    a=re.sub(r'^pn[0-9]+b?[_ .-]+','',Path(s).stem.lower())
    m=re.search(r'(?<![0-9])([0-9]{1,3})(?![0-9])',a)
    return int(m.group(1)) if m else None
def companion(r):
    key=r['id']
    obs=recording(r)
    c=obs['chosen']
    dst=SRC/key/'second.json'
    if dst.exists():return read(dst)
    if not c or not r['flac'] or not r['wav']:return dict(status='unavailable')
    ed=Edition(r,'wav')
    try:
        matching=[i for i,z in enumerate(ed.tracks) if basename(z.filename)==basename(c['member'])]
        pos=c['order']
        if len(matching)==1:n=matching[0]
        elif c['tracks']==len(ed.tracks) and number(c['member']) is not None and (
            number(c['member'])==number(ed.tracks[pos].filename)):n=pos
        else:
            result=dict(status='unclear correspondence',files=[q.filename for q in ed.tracks])
            save(dst,result)
            return result
        info=characterize(ed,n,False)
        fields=('frames','channels','rate','native_sha')
        info.update(status='unreadable' if info['reason'] else
                  'identical' if all(c[q]==info[q] for q in fields) else 'different')
        save(dst,info)
        print(at(),key,'COMPANION',info['status'],flush=True)
        return info
    finally:ed.close()

def main():
    p=argparse.ArgumentParser()
    p.add_argument('phase',choices=['source','second'])
    p.add_argument('--jobs',type=int,default=3)
    p.add_argument('--ids',nargs='*')
    args=p.parse_args()
    rows=[r for r in candidates() if not args.ids or r['id'] in args.ids]
    assertf(rows and 1<=args.jobs<=4,'Unknown ids or worker count')
    func=recording if args.phase=='source' else companion
    with lock('acquire-music'):
        failures={}
        with ThreadPoolExecutor(max_workers=args.jobs) as pool:
            futures={pool.submit(func,r):r['id'] for r in rows}
            for i,f in enumerate(as_completed(futures)):
                k=futures[f]
                try:
                    obj=f.result()
                    print(at(),'FINISHED',i+1,len(rows),k,obj.get('status',obj.get('reason','')) or 'eligible',flush=True)
                except Exception as e:
                    failures[k]=repr(e)
                    print(at(),'ERROR',k,repr(e)[:360],flush=True)
        save(SRC/(args.phase+'-failures.json'),failures)
        assertf(not failures,sorted(failures))

if __name__=='__main__':main()
