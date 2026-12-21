"""Post-fit comparison of MLX logits to an independent CPU graph on development tokens."""
from common_wf import *
import argparse
from training import newnet,canon,recipe,mx,np
from portable_fit import Pair,torch
from streams import separate

def compare(k,s,a):
    mx.set_default_device(mx.gpu)
    cfg=recipe(k,s,a)
    folder=X/'fit'/cfg['name']
    log=read(folder/'done.json')
    path=sorted((TOKENS/'dev').glob('*.'+SUFF[k]))[0]
    codes=separate(path.read_bytes())[1]
    n=cfg['seq']
    x=np.stack((codes[:n],codes[len(codes)//2:len(codes)//2+n])).astype(np.int32)
    book=np.load(WORK/(k+'-books.npy'))
    mlxnet=newnet(book,cfg)
    assertf(canon(mlxnet.parameters())==log['init'],'Initialization not reproducible')
    initial=np.array(mlxnet.prefix.w)
    mlxnet.load_weights(str(folder/'best.npz'))
    mlxnet.eval()
    assertf(canon(mlxnet.parameters())==log['terminal'],'Terminal parameters changed')
    metal=np.array(mlxnet(mx.array(x)))
    mx.set_default_device(mx.cpu)
    actual=np.array(mlxnet(mx.array(x)))
    ptnet=Pair(cfg,book)
    with np.load(folder/'best.npz') as src:
        ptnet.load_state_dict({q:torch.from_numpy(src[q]) for q in src.files},strict=True)
        terminal=src['prefix.w']
    ptnet.eval()
    crops=torch.from_numpy(x.astype(np.int64))
    raw=ptnet(crops)
    pt=raw.detach().numpy()
    loss=torch.nn.functional.cross_entropy(raw.reshape(-1,1024),crops.reshape(-1,K[k]).T.flatten())
    loss.backward()
    params=list(ptnet.named_parameters())
    for label,value in params:
        grad=value.grad
        assertf(grad is not None and torch.isfinite(grad).all() and torch.any(grad!=0),
                (label,'No finite gradient on the development probe'))
    active=torch.count_nonzero(ptnet.prefix.w.grad,dim=(1,2))
    assertf(torch.all(active>0) and len(active)==K[k],'Inactive level')
    count=sum(x.numel() for _,x in params)
    assertf(count==log['params'],'Parameter count')
    assertf(actual.shape==pt.shape and pt.shape==(K[k],2*n,1024),'Graph output shape')
    diff=np.abs(actual-pt)
    assertf(np.isfinite(diff).all() and diff.max()<1.e-3,(k,s,a,float(diff.max())))
    hardware=np.abs(actual-metal)
    assertf(np.isfinite(hardware).all(),(k,s,a,'Nonfinite GPU result'))
    def bits(logits):
        v=logits.astype('f8')
        v-=v.max(axis=-1,keepdims=True)
        target=x.reshape(-1,K[k]).T
        selected=np.take_along_axis(v,target[...,None],axis=-1)[...,0]
        return float((np.log(np.exp(v).sum(-1))-selected).mean()/np.log(2))
    movement=np.sqrt(np.mean(np.square(terminal-initial),axis=(1,2)))
    assertf((movement>0).all(),'Untrained projection')
    return dict(codec=k,seed=s,arm=a,clip=sha(path),parameters=log['terminal'],logits=actual.size,
             max_abs=float(diff.max()),rms=float(np.sqrt(np.mean(diff.astype('f8')**2))),
             min_projection_change=float(movement.min()),active_heads=len(movement),
             tensors_with_gradient=len(params),parameters_in_tensors=count,
             min_nonzero_branch_gradient=int(active.min()),branch_elements=cfg['width']**2,
             mlx_gpu_cpu_max_abs=float(hardware.max()),mlx_gpu_cpu_rms=float(np.sqrt(np.mean(hardware**2))),
             bits_torch=bits(pt),bits_mlx_gpu=bits(metal),bits_mlx_cpu=bits(actual))

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--seeds',nargs='+',type=int,default=SEEDS)
    p.add_argument('--output',type=Path,default=RESULT/'graph.csv')
    args=p.parse_args()
    with lock('graph-audit'):
        rows=[compare(k,s,a) for k in KINDS for s in args.seeds for a in ARMS]
        print(len(rows),'MLX / torch comparisons',sum(r['logits'] for r in rows),'logits',
              max(r['max_abs'] for r in rows),'maximum absolute error',writerows(args.output,rows))
