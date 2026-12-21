"""Label-supplied provenance and archive metadata only. No audio or scoring."""
from common_wf import *
import html,re,subprocess,unicodedata
from urllib.parse import urlparse,unquote,quote
from concurrent.futures import ThreadPoolExecutor
M=X/'meta'
C=M/'catalogo.html'
D=RESULT/'external'
SOURCE='https://pueblonuevo.cl/catalogo/'
def clean(s):
    return ' '.join(html.unescape(re.sub(r'<[^>]+>',' ',s)).split())
def fetch_page(p,url):
    if p.exists():return p.read_text(errors='replace')
    assertf(url.startswith((SOURCE,'https://archive.org/metadata/')),url)
    time.sleep(.7)
    b=subprocess.check_output(['curl','--proto','=https','-fsSL','--connect-timeout','10','--max-time','45',
        '--max-filesize','8388608','--retry','2','--retry-delay','4',url])
    assertf(len(b)>100,b[:30])
    if p.suffix=='.json':assertf(json.loads(b).get('files'),p)
    put(p,b)
    return b.decode(errors='replace')
def initial():
    h=fetch_page(C,SOURCE)
    assertf(sha(C)=='3a3e49fa1a358596af8923dccc4018b1b419e65392c94450dd6d28b7491fddd7',
            'Catalogue has changed. Use the dated manifest.')
    out=[]
    for ix,s in enumerate(h.split('class="release-square release-item"')[1:]):
        a=dict(re.findall(r'data-([a-z_]+)="(.*?)"',s.split('>',1)[0]))
        if a.get('licencia')!='cc_by_nc_sa' or a.get('pn_autoria')!='solo-album':continue
        if not ({'wav','flac'}&set(a.get('pn_soporte','').split())) or a.get('pn_formatos') not in ('album','ep'):continue
        rid=re.search('class="release_id">(.*?)<',s)[1]
        assertf(re.fullmatch(r'pn[A-Za-z0-9]+',rid),rid)
        url=re.search(r'data-pjax href="(https://pueblonuevo.cl/catalogo/[^"]+/)"',s)[1]
        artist=clean(re.search('class="release-author">(.*?)</span>',s,re.S)[1]).removeprefix('by ')
        title=clean(re.search('class="release-title">(.*?)</h1>',s,re.S)[1])
        out.append(dict(position=ix,id=rid,artist_id=a['autorid'],artist=artist,album=title,
            year=re.search('data-year=([0-9]+)',s)[1],other_ids=a.get('participaciones',''),
            page=url,medium=a['pn_soporte'],format=a['pn_formatos'],country=a.get('pn_pais',''),
            styles=a.get('pn_estilos','')))
    assertf(len(out)==len({q['id'] for q in out})==131,'Catalogue')
    return out

def links(s):
    return [html.unescape(a) for a in re.findall(r'''href\s*=\s*["']([^"']+)["']''',s,re.I)]

def eligible(r):
    rid=r['id']
    page=M/(rid+'.html')
    s=fetch_page(page,r['page'])
    all_links=links(s)
    license_urls=sorted(set(re.findall(r'creativecommons.org/licenses/([a-z-]+/[.0-9]+/(?:cl/)?)',s.lower())))
    zip_links=[a for a in all_links if re.match(r'https?://(?:www\.)?archive.org/download/[^/]+/[^?#]+\.zip(?:\?|$)',a,re.I)]
    ids=sorted(set(unquote(urlparse(a).path).split('/')[2] for a in zip_links))
    lines=[clean(p) for p in re.split(r'</p>|<br\s*/?>|\n',s,flags=re.I)]
    evidence=[p for p in lines if re.search(r'(?:ma[sś]teriza|mastering|mastered|masteriz|máster|masterización)',p,re.I)]
    notes=[p[:320] for p in evidence if len(p)<600]
    defaults=dict(license_page=' '.join(license_urls),html_sha=sha(page),archive='',license_ia='',master_terms=len(evidence),
       flac='',flac_size='',flac_md5='',flac_sha1='',wav='',wav_size='',wav_md5='',wav_sha1='',technical='')
    save(M/'credits'/(rid+'.json'),dict(cues=notes,links=sorted(set(zip_links))))
    if len(ids)!=1 or not re.fullmatch('[A-Za-z0-9_.-]+',ids[0]):
        defaults['technical']='archive-link'
        return dict(r,**defaults)
    aid=ids[0]
    defaults['archive']=aid
    data=json.loads(fetch_page(M/(aid+'.json'),'https://archive.org/metadata/'+aid))
    assertf(data['metadata']['identifier']==aid,'Identifier')
    lic=data['metadata'].get('licenseurl','')
    defaults['license_ia']=lic if type(lic)==str else ' '.join(lic)
    for fmt in ('flac','wav'):
        names={unquote(urlparse(a).path).split('/',3)[-1] for a in zip_links}
        candidates=[f for f in data['files'] if f['name'] in names and f['source']=='original'
                    and re.search(fmt,f['name'],re.I)]
        if len(candidates)!=1:continue
        item=candidates[0]
        defaults[fmt]=item['name']
        for field in ('size','md5','sha1'):defaults[fmt+'_'+field]=item[field]
    if not defaults['flac'] and not defaults['wav']:defaults['technical']='missing-original'
    return dict(r,**defaults)

def one(r):
    try:
        out=eligible(r)
        print(at(),r['id'],out['technical'] or 'metadata',out['master_terms'],flush=True)
        return out
    except Exception as e:
        print('FAILED',r['id'],repr(e)[:190],flush=True)

if __name__=='__main__':
    with lock('metadata'):
        items=initial()
        print('Label entries',len(items),writerows(D/'scope.csv',items),flush=True)
        with ThreadPoolExecutor(max_workers=2) as pool:
            rows=[q for q in pool.map(one,items) if q]
        print('Complete',len(rows),writerows(M/'checked.csv',rows))
        assertf(len(rows)==len(items),'Retry missing metadata or record failures before freezing')
