"""Descriptive post-hoc split of the SpectroStream pilot by the original saving only."""
from collections import Counter
from mp3_panel import PILOT as SOURCE
from common_wf import assertf, readcsv

PILOT=SOURCE/'resultados'


def breakdown(ss):
    # Use complete integer bytes across all eight seeds, without a rounded cutoff.
    totals=Counter()
    for r in readcsv(PILOT/'archivos.csv'):
        if r['fit']=='WF1' and r['test'] in ('wav','mp3'):
            totals[r['id'],r['test'],r['arm']]+=int(r['bytes'])
    def label(i):
        now,lag=(totals[i,'wav',a] for a in ('now','lag'))
        return 'loss' if now>lag else 'win' if now<lag else 'tie'
    groups={}
    tracks=ss['records']
    assertf(len(tracks)==20 and len(totals)==4*len(tracks),'Pilot events')
    for name in ('loss','win','tie'):
        ids=sorted(i for i in tracks if label(i)==name)
        if not ids:
            continue
        t=groups[name]={'initial':name,'n':len(ids),'ids':ids}
        for v,key in (('wav','original'),('mp3','mp3')):
            for a,arm in (('now','current'),('lag','past')):
                count=sum(totals[i,v,a] for i in ids)
                assertf(count==sum(tracks[i][v+'_'+a]*8 for i in ids),('Seed totals',name,key,arm))
                t[key+'_'+arm]=count
            a,b=t[key+'_current'],t[key+'_past']
            t[key+'_pct']=100*(b-a)/b
            t[key+'_wins']=sum(totals[i,v,'now']<totals[i,v,'lag'] for i in ids)
        t['shift_pp']=t['mp3_pct']-t['original_pct']
    assertf(set(groups)=={'loss','win'} and groups['loss']['n']==groups['loss']['mp3_wins']==ss['flips']==14
            and groups['win']['n']==groups['win']['mp3_wins']==6,'Reassess post-hoc interpretation')
    for v,key in (('wav','original'),('mp3','mp3')):
        for a,arm in (('now','current'),('lag','past')):
            assertf(sum(g[key+'_'+arm] for g in groups.values())==
                    ss['summary']['WF1/pueblo20/'+v][a+'_bytes'],'Groups must recover the full pilot')
    return groups


def as_rows(ss):
    return [dict(p,ids=' '.join(p['ids'])) for p in breakdown(ss).values()]
