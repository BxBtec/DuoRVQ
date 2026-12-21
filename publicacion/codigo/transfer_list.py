"""Pre-audio eligibility and frozen release list for the additional label."""
from common_wf import *
from other_label import META,screen,EARLY,norm,aliases
import re,subprocess,argparse
from collections import Counter
D=RESULT/'transfer'
PRE=PROTO/'transfer-plan.sha256'
POST=PROTO/'transfer-releases.sha256'
SUPPORT=PROTO/'transfer-credits.json'
BASE='https://assets.blocsonic.com/'
LINKED=(('or003','or011','or018','or022','or032','or046','or057','or080'),
        ('or004','or043','or060','or101'),('or017','or088','or089','or090','or102','or103'),
        ('or095','or104'))
AKA={'or001':['Eli and the Mannings'],'or004':['Eddie Palmer'],'or005':['Gregory Davis'],
    'or017':['13aDLucK'],'or018':['How Now Lau','Leo Warner'],'or020':['CM Lugo'],
    'or033':['Bryan McCorvey'],'or035':['Christopher Alvarado','M.Nomized'],
    'or043':['Christine Annarino','Eddie Palmer'],'or071':['BlakJak'],'or080':['DJ Murtle'],
    'or088':['Tirade','David Snyder'],'or089':['KIN','BADLUCK'],
    'or090':['BADLUCK','C-Doc'],'or095':['Graphic Melee','Ant The Symbol'],
    'or098':['Randal Helm'],'or101':['Derek Rutter','Eddie Palmer'],'or103':['David Snyder']}
def attest(path):
    for row in path.read_text().splitlines():
        h,name=row.split('  ',1)
        assertf(sha(ROOT/name)==h,name)
def allowed_url(url):
    return url.startswith(BASE) and bool(re.fullmatch(
           r'https://assets\.blocsonic\.com/(?:releases/originals|archive/download)/[A-Za-z0-9-]+/[\w.-]+_FLAC\.zip',url,re.I))
def length(q):
    path=META/'headers'/(q['id']+'.json')
    url=q['flac']
    assertf(allowed_url(url),url)
    if path.is_file():
        header=read(path)
        assertf(header['url']==url,'Changed URL')
        return header['bytes']
    response=subprocess.check_output(['curl','-fsSLI','--proto','=https','--proto-redir','=https',
               '--retry','3','--retry-all-errors','--connect-timeout','20','--max-time','90',url])
    final=response.decode('latin1').strip().split('\r\n\r\n')[-1]
    m=re.search('(?im)^content-length: *([0-9]+)',final)
    assertf(m and re.match(r'HTTP/\S+ 200',final) and 131072<int(m[1])<2**31,url)
    size=int(m[1])
    save(path,dict(url=url,bytes=size))
    time.sleep(.6)
    return size
def headers():
    notes=META/'notes.csv'
    if not notes.exists():notes=META/'notes.partial.csv'
    for q in readcsv(notes):
        if q['reason'] or not q['booklet_sha']:continue
        try:print(at(),q['id'],length(q),flush=True)
        except (ValueError,subprocess.SubprocessError) as e:print(at(),q['id'],str(e)[:150],flush=True)
def decide(source,live):
    scope=readcsv(D/'scope.csv')
    original=list(screen(scope))
    assertf(len(original)==len(source)==156,'Catalogue')
    credits=read(SUPPORT)
    prior=set()
    for path in EARLY:
        for r in readcsv(path):prior.update(aliases(r['credit'].rsplit(' by ',1)[-1]))
    for x in readcsv(RESULT/'external/releases.csv'):prior.update(x['aliases'].split('|'))
    rows=[]
    for base,t in zip(original,source):
        key=base['id']
        assertf(all(base[f]==t[f] for f in base if f!='reason'),key)
        names=aliases(t['credited'])|{norm(t['artist_key'])}
        names.update(norm(u) for u in AKA.get(key,[]))
        note=credits.get(key,{})
        reason=base['reason'] or t['reason']
        if not reason:
            if t['release_license']!=base['license'].replace(' ','/')+'/':reason='release rights'
            elif names&prior:reason='overlapping alias'
            elif note.get('excluded'):reason=note['excluded']
            elif not t['booklet_sha'] or t['error']:reason='booklet unavailable'
            elif not allowed_url(t['flac']):reason='unsupported URL'
        if live:
            path=META/'headers'/(key+'.json')
            size=str(read(path)['bytes']) if path.is_file() else ''
        else:size=t['zip_bytes']
        if not reason:
            assertf(size and 131072<int(size)<2**31,('Check header',key))
        new={k:q for k,q in t.items() if k not in ('error','zip_bytes','master','master_page','aliases','group','hiphop')}
        new.update(reason=reason,zip_bytes=size,master=note.get('name',''),master_page=note.get('page',''),
             aliases='|'.join(sorted(names)),hiphop=str(int('hip-hop' in t['genres'].split('|'))),
             group=next((g[0] for g in LINKED if key in g),key))
        rows.append(new)
    assertf(set(credits).issubset({r['id'] for r in rows}),credits.keys())
    return rows
def run(live):
    attest(PRE)
    if live:source=readcsv(META/'notes.csv')
    else:
        attest(POST)
        source=[dict(r,error='') for r in readcsv(D/'decisions.csv')]
    rows=decide(source,live)
    elig=[q for q in rows if not q['reason']]
    print('Releases',len(rows),'Eligible',len(elig),Counter(q['reason'] for q in rows))
    print('Named',sum(bool(q['master']) for q in elig),'Tagged hip-hop',sum(int(q['hiphop']) for q in elig),
          'Linked groups',len(set(q['group'] for q in elig)))
    for path,raw in [(D/'decisions.csv',rows),(D/'releases.csv',elig)]:
        if path.exists():assertf(raw==readcsv(path),path)
        elif live:print(writerows(path,raw))
    if live:
        items=[PRE,SUPPORT,CODE/'transfer_list.py',PROTO/'transfer-notes.md',D/'decisions.csv',D/'releases.csv']
        content=''.join(f'{sha(p)}  {p.relative_to(ROOT)}\n' for p in items).encode()
        if POST.is_file():assertf(POST.read_bytes()==content,'Existing transfer lock differs')
        else:put(POST,content)
    attest(POST)
    print('Supplementary roster',sha(POST))
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('step',choices=['headers','freeze','verify'])
    args=p.parse_args()
    with lock('transfer-list'):
        if args.step=='headers':headers()
        else:run(args.step=='freeze')
