"""Logarithmic pooling of two aligned, frozen neural predictors.

Each packet is one stream. Both models observe each symbol exactly once.
The one-dimensional online Newton update is independent per codebook and
never uses the input audio. Both experts count toward installation size.
"""
from paths_lab import WORK,sha,put
from pathlib import Path
import argparse,json,struct


def weights(names,scheme):
    a,b=[(WORK/'models'/(key+'.rvq')).read_bytes() for key in names]
    if (a[6]!=b[6] or any(x[:4]!=b'RVQP' or x[5] not in (0,1,2,3,8,9,10) or
                          (x[5]==8 and x[7]>1) for x in [a,b]) or not 0<=scheme<=4):
        raise ValueError('The two priors must describe the same symbol order')
    return (struct.pack('<4sBBBBHHHI',b'RVQP',1,14,a[6],scheme,0,0,0,len(a))+a+
            struct.pack('<I',len(b))+b)


def build(name,experts,scheme):
    if not name.startswith(('pilot_','final_')) or Path(name).name!=name or name in experts:
        raise ValueError('New name needed')
    if name.startswith('final_') and any(not e.startswith('final_') and e!='meta8' for e in experts):
        raise ValueError('Use audited predictors')
    blob=weights(experts,scheme)
    root=WORK/'models'/(name+'.rvq')
    if root.exists() and root.read_bytes()!=blob:raise ValueError('Existing name')
    put(root,blob)
    config=dict(kind='pooling',experts=experts,scheme=scheme,
                sha=[sha(WORK/'models'/(e+'.rvq')) for e in experts])
    put(WORK/'fit'/name/'config.json',json.dumps(config,indent=2,sort_keys=True).encode())
    print(name,len(blob),sha(root))
    return name


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('name')
    p.add_argument('experts',nargs=2)
    p.add_argument('--scheme',type=int,default=2)
    build(**vars(p.parse_args()))
