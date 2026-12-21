"""Portable synthetic test vectors. Only Python, NumPy, C++ and Make are needed."""
from common_wf import *
import struct,argparse,subprocess,tempfile
import numpy as np
from engine import Reader,route,READER,BUILD
from reference_wf import unpack
from streams import ec_header,rebuild,inspect,separate

def mock_network(k,arm):
    # Reproducible binary layout with integer-only synthetic tensors. No source weights.
    d=96 if k=='mn' else 128
    levels=K[k]
    lags=[1,2] if k=='mn' else [1]
    depth=2 if k=='ec' else 1
    b=bytearray(struct.pack('<4s4B3H',b'RVQP',1,route(k,arm),levels,1,d,len(lags),depth))
    b.extend(lags)
    rng=np.random.Generator(np.random.PCG64(31337+levels))
    def append(low,high,n,dt='<i4'):
        b.extend(rng.integers(low,high,n,dtype=dt).tobytes())
    def dense(m,n):
        append(70000,160000,n)
        append(-1024,1024,n)
        append(-127,128,m*n,'i1')
    append(18000,41000,levels*1024)
    append(-127,128,levels*1024*d,'i1')
    append(-6144,6144,d)
    for _ in lags:
        dense(2*d,2*d)
        dense(2*d,d)
    b.extend(struct.pack('<BH',2,32))
    b.extend([1,3,6,8] if d==128 else [1,4,8])
    for _ in range(2):
        dense(d,3*d)
        dense(d,d)
        dense(d,3*d)
        dense(3*d,d)
    for _ in range(levels):
        dense(d,d)
        dense(d,d)
        for _ in range(depth):
            dense(d,2*d)
            dense(2*d,d)
        dense(d,1024)
    return bytes(b)

def fixture(k):
    if k=='ec':
        h=ec_header(2*47520+5520)
        h+=struct.pack('>3I',0x3f123456,0x3f123453,0x3f123452)
    else:h=struct.pack('<4sIH',b'SS10' if k=='ss' else b'MS10',97,K[k])
    s=inspect(h)
    i=np.arange(s.rows*s.levels,dtype='i8').reshape(-1,s.levels)
    vals=(29*i+73*(i//5)+521*i*i)%1024
    vals[0,0]=0
    vals[-1,-1]=1023
    return rebuild(h,vals.astype(np.uint16))

def test(directory,exe):
    probes=[]
    for k in KINDS:
        raw=fixture(k)
        _,x=separate(raw)
        p=directory/(k+'.src')
        put(p,raw)
        streams=[]
        for arm in ARMS:
            weights=mock_network(k,arm)
            path=directory/f'{k}_{arm}.rvq'
            put(path,weights)
            coded=path.with_suffix('.rvq1')
            restored=path.with_suffix('.restored')
            with Reader(path) as native,Reader(path,True) as scalar:
                b=native.archive(raw)[0]
                assertf(scalar.archive(raw)[0]==b and native.unpack(b)==scalar.unpack(b)==raw,(k,arm))
                trace=hashb(native.trace(x).astype('<u4').tobytes())
            h=hashlib.sha256()
            assertf(unpack(weights,b,h)==raw and h.hexdigest()==trace,'Independent decoder')
            subprocess.run([exe,'pack',path,p,coded],check=True,capture_output=True)
            assertf(coded.read_bytes()==b,(k,arm,'CLI bytes differ'))
            subprocess.run([exe,'unpack',path,coded,restored],check=True,capture_output=True)
            assertf(restored.read_bytes()==raw,(k,arm,'CLI restoration'))
            streams.append(b[24:-4])
            probes.append(dict(codec=k,arm=arm,symbols=int(x.size),fixed=hashb(raw),model=hashb(weights),
                     cdfs=trace,archive=hashb(b),bytes=len(b),decoded=sha(restored)))
        assertf(streams[0]!=streams[1],'Shortcut unused')
    return probes
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--exe',type=Path,default=READER)
    parser.add_argument('--record',action='store_true')
    a=parser.parse_args()
    with tempfile.TemporaryDirectory(dir=BUILD) as d:
        found=test(Path(d),a.exe)
    target=PROTO/'test-vectors.json'
    if a.record:freeze(target,found)
    assertf(found==read(target),'Unexpected test vector')
    print('Verified six synthetic vectors and',sum(q['symbols'] for q in found),'distributions',
          sha(target),sha(a.exe))
