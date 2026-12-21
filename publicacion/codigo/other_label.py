"""Catalogue-only inspection of the independent blocSonic Originals list."""
from common_wf import *
import argparse,subprocess,re,html
from urllib.parse import urlparse
from roster import aliases,norm,EARLY
import zipfile,io,shutil
from collections import Counter
DOMAIN='https://blocsonic.com'
BASEURL=DOMAIN+'/releases/type/originals/'
META=X/'extra/meta'
def fetch(path,url):
    if not path.exists():
        assertf(url.startswith(DOMAIN+'/releases/'),url)
        path.parent.mkdir(parents=True,exist_ok=True)
        part=path.with_suffix('.part')
        subprocess.run(['curl','--proto','=https','--proto-redir','=https','-fsSL','--retry','2',
            '--connect-timeout','20','--max-time','80','--max-filesize','3000000',
            '--output',part,url],check=True)
        assertf(b'blocSonic' in part.read_bytes(),path)
        part.rename(path)
        time.sleep(.7)
    return path.read_text()
def clean(s):
    return ' '.join(html.unescape(re.sub('<[^>]*>',' ',s)).split())
def listing():
    records=[]
    for page in range(1,14):
        url=BASEURL+str(page)+'/'
        src=META/f'catalogue-{page}.html'
        raw=fetch(src,url)
        assertf('/releases/type/originals/13/' in raw and f'Originals music release catalog - Page {page}' in raw,url)
        items=re.findall(r'<h3 class="body"[^>]*>\s*<a href="(/releases/[^"]+)"[^>]*>(.*?)</a>(.*?)</h3>(.*?)ReleaseBrowserRowLicense(.*?)</div>',raw,re.S)
        assertf(len(items)==12 if page<13 else 0<len(items)<=12,(page,len(items)))
        for href,title,by,info,lic in items:
            artist=clean(by)
            assertf(artist.startswith('by ') and re.fullmatch(r'/releases/[\w-]+/[\w-]+/',href),href)
            key='or%03d'%(len(records)+1)
            records.append(dict(position=len(records)+1,id=key,credited=artist[3:],artist_key=href.split('/')[2],
               title=clean(title),url=DOMAIN+href,year=re.search(r'year/(\d{4})/',info)[1],
               genres='|'.join(re.findall(r'/genre/([^/]+)/',info)),
               license=clean(lic.split('License:</h4>')[-1]).lower(),catalogue=page,page_sha=sha(src)))
    assertf(len(set(r['url'] for r in records))==len(records),'Repeated entries')
    print(len(records),'records',len({r['artist_key'] for r in records}),'artist slugs',
          Counter(r['license'] for r in records),flush=True)
    print(writerows(META/'scope.csv',records))
    return records
def screen(rows):
    prior=set()
    for p in EARLY:
        for r in readcsv(p):prior.update(aliases(r['credit'].rsplit(' by ',1)[-1]))
    for q in readcsv(RESULT/'external/releases.csv'):prior.update(q['aliases'].split('|'))
    selected=set()
    for z in rows:
        names=aliases(z['credited'])|{norm(z['artist_key'])}
        if z['license'] not in ('by-nc-sa 3.0','by-nc-sa 4.0'):r='license'
        elif names&prior:r='overlap with prior credited act'
        elif z['artist_key']=='various-artists' or re.search('remix|remaster|anniversary|edition|reissue|re-issue|posse cuts',z['title'],re.I):
            r='various, remix or special edition'
        elif names&selected:r='later occurrence of same act'
        else:
            r=''
            selected.update(names)
        yield dict(z,reason=r)
def booklet(src,href):
    assertf(href.startswith('https://assets.blocsonic.com/') and href.lower().endswith('.pdf.zip'),href)
    archive=src.with_suffix('.zip')
    if not archive.exists():
        part=archive.with_suffix('.tmp')
        subprocess.run(['curl','--proto','=https','--proto-redir','=https','-fsSL',
                '--connect-timeout','30','--retry','2','--retry-delay','5','--max-time','170',
                '--max-filesize',str(64*1024**2),'--output',part,href],check=True)
        part.replace(archive)
    with zipfile.ZipFile(archive) as z:
        books=[x for x in z.infolist() if x.filename.lower().endswith('.pdf') and
               not any(t.startswith('.') or t=='__MACOSX' for t in Path(x.filename).parts)]
        assertf(len(books)==1 and books[0].file_size<=120*1024**2 and not books[0].flag_bits&1,'PDF archive')
        data=z.read(books[0])
    assertf(data.startswith(b'%PDF-'),'Bad booklet type')
    out=subprocess.check_output(['pdftotext','-layout','-','-'],input=data,timeout=90)
    put(src.with_suffix('.txt'),out)
    return hashb(data)
def notes(rows):
    out=[]
    for t in screen(rows):
        q=dict(t,release_sha='',release_license='',pdf='',booklet_sha='',flac='',also24='',error='')
        out.append(q)
        if q['reason']:continue
        src=META/(t['id']+'.html')
        try:
            raw=fetch(src,t['url'])
            lic=sorted(set(re.findall(r'href="https?://creativecommons.org/licenses/([^"]+)"',raw)))
            hrefs=[html.unescape(v) for v in re.findall(r'href="(https://assets.blocsonic.com/[^"]+)"',raw)]
            docs=[v for v in hrefs if v.lower().endswith('.pdf.zip')]
            flac=[v for v in hrefs if 'flac' in v.lower() and v.lower().endswith('.zip')]
            std=[v for v in flac if v.lower().endswith('_flac.zip') and not '24bit' in v.lower()]
            q.update(release_sha=sha(src),release_license='|'.join(lic),pdf=docs[0] if len(docs)==1 else '',
                     flac=std[0] if len(std)==1 else '',also24='|'.join(v for v in flac if v not in std))
            if lic!=[t['license'].replace(' ','/')+'/']:q['reason']='conflicting license'
            elif not q['flac'] or not q['pdf']:q['reason']='missing or ambiguous asset'
            else:q.update(booklet_sha=booklet(src,q['pdf']))
        except (ValueError,zipfile.BadZipFile,subprocess.SubprocessError) as e:
            q['error']=str(e)[:90]
        print(at(),q['id'],q['reason'] or q['error'] or 'checked',flush=True)
        writerows(META/'notes.partial.csv',out)
    print('Metadata',len(out),sum(bool(r['booklet_sha']) for r in out),'with booklets',
          writerows(META/'notes.csv',out))
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('stage',choices=['list','preview','notes'])
    args=parser.parse_args()
    with lock('other-catalogue'):
        r=listing()
        if args.stage=='notes':notes(r)
        if args.stage=='preview':
            approved=[t for t in r if t['license'] in ('by-nc-sa 4.0','by-nc-sa 3.0','by-sa 4.0','by 4.0')]
            for t in approved[:2]+approved[-2:]:fetch(META/(t['id']+'.html'),t['url'])
