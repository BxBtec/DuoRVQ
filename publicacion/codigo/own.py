"""Independent short experiment from a supplied WAV/FLAC or deterministic tones."""
from common_wf import *
from engine import Reader,standalone
from streams import inspect
from tokens import pcm,init,ec_bytes,ss_bytes
import argparse,subprocess,tempfile
import numpy as np
import soundfile as sf

SR=48_000
PARTS=('train','dev','held')
def fixture(path):
    # Generated tones and filtered noise. No recordings or learned data.
    n=6*SR
    t=np.arange(n)/SR
    out=[]
    for j in range(3):
        base=138.59*2**(j/12)
        env=(.65+.35*np.cos(2*np.pi*(2+.1*j)*t))*(np.sin(np.pi*t/6)**.3)
        rng=np.random.default_rng(913+j)
        noise=np.diff(rng.standard_normal((n+1,2)),axis=0)*.014
        channels=[]
        for c in range(2):
            theta=2*np.pi*(base*t+1.7*np.sin(t*2+c*.34)+c*.083)
            x=sum(np.sin(theta*i+j*i*.14)/i for i in (1,2,3,5,8))
            z=.18*np.cos(2*np.pi*((311+53*j)*t+(15+11*c)*t**2))
            channels.append(env*(.28*x+z+noise[:,c]))
        out.append(np.stack(channels,axis=1))
    sf.write(path,np.concatenate(out),SR,subtype='PCM_16')
def prepare(root,path):
    if path is None:
        path=root/'fixture.wav'
        fixture(path)
    path=path.expanduser().resolve()
    assertf(path.is_file(),f'Input does not exist at {path}. Use an absolute path with AUDIO.')
    info=sf.info(path)
    assertf(info.format in ('WAV','WAVEX','RF64','FLAC') and info.channels==2,
        'Provide a stereo WAV or FLAC input')
    assertf(info.frames>=6*info.samplerate,'Input should contain at least six seconds')
    seconds=min(6,int(info.frames//(3*info.samplerate)))
    samples=seconds*SR//3840*3840
    n=3*samples
    raw=pcm(dict(split='local',path=str(path),seconds=3*seconds))
    raw=raw[(len(raw)-n)//2:(len(raw)-n)//2+n]
    parts=list(np.split(raw,3))
    checks=[hashb(a.tobytes()) for a in parts]
    assertf(all(a.any() for a in parts) and len(set(checks))==3,
            'Use a non-silent input with distinct consecutive segments')
    for label,data in zip(PARTS,parts):
        put(root/(label+'.pcm'),data.tobytes())
    obj=dict(source=sha(path),frames_per_part=samples,rate=SR,pcm=dict(zip(PARTS,checks)))
    save(root/'input.json',obj)
    print('Three adjacent 48 kHz stereo parts',samples,'samples each',flush=True)
def tokenize(k,root):
    manifest=read(root/'input.json')
    init(k)
    seen=set()
    for label in PARTS:
        buf=(root/(label+'.pcm')).read_bytes()
        a=np.frombuffer(buf,dtype='<i2').reshape(-1,2).copy()
        assertf(hashb(buf)==manifest['pcm'][label],label)
        if k=='mn':
            import moss,tokens
            raw=moss.encode(tokens.enc,a)
        else:raw=(ec_bytes if k=='ec' else ss_bytes)(a)
        spec=inspect(raw)
        assertf(spec.kind==k and spec.samples==len(a) and hashb(raw) not in seen,'Duplicate representation')
        seen.add(hashb(raw))
        put(root/'inputs'/label/('segment.'+SUFF[k]),raw)
        print(k,label,spec.rows,hashb(raw),flush=True)
def check(root,kinds):
    from reference_wf import unpack as independent
    results=[]
    for k in kinds:
        path=root/'inputs/held'/('segment.'+SUFF[k])
        raw=path.read_bytes()
        for a in ARMS:
            model=root/'short/models'/(name(k,3100,a)+'.rvq')
            other=root/'short/models'/(name(k,3100,ARMS[1-ARMS.index(a)])+'.rvq')
            with Reader(model) as reader,Reader(model,True) as scalar:
                b,bits,payload=reader.archive(raw)
                assertf(b==scalar.archive(raw)[0]==standalone(model,raw,'pack'),'Writer mismatch')
                restored=standalone(model,b)
                assertf(raw==scalar.unpack(b)==reader.unpack(b)==restored,'Restore mismatch')
                assertf(independent(model.read_bytes(),b)==raw,'Independent reader disagrees')
                standalone(other,b,reject=True)
                standalone(model,b[:-1],reject=True)
            tag=root/'held'/(k+'_'+a)
            put(tag.with_suffix('.rvq1'),b)
            put(tag.with_suffix('.restored'),restored)
            results.append(dict(codec=k,arm=a,individual=1,bytes=len(b),framing=len(b)-payload,
                        model_bytes=model.stat().st_size,model=sha(model),archive=hashb(b),fixed=hashb(raw),
                        decoded=hashb(restored),ideal_bits=float(bits.sum())))
    for k in kinds:
        assertf(len({r['model_bytes'] for r in results if r['codec']==k})==1,k)
    print('All',len(results),'held files individually recovered',writerows(root/'check.csv',results),flush=True)
    print('This short within-recording check tests implementation only.')
    print('Run directory',root)
def run(args):
    base=X/'own'
    base.mkdir(exist_ok=True,parents=True)
    root=Path(tempfile.mkdtemp(prefix='trial-',dir=base))
    print(at(),root,flush=True)
    audio=args.audio or (Path(os.environ['AUDIO']) if os.environ.get('AUDIO') else None)
    prepare(root,audio)
    for k in args.codec:
        py=WORK/('tf' if k=='ss' else 'venv')/'bin/python'
        subprocess.run([py,'-u',CODE/'own.py','encode','--work',root,'--codec',k],check=True)
    backend=[CODE/'training.py','own'] if args.mlx else [CODE/'portable_fit.py']
    cmd=[sys.executable,'-u',*backend,'--inputs',root/'inputs','--out',root/'short','--codec',*args.codec]
    subprocess.run(cmd,check=True)
    check(root,args.codec)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('task',choices=('run','encode','verify'))
    p.add_argument('--audio',type=Path)
    p.add_argument('--mlx',action='store_true',help='Use the MLX experiment backend on Apple Silicon')
    p.add_argument('--work',type=Path)
    p.add_argument('--codec',nargs='+',choices=KINDS,default=list(KINDS))
    args=p.parse_args()
    if args.task=='run':run(args)
    if args.task=='encode':tokenize(args.codec[0],args.work)
    if args.task=='verify':check(args.work,args.codec)
