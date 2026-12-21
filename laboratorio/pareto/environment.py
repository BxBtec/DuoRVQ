"""Set up isolated environments. The portable reader needs only NumPy."""
from paths_lab import HERE,WORK
import argparse,platform,shutil,sys,subprocess,venv
from pathlib import Path

APPLE=platform.system()=='Darwin' and platform.machine()=='arm64'
ENVIRONMENTS=('reader','venv','tf','extras','zim','muenv')


def packages(python,arch):
    cmd=('import importlib.metadata as m,json; print(json.dumps({'
         'x.metadata["Name"].lower().replace("_","-"):x.version for x in m.distributions()}))')
    import json
    return json.loads(subprocess.check_output([*arch,str(python),'-c',cmd]))


def create(name):
    specs=(HERE/'locks'/('requirements-'+name+'.txt')).read_text().splitlines()
    root=WORK/name
    python=root/'bin/python'
    if not python.exists():
        if shutil.which('uv'):
            subprocess.run(['uv','venv','--python',sys.executable,str(root)],check=True)
        else:
            venv.EnvBuilder(with_pip=True).create(str(root))
    arch=['arch','-x86_64'] if APPLE and name=='zim' else []
    if name=='venv' and not APPLE:
        specs=[s for s in specs if not s.startswith('mlx')]
    checked=packages(python,arch)
    need=[s for s in specs if checked.get(s.split('==')[0])!=s.split('==')[1]]
    if need:
        if shutil.which('uv'):
            installer=['uv','pip','install','--python',str(python)]
            if arch: installer+=['--python-platform','x86_64-apple-darwin']
        else:
            installer=[*arch,str(python),'-m','pip','install']
        # The Mac locks are complete. Only the documented, used subset of
        # compressors' optional evaluation dependencies is installed.
        if APPLE or name=='reader':
            subprocess.run([*installer,'--no-deps',*need],check=True)
        else:
            base=[s for s in specs if not s.startswith('compressors==')]
            subprocess.run([*installer,*base],check=True)
            if name=='extras':
                subprocess.run([*installer,'--no-deps','compressors==0.0.13'],check=True)
        actual=packages(python,arch)
        missing=[s for s in specs if actual.get(s.split('==')[0])!=s.split('==')[1]]
        if missing: raise ValueError(missing)
    print('Verified',name,len(specs),'packages')


if __name__=='__main__':
    if sys.version_info[:2]!=(3,12):raise SystemExit('Usá Python 3.12 para reproducir el laboratorio.')
    p=argparse.ArgumentParser()
    p.add_argument('groups',nargs='+',choices=ENVIRONMENTS)
    for name in p.parse_args().groups:create(name)
