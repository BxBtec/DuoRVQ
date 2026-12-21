"""Select and screen the three panels without opening any probability models."""
from common_wf import *
import argparse,io
import numpy as np
from paths_lab import DATA,REPORT,QUARANTINE
from audit import profiles
from tokens import pcm
from replica_input import find_matches,cases as replication,fingerprint,PREVIOUS,DIR as REPL
from music import SRC,D,candidates,as_input,member_path,full_hash
from roster import EARLY
COHORTS=('external','replica','historical')
FOLDERS=dict(external='external',replica='replica',historical='test')
AUDIT=RESULT/'cohorts'
def write_locked(p,rows,keys=None):
    """Keep already frozen data byte-for-byte stable on an audit rerun."""
    if p.is_file():
        buf=io.StringIO()
        writer=csv.DictWriter(buf,fieldnames=keys or list(rows[0]),lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
        assertf(buf.getvalue().encode()==p.read_bytes(),('Frozen table differs',p))
        return sha(p)
    return writerows(p,rows,keys)
def prior_rows():
    rows=readcsv(REPORT/'muestra.csv')
    audit={r['id']:r for r in readcsv(WORK/'audit/sources.csv') if r['status']=='use'}
    assertf(len(audit)==686 and set(QUARANTINE)=={'track_0114924'},'Original audit')
    for r in rows:
        if r['id'] in audit:
            q=audit[r['id']]
            assertf(q['source_sha256']==r['sha256'] and q['artist']==r['artist'] and q['split']==r['split'],q)
    return rows,audit

def row(cohort,identity,artist,source,clip,*,mono=0,flag=0,hf='',dual='',other='',group=''):
    return dict(cohort=cohort,id=identity,artist=artist,sha256=source,pcm=clip,seconds=180,
           dual_mono=int(mono),acoustic_flag=int(flag),hf_db=hf,second_edition=dual,
           other_ids=other,performer_group=group or identity)
def check_rows(panel,rows):
    assertf(rows and len({r['id'] for r in rows})==len({r['artist'] for r in rows})==
            len({r['pcm'] for r in rows})==len(rows),'Incomplete artist panel')
    assertf(all(r['cohort']==panel and int(r['seconds'])==180 and len(r['pcm'])==64 for r in rows),panel)
    tr,checks=prior_rows()
    forbidden=[q for q in tr if q['split'] in ('train','dev')]
    for q in ('id','artist','sha256'):
        assertf({r[q] for r in forbidden}.isdisjoint({r[q] for r in rows}),q)
    assertf({r['pcm_sha256'] for r in checks.values() if r['split'] in ('dev','train')}.isdisjoint(
           {r['pcm'] for r in rows}),panel)
    print(panel,len(rows),'eligible',write_locked(AUDIT/(panel+'.csv'),rows),flush=True)

def history():
    tr,checks=prior_rows()
    out=[]
    for r in tr:
        if r['split']!='test':continue
        x=checks[r['id']]
        out.append(row('historical',r['id'],r['artist'],r['sha256'],x['pcm_sha256'],
                     mono=x['dual_mono'],flag=int(r['id']=='track_0121123')))
    assertf(len(out)==128,'Historical sample')
    check_rows('historical',out)
def replica():
    info={r['id']:r for r in readcsv(REPL/'fuentes.csv')}
    assertf(len(info)==128,'Replication audit not complete')
    cases=replication()
    rows=[]
    for r in cases:
        x=info[r['id']]
        assertf(x['source']==r['sha256'] and x['artist']==r['artist'] and int(x['frames'])==8640000,r['id'])
        rows.append(row('replica',r['id'],r['artist'],r['sha256'],x['pcm'],mono=x['mono'],flag=x['flag']))
    write_locked(AUDIT/'replica-sources.csv',list(info.values()))
    write_locked(AUDIT/'replica-matches.csv',readcsv(REPL/'cruces.csv'))
    check_rows('replica',rows)

def build_index():
    prior,checked=prior_rows()
    lookup={r['id']:r for r in prior+readcsv(PREVIOUS/'muestra.csv')+replication()}
    vectors={}
    pcm_hashes=set()
    for t,q in checked.items():
        with np.load(WORK/'spectral'/(t+'.npz')) as z:
            assertf(str(z['pcm_hash'])==q['pcm_sha256'],t)
            vectors[t]=z['spec']
            pcm_hashes.add(q['pcm_sha256'])
    for q in readcsv(PREVIOUS/'fuentes.csv'):
        if int(q['channels'])!=2:continue
        t=q['id']
        rec,v=fingerprint(lookup[t])
        assertf(rec['pcm']==q['pcm'],t)
        vectors[t]=v
        pcm_hashes.add(q['pcm'])
    assertf(len(vectors)==749,'Reference audit incomplete')
    for q in readcsv(AUDIT/'replica.csv'):
        t=q['id']
        rec,v=fingerprint(lookup[t])
        assertf(rec['pcm']==q['pcm'],t)
        vectors[t]=v
        pcm_hashes.add(q['pcm'])
    return lookup,vectors,pcm_hashes

def parse_release(r):
    ident=r['id']
    obs=read(SRC/ident/'primary.json')
    chosen=obs['chosen']
    second=SRC/ident/'second.json'
    extra=read(second) if chosen and r['flac'] and r['wav'] else dict(status='unavailable')
    obj=dict(id=ident,artist='pn_'+r['artist_id'],reason=obs['reason'],examined=len(obs['examined']),
        second_edition=extra['status'])
    for field in ('member','source_sha','native_sha','rate','frames','subtype','crc32','bytes'):
        obj['second_'+field]=extra.get(field,'')
    for field in ('edition','member','crc32','order','origin','tracks','compressed','bytes','format',
                  'subtype','rate','frames','channels','source_sha','native_sha','pcm_sha','hf_db'):
        obj[field]=(chosen or {}).get(field,'')
    if not chosen:return obj,None,None
    p=member_path(obs)
    assertf(sha(p)==chosen['source_sha'] and full_hash(p)==chosen['native_sha'],ident)
    inp=as_input(p,ident,chosen['source_sha'])
    audio=pcm(inp)
    assertf(hashb(audio.tobytes())==chosen['pcm_sha'] and audio.shape==(8640000,2),ident)
    if extra.get('native_sha'):
        second_file=SRC/ident/'wav'/(f"{extra['order']:04d}.wav")
        assertf(sha(second_file)==extra['source_sha'] and full_hash(second_file)==extra['native_sha'],second_file)
        agree=all(chosen[k]==extra[k] for k in ('native_sha','rate','frames','channels'))
        assertf(agree==(extra['status']=='identical'),ident)
    return obj,inp,profiles(audio)

def external():
    roster=candidates()
    lookup,vectors,observed=build_index()
    seen={r['sha256'] for r in lookup.values()}
    order={q['id']:int(q['position']) for q in roster}
    by_id={q['id']:q for q in roster}
    releases={}
    ids=[]
    notes=[]
    print('Reference index',len(vectors),flush=True)
    for r in roster:
        t=r['id']
        rec,inp,v=parse_release(r)
        releases[t]=rec
        for c in read(SRC/t/'primary.json')['examined']:
            notes.append(dict(id=t,member=c['member'],sha256=c['source_sha'],crc32=c['crc32'],bytes=c['bytes'],
                   reason=c['reason'],order=c['order'],rate=c.get('rate',''),frames=c.get('frames',''),
                   channels=c.get('channels',''),subtype=c.get('subtype','')))
        if rec['reason']:continue
        if rec['source_sha'] in seen or rec['pcm_sha'] in observed:
            rec['reason']='source or clip duplicate'
            continue
        ids.append(t)
        vectors[t]=v
        observed.add(rec['pcm_sha'])
        seen.add(rec['source_sha'])
        lookup[t]=inp
    matches=find_matches(vectors,ids,lookup)
    assertf(len(matches)==15*len(ids),'External acoustic audit')
    flags=set()
    for m in matches:
        if not m['review']:continue
        flag=m['a'] if m['b'] not in order else max((m['a'],m['b']),key=order.get)
        flags.add(flag)
        releases[flag]['reason']='acoustic overlap'
    rows=[]
    for t,q in releases.items():
        if q['reason']:continue
        original=by_id[t]
        rows.append(row('external',t,q['artist'],q['source_sha'],q['pcm_sha'],
            hf=q['hf_db'],dual=q['second_edition'],other=original['other_ids'],group=original['group']))
    print('External QC',len(ids),'scanned',len(flags),'flags',flags,flush=True)
    write_locked(D/'members.csv',notes)
    write_locked(D/'sources.csv',list(releases.values()))
    write_locked(D/'matches.csv',matches)
    check_rows('external',rows)
def selected(panel):
    assertf(panel in COHORTS,panel)
    return readcsv(AUDIT/(panel+'.csv'))
def source_rows(panel):
    if panel=='external':
        result=[]
        for r in selected(panel):
            p=member_path(read(SRC/r['id']/'primary.json'))
            result.append(as_input(p,r['id'],r['sha256']))
        return result
    table={r['id']:r for r in readcsv(EARLY[2 if panel=='replica' else 0])}
    return [table[q['id']] for q in selected(panel)]

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('panels',nargs='+',choices=COHORTS)
    with lock('cohorts'):
        for panel in p.parse_args().panels:
            dict(historical=history,replica=replica,external=external)[panel]()
