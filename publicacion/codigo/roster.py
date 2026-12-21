"""Materialize the metadata-only roster, keeping all release-level exclusions."""
from common_wf import *
from catalogue import M,D
from collections import Counter
import unicodedata,re
REPL=ROOT/'06_pareto/resultados/replica/muestra.csv'
EARLY=[ROOT/'06_pareto/muestra.csv',ROOT/'06_pareto/resultados/reinicios/muestra.csv',REPL]
# Additional primary aliases from the label release notes and biographies.
ADDITIONAL={
'pn0251':['José Gallardo Arbeláez','Música Inmobiliaria'],
'pn237':['La Terror','SPBDD'],'pn225':['Pablo Reche'],'pn214':['Juan Ignacio Morales'],
'pn212':['Felipe Baradit Stevenson'],'pn193':['Eduardo Yáñez Torres','Zacarías Malden'],
'pn162':['Ricardo Monsalve Pavez'],'pn129':['Martín Castro'],'pn119':['Sergio Sánchez'],
'pn111':['Miguel Conejeros'],'pn093':['Jose Jünemann'],'pn080':['Iñaki Muñoz'],
'pn072':['Antonio Díaz'],'pn070':['Lars Graugaard'],'pn068':['André Tejo'],
'pn058':['José Manuel Cerda','ESDLCP']}
# Shared performers between different credited groups. Sensitivity only.
LINKS=(('pn250','pn187'),('pn209','pn188'),('pn202','pn186'),
       ('pn175B','pn114'),('pn123','pn034'),('pn130','pn070','pn057','pn046'))
def norm(s):
    return ''.join(c for c in unicodedata.normalize('NFKD',s).casefold() if c.isalnum())
def aliases(s):
    return {norm(t) for t in [s,re.sub(r'\([^)]*\)','',s),*re.findall(r'\(([^)]+)\)',s)] if norm(t)}
def planned():
    source=M/'checked.csv'
    assertf(sha(source)=='30f61af8bc7e2d403a6f0d9f3f2b25adbd20f87b69f00ab6cf77444b9c55752e',source)
    checked=readcsv(source)
    assertf(len(checked)==131,'Missing entries')
    prior=set()
    for path in EARLY:
        for row in readcsv(path):prior.update(aliases(row['credit'].rsplit(' by ',1)[-1]))
    master=read(PROTO/'credits.json')
    rows=[]
    assigned={}
    authors={}
    for r in checked:
        rid=r['id']
        lic=r['license_page']
        names=aliases(r['artist'])|{norm(q) for q in ADDITIONAL.get(rid,[])}
        hit=sorted(names&prior)
        already=sorted({assigned[n] for n in names if n in assigned})
        if lic not in ('by-nc-sa/4.0/','by-nc-sa/3.0/') or not r['license_ia'].endswith('/licenses/'+lic):
            reason='rights-ambiguous'
        elif r['technical']:reason=r['technical']
        elif r['master_terms']=='0' or rid=='pn136':reason='no-specific-master-credit'
        elif rid in ('pn171','pn217'):reason='remaster-or-designated-remix'
        elif hit:reason='previous-name-'+hit[0]
        elif r['artist_id'] in authors:reason='same-artist-'+authors[r['artist_id']]
        elif already:reason='same-artist-'+already[0]
        else:
            assertf(rid in master,(rid,'Unreviewed credit'))
            reason=''
            authors[r['artist_id']]=rid
            for n in names:assigned[n]=rid
        group=next((g[0] for g in LINKS if rid in g),rid)
        rows.append(dict(r,mastering=master.get(rid,''),aliases='|'.join(sorted(names)),group=group,
                         reason=reason,edition=('flac' if r['flac'] else 'wav') if not reason else ''))
    return rows
def main():
    items=planned()
    eligible=[r for r in items if not r['reason']]
    print('All',len(items),Counter(r['reason'].split('-pn')[0] for r in items))
    print('Eligible',len(eligible),'two editions',sum(bool(r['flac'] and r['wav']) for r in eligible),
          'original release bytes',sum(int(r[r['edition']+'_size']) for r in eligible))
    print('Artist aliases / names',[(r['id'],r['reason']) for r in items if 'previous-name' in r['reason']
          or r['id'] in ('pn215','pn104')])
    for dst,rows in [(D/'decisions.csv',items),(D/'releases.csv',eligible)]:
        if dst.is_file():
            for r in rows:assertf(all(type(v)==str for v in r.values()),'Schema')
            assertf(readcsv(dst)==rows,'Release roster changed')
        print(dst.name,writerows(dst,rows))
if __name__=='__main__':main()
