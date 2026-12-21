"""Additional secondary label. Input selection has no dependency on predictors."""
from common_wf import *
from transfer_list import PRE,POST,attest,allowed_url,D
from cohort import (build_index,source_rows,write_locked,AUDIT,check_rows,row,profiles,
                    pcm,find_matches)
from music import Edition,Slice,allowed,sortname,full_hash,characterize
from concurrent.futures import ThreadPoolExecutor,as_completed
import argparse,zipfile,re

ROSTER=D/'releases.csv'
STORE=X/'extra/source'
def candidates():
    attest(PRE)
    attest(POST)
    assertf(sha(ROSTER)=='e75a25c1a729be4222f6e9492f7a7fe78354df27077abbf0a97aa1c56a89859b','Additional roster')
    return readcsv(ROSTER)

class Original(Edition):
    def __init__(self,r):
        self.id=r['id']
        self.fmt='flac'
        self.url=r['flac']
        self.size=int(r['zip_bytes'])
        assertf(re.fullmatch(r'or\d{3}',self.id) and allowed_url(self.url) and
                r['release_license'] in ('by-nc-sa/3.0/','by-nc-sa/4.0/') and
                131072<self.size<2**31 and not r['reason'],self.id)
        self.folder=STORE/self.id/self.fmt
        self.folder.mkdir(parents=True,exist_ok=True)
        off=self.size-131072
        self.tail=Slice(self.range(off,self.size),off)
        z=zipfile.ZipFile(self.tail)
        self.fp=z
        self.tracks=sorted([p for p in z.infolist() if allowed(p,self.fmt)],key=sortname)
        self.ends=sorted([p.header_offset for p in z.infolist()]+[z.start_dir])
        assertf(len(z.infolist())<10000,'Too many members')

def chosen_file(info):
    return STORE/info['id']/'flac'/(f"{info['chosen']['order']:04d}.flac")
def recording(r):
    key=r['id']
    path=STORE/key/'primary.json'
    if path.exists():
        info=read(path)
        assertf(info['selection']==sha(ROSTER) and info['id']==key,key)
        if info['chosen']:assertf(sha(chosen_file(info))==info['chosen']['source_sha'],key)
        return info
    ed=Original(r)
    info=dict(id=key,selection=sha(ROSTER),chosen=None,examined=[],reason='no qualifying member')
    try:
        for i in range(len(ed.tracks)):
            q=characterize(ed,i,True)
            info['examined'].append(q)
            if not q['reason']:
                info.update(chosen=q,reason='')
                break
    finally:ed.close()
    save(path,info)
    return info

def acquire(roster,jobs):
    errors={}
    assertf(1<=jobs<=3,'Parallel download limit')
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        todo={pool.submit(recording,r):r['id'] for r in roster}
        for i,f in enumerate(as_completed(todo),1):
            try:
                result=f.result()
                print(at(),i,len(roster),todo[f],result['reason'] or 'provisional',flush=True)
            except Exception as e:
                errors[todo[f]]=str(e)[:240]
                print(at(),todo[f],errors[todo[f]],flush=True)
    save(STORE/'failures.json',errors)
    assertf(not errors,('Recheck failed transfers',sorted(errors)))

def source(info):
    c=info['chosen']
    return dict(id=info['id'],path=str(chosen_file(info).resolve()),split='transfer',
                sha256=c['source_sha'],seconds=180)
def transfer_inputs():
    return [source(read(STORE/r['id']/'primary.json')) for r in readcsv(AUDIT/'transfer.csv')]

def panel():
    roster=candidates()
    lookup,collection,observed=build_index()
    primary={r['id']:r for r in readcsv(AUDIT/'external.csv')}
    print('Previously checked IDs',len(collection),'primary',len(primary),flush=True)
    for q in source_rows('external'):
        name=q['id']
        a=pcm(q)
        ident=hashb(a.tobytes())
        assertf(primary[name]['pcm']==ident and name not in collection,name)
        observed.add(ident)
        collection[name]=profiles(a)
        lookup[name]=q
    seen={r['sha256'] for r in lookup.values()}
    ordered={r['id']:int(r['position']) for r in roster}
    releases={}
    tracks=[]
    queued=[]
    for r in roster:
        key=r['id']
        info=read(STORE/key/'primary.json')
        assertf(info['selection']==sha(ROSTER) and info['id']==key,key)
        c=info['chosen']
        q=dict(id=key,artist='bloc_'+r['artist_key'],reason=info['reason'],examined=len(info['examined']))
        for x in ('member','crc32','order','origin','tracks','compressed','bytes','format','subtype',
                  'rate','frames','channels','source_sha','native_sha','pcm_sha','hf_db'):
            q[x]=(c or {}).get(x,'')
        releases[key]=q
        for t in info['examined']:
            tracks.append(dict(id=key,member=t['member'],order=t['order'],reason=t['reason'],
                  sha256=t['source_sha'],crc32=t['crc32'],bytes=t['bytes'],rate=t.get('rate',''),
                  frames=t.get('frames',''),channels=t.get('channels',''),subtype=t.get('subtype','')))
        if not c:continue
        p=chosen_file(info)
        assertf(sha(p)==c['source_sha'] and full_hash(p)==c['native_sha'],key)
        raw=source(info)
        a=pcm(raw)
        assertf(hashb(a.tobytes())==c['pcm_sha'] and a.shape==(8640000,2),key)
        if c['pcm_sha'] in observed or c['source_sha'] in seen:
            q['reason']='source or clip duplicate'
            continue
        collection[key]=profiles(a)
        lookup[key]=raw
        seen.add(c['source_sha'])
        observed.add(c['pcm_sha'])
        queued.append(key)
    matches=find_matches(collection,queued,lookup)
    assertf(len(matches)==15*len(queued),'Acoustic screen')
    for m in matches:
        if int(m['review']):
            marked=max((m['a'],m['b']),key=ordered.get) if m['b'] in ordered else m['a']
            releases[marked]['reason']='acoustic overlap'
    rows=[]
    for r in roster:
        q=releases[r['id']]
        if q['reason']:continue
        out=row('transfer',r['id'],q['artist'],q['source_sha'],q['pcm_sha'],hf=q['hf_db'],group=r['group'])
        rows.append(dict(out,master_credit=int(bool(r['master'])),hiphop=int(r['hiphop'])))
    print('Secondary label',len(queued),'scanned',len(rows),'eligible',flush=True)
    write_locked(D/'members.csv',tracks)
    write_locked(D/'sources.csv',list(releases.values()))
    write_locked(D/'matches.csv',matches)
    check_rows('transfer',rows)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('task',choices=('source','panel'))
    p.add_argument('--jobs',type=int,default=2)
    p.add_argument('--ids',nargs='+')
    a=p.parse_args()
    if a.task=='source':
        with lock('acquire-music'):
            releases=[r for r in candidates() if not a.ids or r['id'] in a.ids]
            assertf(releases,'No releases')
            acquire(releases,a.jobs)
    elif a.task=='panel':
        with lock('cohorts'):panel()
