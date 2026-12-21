"""Local pre-test inventory. No network timestamp or claim of preregistration."""
from paths_lab import WORK,ROOT,HERE,REPORT,TOKENS,OLD,QUARANTINE,put,sha
from corpus import rank
from tokens import get_cases
from datetime import datetime,timezone
from pathlib import Path
import argparse,csv,json,hashlib

EXT={'ec':'ecdc','ss':'ss','mn':'mn'}
SEAL=REPORT/'seleccion.json'
CONTRACT=['protocolo','ampliacion','depuracion','estereo','control_externo','canciones','energia','extension','robustez','insumos']
COMMON=['fixed.hpp','predict.hpp','memory.hpp','histogram.hpp','coder.hpp','codec.cpp',
        'streams.py','recode.py','tokens.py','moss.py','reference.py','paths_lab.py',
        'corpus.py','selection.py','score.py','families.py','compare.py','neural.py',
        'traditional.py','budget.py','metrics.py','export.py','histogram.py','train.py',
        'joint.py','teacher.py','correct.py','books.py','adapt.hpp','prefix.py',
        'regression.py','atoms.py','stereo.py','lattice.py','spatial.py','panel.py',
        'mu.py','tiles.py','phase.py','side_targets.py','side_train.py','side_probe.py',
        'ss_cpu.py','ss_export.py','bench.py','ss_budget.py','ss_dsp.py','ss_dsp.cpp',
        'ss_winograd.hpp','nano_arrays.py','nano_cpu.py','nano_dsp.cpp','recipes.py',
        'recipes.json','fetch.py','challengers.py','frontier.py','transport.py',
        'style.hpp','style.py','precision.py','scalable.py','folded.py','evidence.py',
        'exact_report.py','panel_report.py','ladder.py','public_dictionary.py','calibration.py',
        'outdomain.py','online.hpp','online.py','image_dsp.py','image_dsp.cpp','external.py',
        'compact_model.py','library.py','portable.cpp','song.py','song_study.py','song_metrics.py',
        'pooling.py','subpixel.cpp','subpixel.py','subpixel_train.py','subpixel_data.py',
        'plan.py','innovation.py','moss_v2.py','check_short.py','passbands.py',
        'player.cpp','player_net.hpp','audio_fft.hpp','tests.py','portable_test.py',
        'tilt.hpp','tilt.py','transfer_probe.py','float_lm.py',
        'master_pack.py','compact_play.py','master_expand.js','intervention.py','suite.py','robust.py','inputs.py',
        'master_report.py']


def require(v,msg):
    if not v: raise ValueError(str(msg))


def root_files():
    roots={str(p.relative_to(ROOT)):sha(p) for p in [HERE/s for s in COMMON]}
    for name in CONTRACT:
        src=REPORT/(name+'.sha256')
        for line in src.read_text().splitlines():
            d,k=line.split('  ',1)
            require(sha(ROOT/k)==d,k)
            roots[k]=d
        roots[str(src.relative_to(ROOT))]=sha(src)
    return roots


def verify_fit(name,kind,all_fit,all_val,seen):
    if name in seen:
        require(seen[name]['codec']==kind,name)
        return
    require(name=='meta8' or name.startswith(('final_','base_')),name)
    p=WORK/'models'/(name+'.rvq')
    require(p.is_file(),p)
    m=dict(predictor_sha256=sha(p),bytes=p.stat().st_size,codec=kind)
    if name=='meta8' or name.startswith('base_innov'):
        require(kind=='ec',kind)
        from export import build
        require(bytes(build(name))==p.read_bytes(),name)
        if name!='meta8':
            verify_fit('meta8',kind,all_fit,all_val,seen)
            raw=bytearray((WORK/'models/meta8.rvq').read_bytes())
            raw[7]=32*int(name[-1])
            require(bytes(raw)==p.read_bytes(),'Extra weights in innovation control')
            m['same_tensor_as']='meta8'
        m['ntrain']=0
        seen[name]=m
        return
    d=WORK/'fit'/name
    cfg=json.loads((d/'config.json').read_text())
    if cfg['kind']=='tilt':
        from tilt import SOURCES,weights
        original=SOURCES[name]
        verify_fit(original,kind,all_fit,all_val,seen)
        require(original==cfg['source'] and cfg['source_sha']==seen[original]['predictor_sha256'],name)
        require(weights(name)==p.read_bytes(),name)
        m.update(same_tensor_as=original,ntrain=seen[original]['ntrain'],
                 nvalid=seen[original].get('nvalid',0),files={'config.json':sha(d/'config.json')})
        seen[name]=m
        return
    if cfg['kind']=='pooling':
        from pooling import weights
        require(len(cfg['experts'])==2 and len(cfg['sha'])==2,name)
        require(weights(cfg['experts'],cfg['scheme'])==p.read_bytes(),name)
        for e,h in zip(cfg['experts'],cfg['sha']):
            verify_fit(e,kind,all_fit,all_val,seen)
            require(h==seen[e]['predictor_sha256'],e)
        m.update(ntrain=max(seen[e]['ntrain'] for e in cfg['experts']),
                 nvalid=max(seen[e].get('nvalid',0) for e in cfg['experts']),
                 files={'config.json':sha(d/'config.json')},experts=cfg['experts'])
        seen[name]=m
        return
    if cfg['kind'] in ('basis','activation8','rounded'):
        original=cfg['source']
        require(not original.endswith('_s8') and original!=name and
                original.startswith('final_'),original)
        verify_fit(original,kind,all_fit,all_val,seen)
        src=WORK/'models'/(original+'.rvq')
        require(cfg['source_sha']==sha(src),original)
        full=bytearray(src.read_bytes())
        if cfg['kind']=='rounded':
            from compact_model import generate,expand
            require(name==original+'_q'+str(cfg['bits']) and '_q' not in original,name)
            full,data=generate(original,cfg['bits'])
            b=p.with_suffix('.rwp')
            require(data==b.read_bytes() and expand(data)==full,b)
            m.update(delivery_bytes=len(data),delivery_sha=sha(b),delivery_extension='.rwp')
        elif cfg['kind']=='activation8':
            require(full[4]==1 and name==original+'_s8',original)
            full[4]=2
        else:
            from style import loadings
            parent=WORK/'fit'/original/'files.json'
            files=json.loads(parent.read_text())
            require(files==json.loads((d/'files.json').read_text()),name)
            full+=loadings({k:h for k,h in files.items() if k.startswith('train/')})[0]
        require(full==p.read_bytes(),name)
        m.update(ntrain=seen[original]['ntrain'],nvalid=seen[original]['nvalid'],
                 files={f.name:sha(f) for f in sorted(d.iterdir()) if f.is_file()})
        seen[name]=m
        return
    records=json.loads((d/'files.json').read_text())
    paths=[Path(k) for k in records]
    train={p.stem for p in paths if p.parent.name=='train'}
    val={p.stem for p in paths if p.parent.name=='dev'}
    require(len(paths)==len(train)+len(val) and not train&val,name)
    require(not QUARANTINE&train and train<=all_fit and val<=all_val,name)
    if cfg['kind']=='online':
        from online import install
        b=p.with_suffix('.rvi')
        require(cfg['codec']==kind and not train and not val,name)
        require(install(b.read_bytes())==p.read_bytes(),b)
        m.update(delivery_bytes=b.stat().st_size,delivery_sha=sha(b),delivery_extension='.rvi')
    elif cfg['kind']=='histogram':
        require(cfg['codec']==kind and not val and (not cfg['shared'] or train==all_fit),name)
    else:
        require(cfg['train']==['train'] and cfg['val']==['dev'],cfg)
        require(train==all_fit and val==all_val,(name,len(train),len(val)))
        expected='ec' if cfg['kind'] in ('correction','metalite') else cfg['kind']
        require(expected==kind,name)
    require(cfg['ntrain']==len(train) and cfg['nvalid']==len(val),cfg)
    for t in paths:
        require(len(t.parts)==2 and t.suffix=='.'+EXT[kind] and sha(TOKENS/t)==records[str(t)],t)
    for k in ('start','resume'):
        if cfg.get(k):
            verify_fit(cfg[k],kind,all_fit,all_val,seen)
            if k=='start':
                require(cfg['initial_sha']==sha(WORK/'fit'/cfg[k]/'best.npz'),cfg)
    if cfg['kind'] not in ('histogram','online'):
        from export import build
        require(bytes(build(name))==p.read_bytes(),name)
        if cfg.get('tied'):
            import numpy as np
            from public_dictionary import restore
            b=p.with_suffix('.rvd')
            require(restore(b.read_bytes(),np.load(WORK/'ec-books.npy'))==p.read_bytes(),b)
            m.update(delivery_bytes=b.stat().st_size,delivery_sha=sha(b))
    m.update(ntrain=len(train),nvalid=len(val),
             files={f.name:sha(f) for f in sorted(d.iterdir()) if f.is_file()})
    seen[name]=m


def verify_table(name,h,fit,dev):
    require(Path(name).name==name and name.startswith('final_'),name)
    p=WORK/'budgets'/name
    m=json.loads(p.with_suffix(p.suffix+'.json').read_text())
    require(sha(p)==h==m['sha256'],p)
    if p.suffix=='.atoms':
        require(m['source_hash']==sha(HERE/'atoms.py'),p)
        require(set(m['files'])=={'train/'+s+'.mn' for s in fit},name)
        for rel,d in m['files'].items():require(sha(TOKENS/rel)==d,rel)
    elif name in ('final_air.npz','final_expand.npz'):
        from subpixel_data import paths,ROOT as SUBPIXEL
        require(m['source']==sha(HERE/'subpixel_train.py') and
                m['extractor']==sha(HERE/'subpixel_data.py') and m['config']['name']==p.stem,p)
        require(m['decoder']==sha(WORK/'ss-array/weights.npz') and m['books']==sha(WORK/'ss-books.npy'),p)
        require(m['config']['envelope']==(name=='final_air.npz'),name)
        for g,keys in [('train',fit),('dev',dev)]:
            q=paths(g)
            if g=='train' and m['config'].get('limit'):q=q[:m['config']['limit']]
            require({t.stem for t in q}<=keys and set(m[g])=={g+'/'+t.name for t in q},p)
            for rel,r in m[g].items():
                require(sha(TOKENS/rel)==r['sha'] and
                        sha(SUBPIXEL/g/(Path(rel).stem+'.npz'))==r['example'],rel)
    elif p.suffix=='.npz':
        from side_targets import path
        require(m['books']==sha(WORK/'mn-books.npy'),p)
        for g,keys in [('train',fit),('dev',dev if m['dev'] else set())]:
            require(set(m[g])=={g+'/'+s+'.mn' for s in keys},p)
            for rel,r in m[g].items():
                require(sha(TOKENS/rel)==r['stream'] and sha(path(g,Path(rel).stem))==r['labels'],rel)
    else:raise ValueError(name)


def partitions():
    data=list(csv.DictReader((WORK/'audit/sources.csv').open()))
    fit={r['id'] for r in data if r['fit']=='1'}
    dev={r['id'] for r in data if r['split']=='dev'}
    require((len(fit),len(dev))==(525,32),'Incorrect split')
    require(not QUARANTINE&fit,'Quarantine breach')
    return fit,dev


def seal(config,dry=False):
    require(not SEAL.exists(),'The selection has already been frozen')
    require(not (WORK/'scores/test').exists() and not (WORK/'comparison/panel').exists()
            and not (WORK/'songs/test').exists(),
            'Existing test scores')
    require(not list((TOKENS/'test').glob('*.lm')) and not (WORK/'intervention/test').exists(),
            'Official test results already present')
    files=root_files()
    cfg=json.loads(Path(config).read_text())
    fit,dev=partitions()
    test=sorted(get_cases('test'),key=lambda r:rank(r['artist']))
    ids=[r['id'] for r in test]
    require(len(ids)==len({r['artist'] for r in test})==128,'Incorrect artist count')
    seen={}
    for kind in EXT:
        task=cfg['exact'][kind]
        names=set()
        for row in task['models']:
            name=row['model']
            require(name not in names,name)
            names.add(name)
            verify_fit(name,kind,fit,dev,seen)
            require(row['modes'] and len(set(row['modes']))==len(row['modes']),row)
            for mode,group in row.get('restart',[]):
                require(mode in row['modes'] and 0<group<=65535,row)
        require(task['primary'] in [label(row['model'],mode,0)
            for row in task['models'] for mode in row['modes']],task)
    panel=cfg['panel']
    require(len(cfg['songs'])==2 and cfg['songs'][1]=='V' and cfg['songs'][0] in ('K','I','R')
            and all(k+'130' in panel[f] for k,f in zip(cfg['songs'],['scalable','ladder'])),
            'Missing 3-minute profiles')
    all_keys=[k for group in panel.values() for k in group]
    require(len(all_keys)==len(set(all_keys)),'Duplicate panel profile')
    with (WORK/'audit38/audit/fronteras.csv').open() as f:
        historical=sorted(r['name'] for r in csv.DictReader(f))
    require(len(set(historical))==len(historical)==38 and historical==cfg['historical'] and
            set(historical)<=set(cfg['timed_panel']),'Missing historical timing')
    for field in ('timed_panel','focus'):
        require(cfg[field] and set(cfg[field])<=set(all_keys) and
                len(cfg[field])==len(set(cfg[field])),field)
    require({'EC6','EC6LM','MNK10','MN2','SS3','EA4','HC13','EC6P','SS3P','MN2P','AV13'}<=set(all_keys),
            'Missing comparison')
    require(cfg['spatial_primary'] in panel['phase'],'Missing primary spatial channel')
    require(cfg['fold_primary'] in panel['fold'],'Missing folded primary')
    require({'PG10','PF10','PS10'}<=set(panel['stereo']),'Missing level/width controls')
    require({'GS10','EC6P','EC6LM','HC13','MN2','SS3P','ZA11','V130','R130'}<=
            set(cfg['timed_panel']),'Missing CPU comparison')
    for key,t in cfg['short'].items():
        kind=t['base'][:2].lower()
        direct=t['base'] in panel[kind] and key in panel[kind+'p']
        # AX readers use a prefix of the same public 64-level file. The
        # archive is checked via panel.read before accelerated synthesis.
        fast=(kind=='ss' and 'AX'+key[2:] in panel['fast'] and
              {'SS3','SS16'}<=set(panel['ss']))
        require(direct or fast,key)
        verify_fit(t['model'],kind,fit,dev,seen)
    for kind in EXT:
        for key in panel[kind+'p']:require(key in cfg['short'],key)
    for kind,key in [('ec','EC6P'),('ss','SS3P'),('mn','MN2P')]:
        spec=cfg['short'][key]
        require(label(spec['model'],spec['mode'],0)==cfg['exact'][kind]['primary'],key)
    for name,kind in cfg['auxiliary_models'].items():
        verify_fit(name,kind,fit,dev,seen)
    require({'final_mnflex','final_ssflex'}<=set(seen),'Missing prefix predictors')
    for name,h in cfg['tables'].items():verify_table(name,h,fit,dev)
    require('final_spatial.atoms' in cfg['tables'],'Missing stereo dictionary')
    for key in panel.get('subpixel',[]):
        require(key[0]=='H' and ('final_air.npz' if key[1] in 'EAP' else 'final_expand.npz')
                in cfg['tables'],key)
    for path,h in cfg['public_arrays'].items():require(sha(WORK/path)==h,path)
    if 'compact' in panel:
        from compact_play import KEYS
        from master_pack import DEST,BUNDLE
        from compare import cases
        sens=json.loads((DEST/'sensitivity.json').read_text())
        require(sens['code']==sha(HERE/'master_pack.py') and
                sens['input_hash']==sha(BUNDLE),'Inconsistent calibration')
        require(set(sens['sources'])=={r['id'] for r in cases('dev')[:4]},'Calibration artists')
        for t,h in sens['sources'].items():
            require(sha(WORK/'comparison/dev'/t/'R130.bin')==h,t)
        for key in panel['compact']:
            p=DEST/(KEYS[key]+'.rvc')
            rec=json.loads(p.with_suffix('.json').read_text())
            require(p.stat().st_size==rec['size'] and rec['sha']==sha(p) and
                    rec['calibration']==sha(DEST/'sensitivity.json') and rec['base']==sha(BUNDLE),key)
    fixed=dict(config=cfg,files=files,models=seen,ids=ids,artists=[r['artist'] for r in test],
               audit=sha(WORK/'audit/sources.csv'),
               utc=datetime.now(timezone.utc).isoformat(timespec='seconds'))
    blob=json.dumps(fixed,indent=2,ensure_ascii=False,sort_keys=True).encode()
    if dry:
        print('Checked',len(seen),'models and',len(all_keys),'panel profiles. Nothing frozen.')
        return
    with SEAL.open('xb') as f:f.write(blob)
    put(REPORT/'seleccion.sha256',(sha(SEAL)+'  06_pareto/seleccion.json\n').encode())
    print('Frozen',sha(SEAL),fixed['utc'])


def label(name,mode,group):
    return f'{name}_{mode:03d}_{group:02d}'


def check(panel=False):
    require(sha(SEAL)==(REPORT/'seleccion.sha256').read_text().split()[0],'Selection changed')
    data=json.loads(SEAL.read_text())
    require(data['files']==root_files(),'A pre-test file changed')
    require(data['audit']==sha(WORK/'audit/sources.csv'),'Source inventory changed')
    for name,row in data['models'].items():
        require(sha(WORK/'models'/(name+'.rvq'))==row['predictor_sha256'],name)
        if 'delivery_sha' in row:
            require(sha(WORK/'models'/(name+row.get('delivery_extension','.rvd')))==row['delivery_sha'],name)
    if panel:
        require(data['config']['panel'],'No secondary audit planned')
        for n,h in data['config'].get('tables',{}).items():
            require(sha(WORK/'budgets'/n)==h,n)
        for n,h in data['config']['public_arrays'].items():
            require(sha(WORK/n)==h,n)
    return data


if __name__=='__main__':
    p=argparse.ArgumentParser()
    select=p.add_mutually_exclusive_group()
    select.add_argument('--seal',type=Path)
    select.add_argument('--preflight',type=Path)
    select.add_argument('--models',nargs='+')
    opt=p.parse_args()
    if opt.seal:seal(opt.seal)
    elif opt.preflight:seal(opt.preflight,dry=True)
    elif opt.models:
        print('Source files guarded',len(root_files()))
        fit,dev=partitions()
        seen={}
        for n in opt.models:
            p=WORK/'models'/(n+'.rvq')
            verify_fit(n,{4:'ec',12:'ss',16:'mn'}[p.read_bytes()[6]],fit,dev,seen)
            print('Verified',n,seen[n]['ntrain'],seen[n]['predictor_sha256'])
    else:print(check(True)['utc'])
