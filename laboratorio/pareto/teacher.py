"""Cache teacher-forced states for training a depth-conditional correction.

The key distinction from deployment is that during training we already have
all the targets. The transformer's built-in causal mask and this one-frame
shift keep the current and future indices out of the state. No state file is
available at decoding. The C++ reader must compute it from the decoded past.
"""
from paths_lab import WORK, TOKENS, put, sha, admissible
from streams import separate, inspect
import json
import io
import argparse
import numpy as np
import torch
from encodec import EncodecModel
import time

torch.set_num_threads(1)
torch.set_num_interop_threads(1)


def lm_model():
    return EncodecModel.encodec_model_48khz().get_lm_model().eval()


@torch.inference_mode()
def process(lm,path):
    start=time.monotonic()
    b=path.read_bytes()
    spec=inspect(b)
    a,c=separate(b)
    data=np.zeros((len(spec.sizes),150,4),dtype='i')
    pos=0
    for i,s in enumerate(spec.sizes):
        data[i,:s]=c[pos:pos+s]
        pos+=s
    chunks=[]
    costs=[]
    for offset in range(0,len(data),24):
        y=torch.from_numpy(data[offset:offset+24]).long()
        x=torch.nn.functional.pad(y[:,:-1]+1,(0,0,1,0))
        e=sum(lm.emb[k](x[:,:,k]) for k in range(4))
        h=lm.transformer(e)[0]
        chunks.append(h.numpy())
        ce=[torch.nn.functional.cross_entropy(lm.linears[k](h).transpose(1,2),y[:,:,k],
                                               reduction='none')/np.log(2) for k in range(4)]
        costs.append(torch.stack(ce,dim=-1).numpy())
    def join(xs):
        return np.concatenate([row[:s] for row,s in zip(np.concatenate(xs),spec.sizes)])
    out=join(chunks).astype('<f2')
    cost=join(costs)
    dst=path.with_suffix('.state')
    put(dst,out.tobytes())
    put(dst.with_suffix('.ce.json'),json.dumps(dict(bits=cost.mean(0).tolist(),file_sha=sha(path),
        state_sha=sha(dst),shape=out.shape)).encode())
    print(path.stem, round(cost.mean(),4),cost.mean(0).round(3), round(time.monotonic()-start,2),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('groups',nargs='+',choices=['train','dev','original','local','long'])
    args=p.parse_args()
    lm=lm_model()
    mem=io.BytesIO()
    np.savez(mem,**{k:v.detach().numpy() for k,v in lm.state_dict().items()
             if not k.startswith(('emb.','linears.')) or int(k.split('.')[1])<4})
    put(WORK/'teacher.npz',mem.getvalue())
    for group in args.groups:
        for path in sorted((TOKENS/group).glob('*.ecdc')):
            if not admissible(path): continue
            info=path.with_suffix('.ce.json')
            if info.exists() and path.with_suffix('.state').exists():
                meta=json.loads(info.read_text())
                if (sha(path)==meta['file_sha'] and
                        sha(path.with_suffix('.state'))==meta['state_sha']):
                    continue
            process(lm,path)
