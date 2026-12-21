"""Two synthetic RVQ1 experts and the actual EC6X coding policy. No music or ML."""
from pathlib import Path
import hashlib, struct, subprocess, sys, tempfile
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'publicacion/codigo'))
from vectors import mock_network, fixture
from engine import Reader, READER, BUILD
from common_wf import assertf, hashb


def expert(index):
    # Reuse the synthetic attention tensors from the matched study. Kind 8
    # selects the ordinary current-prefix route accepted as a pooling expert.
    raw=bytearray(mock_network('ec','now'))
    raw[5]=8
    if index:
        for i in range(0, 4096, 13):
            raw[-1-i] ^= 31
    return bytes(raw)


def run():
    x,y=expert(0),expert(1)
    assertf(x!=y,'Distinct experts')
    blob=struct.pack('<4sBBBBHHHI',b'RVQP',1,14,4,2,0,0,0,len(x))+x+struct.pack('<I',len(y))+y
    raw=fixture('ec')
    with tempfile.TemporaryDirectory(dir=BUILD) as tmp:
        folder=Path(tmp)
        model,src,packed,restored=[folder/q for q in ('two.rvq','input.ecdc','packed.rvq1','output.ecdc')]
        model.write_bytes(blob)
        src.write_bytes(raw)
        with Reader(model) as fast, Reader(model,True) as scalar:
            b=fast.pack(raw,mode=4519,group=0)
            assertf(fast.unpack(b)==raw==scalar.unpack(b),'Both libraries must restore')
            assertf(b==scalar.pack(raw,mode=4519,group=0)==fast.pack(raw,mode=4519,group=0),
                    'Reader state leaked between tracks or kernels differ')
        assertf(b[:20]==b'RVQ1'+hashlib.sha256(blob).digest()[:12]+struct.pack('<HH',0,4519),'Header')
        def call(*args):
            return subprocess.run([READER,*args],capture_output=True,timeout=90)
        out=call('pack',model,src,packed,'4519','0')
        assertf(out.returncode==0 and packed.read_bytes()==b,'Standalone writer')
        assertf(call('unpack',model,packed,restored).returncode==0 and restored.read_bytes()==raw,'Standalone reader')
        for i,corrupt in enumerate([b[:-1],b[:32]+bytes([b[32]^1])+b[33:]]):
            bad=folder/('bad%d'%i)
            dest=folder/('badresult%d'%i)
            bad.write_bytes(corrupt)
            assertf(call('unpack',model,bad,dest).returncode==1 and not dest.exists(),'Corruption accepted')
        got=hashb(b)
        assertf(got=='293e52b0000346d777f7db9985db575798ea361e04fb922e8b73189081173247',
                'Synthetic stream changed')
        print('DuoRVQ synthetic two-expert round trip passed. Stream SHA-256',got)
        print('Two invalid inputs rejected. Synthetic weights and indices have no research score.')
        return got


if __name__=='__main__':
    run()
