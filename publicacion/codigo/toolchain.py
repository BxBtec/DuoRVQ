"""Obtain the frozen public weight files and record the local toolchain."""
from common_wf import *
import argparse,platform,subprocess,shutil,re
from environment import packages
from fetch import weights
def pinned(k,download):
    index=read(PROTO/'frozen-codecs.json')[k]
    folder=WORK/index['local']
    assertf(index['prefix'].startswith(('https://dl.fbaipublicfiles.com/encodec/v0/',
        'https://huggingface.co/google/magenta-realtime/resolve/',
        'https://huggingface.co/OpenMOSS-Team/MOSS-Audio-Tokenizer-Nano-ONNX/resolve/')),k)
    if download:weights(folder,index['prefix'],index['sha256'])
    for filename,h in index['sha256'].items():
        path=folder/filename
        assertf(path.stat().st_size==index['bytes'][filename] and sha(path)==h,path)
    return index
def books(k):
    h=pinned(k,False)['book']
    path=WORK/(k+'-books.npy')
    exe=WORK/('tf' if k=='ss' else 'venv')/'bin/python'
    if not path.is_file():subprocess.run([exe,BASE/'books.py',k],check=True)
    assertf(sha(path)==h,('Book mismatch',path))
    print('Frozen dictionary',k,sha(path))
def cmd(*args):
    return subprocess.check_output(args,text=True,stderr=subprocess.STDOUT).splitlines()[0]
def envinfo():
    info=dict(python=platform.python_version(),machine=platform.machine(),system=platform.platform(),
       compiler=cmd(os.getenv('CXX','c++'),'--version'),make=cmd('make','--version'),
       curl=cmd('curl','--version'),logical_cores=os.cpu_count(),
       uv=cmd('uv','--version') if shutil.which('uv') else None,
       thread_env={s:os.environ.get(s) for s in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS',
              'VECLIB_MAXIMUM_THREADS','TF_NUM_INTRAOP_THREADS','TF_NUM_INTEROP_THREADS')})
    if platform.system()=='Darwin':
        info.update(chip=cmd('sysctl','-n','machdep.cpu.brand_string'),ram_bytes=int(cmd('sysctl','-n','hw.memsize')))
    for label in ('venv','tf'):
        exe=WORK/label/'bin/python'
        lockfile=BASE/'locks'/('requirements-'+label+'.txt')
        libs=packages(exe,[])
        for package in lockfile.read_text().splitlines():
            k,v=package.split('==')
            if platform.system()=='Darwin':assertf(libs[k]==v,(label,k))
        info[label]=dict(python=cmd(exe,'--version'),lock=sha(lockfile),
            libsndfile=cmd(exe,'-c','import soundfile as s; print(s.__libsndfile_version__)'),
            distributions=libs)
    return info
def main():
    p=argparse.ArgumentParser()
    p.add_argument('task',choices=['download','dictionary','verify','record','info'])
    p.add_argument('--codec',choices=KINDS,nargs='+',default=KINDS)
    args=p.parse_args()
    if args.task in ('record','info'):
        info=envinfo()
        loc=RESULT/'environment.json' if args.task=='record' else X/'environment.json'
        if args.task=='record':freeze(loc,info)
        else:save(loc,info)
        print(loc,sha(loc))
        return
    for k in args.codec:
        if args.task=='dictionary':books(k)
        else:
            index=pinned(k,args.task=='download')
            if args.task=='verify':assertf(sha(WORK/(k+'-books.npy'))==index['book'],k)
            print('Verified',k,sum(index['bytes'].values()),'bytes')
if __name__=='__main__':main()
