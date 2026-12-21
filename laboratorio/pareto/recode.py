"""RVQ1 file reader/writer. Restores ECDC, SS10 or MS10 bit for bit."""
from paths_lab import HERE
from streams import separate, rebuild, inspect, compact, expand
import ctypes as C
import hashlib
from pathlib import Path
import struct
import zlib
import numpy as np

HEADER=struct.Struct('<4s12sHBBI')
U32=struct.Struct('<I')
COMPACT=256  # Only affects side data, never changes a symbol probability.


def reorder(x,delays,inverse=False):
    """Reversible delay pattern, with circular wrap inside one coding block.

    In file order, book j at t represents physical time (t-delay[j]) mod n.
    There is no duplicated symbol, padding byte or uncharged startup state.
    """
    if not delays:return x
    if x.ndim!=2 or x.shape[1]!=4 or len(delays)!=3:raise ValueError('Delay pattern')
    y=np.empty(x.shape,dtype=x.dtype)
    y[:,0]=x[:,0]
    for j,lag in enumerate(delays,1):
        y[:,j]=np.roll(x[:,j],-lag if inverse else lag)
    return y


def native(scalar=False):
    backend={True:'scalar',False:'codec','widen':'widen','tile4':'tile4','tile8':'tile8',
             'tile16':'tile16','plain':'plain','sme':'sme','head':'head'}[scalar]
    lib=C.CDLL(str(HERE/(backend+'.so')))
    ptr=C.c_void_p
    lib.rvq_new.argtypes=[ptr,C.c_size_t,C.c_int]
    lib.rvq_new.restype=ptr
    lib.rvq_free.argtypes=[ptr]
    lib.rvq_free.restype=None
    lib.rvq_block.argtypes=[ptr,ptr,C.c_int,ptr,ptr,C.c_int,C.c_int,ptr]
    lib.rvq_block.restype=C.c_int
    lib.rvq_many.argtypes=[ptr,ptr,C.c_int,C.c_int,ptr,ptr,C.c_int,ptr,C.c_int,ptr]
    lib.rvq_many.restype=C.c_int
    return lib


class Codec:
    """One resident model for sequential calls from one thread."""
    ctx=None
    def __init__(self,path,scalar=False):
        self.lib=native(scalar)
        weights=Path(path).read_bytes()
        self.nbytes=len(weights)
        self.id=hashlib.sha256(weights).digest()[:12]
        if len(weights)<14 or weights[6] not in (4,12,16):
            raise ValueError('Invalid model')
        self.k=weights[6]
        self.delays=tuple((weights[7]>>(1+2*j))&3 for j in range(3)) if weights[5]==8 and weights[7]&126 else ()
        self.ctx=self.lib.rvq_new(weights,len(weights),self.k)
        if not self.ctx:
            raise ValueError('Invalid or unsupported model')

    def close(self):
        if self.ctx:
            self.lib.rvq_free(self.ctx)
            self.ctx=None

    def __del__(self):
        self.close()

    def _code(self,x,mode=0,stats=None):
        x=np.ascontiguousarray(x)
        if x.ndim!=2 or x.shape[1]!=self.k or x.dtype!=np.uint16:
            raise ValueError('Bad symbol matrix')
        buf=C.create_string_buffer(x.size*4+32)
        if stats is not None and (not isinstance(stats,np.ndarray) or stats.shape!=(self.k,)
                or stats.dtype!=np.float64 or not stats.flags.c_contiguous or not stats.flags.writeable):
            raise ValueError('Invalid counters')
        n=self.lib.rvq_block(self.ctx,x.ctypes.data,len(x),None,buf,len(buf),mode,
                             stats.ctypes.data if stats is not None else None)
        if n<=0:
            raise ValueError('Encoding failed')
        return buf.raw[:n]

    def _decode(self,b,n,mode):
        if not 1<=n<=1000000 or not 1<=len(b)<=n*self.k*4+32:
            raise ValueError('Invalid block size')
        x=np.empty((n,self.k),dtype=np.uint16)
        if self.lib.rvq_block(self.ctx,x.ctypes.data,n,b,None,len(b),mode,None):
            raise ValueError('Decoding failed')
        return x

    def _stride(self,spec,group):
        if spec.levels!=self.k or not 0<=group<=65535:
            raise ValueError('Mismatched stream and model or invalid group size')
        if not group:return spec.rows
        if self.k==16:return (25*group+1)//2
        return group*(150 if self.k==4 else 25)

    def pack(self,src,group=0,mode=0,stats=None):
        aux,tokens=separate(src)
        spec=inspect(aux)
        stride=self._stride(spec,group)
        if not 0<=mode<=65535:raise ValueError('Bad policy')
        header=HEADER.pack(b'RVQ1',self.id,group,mode&255,mode>>8,zlib.crc32(src))
        offsets=bytearray()
        blocks=bytearray()
        for i in range(0,len(tokens),stride):
            if i:
                offsets.extend(U32.pack(len(blocks)))
            blocks.extend(self._code(reorder(tokens[i:i+stride],self.delays),mode&~COMPACT,stats))
        if mode&COMPACT:aux=compact(aux)
        stream=header+aux+offsets+blocks
        return stream+U32.pack(zlib.crc32(stream))

    def _parse(self,b):
        if len(b)<HEADER.size+14 or zlib.crc32(b[:-4])!=U32.unpack_from(b,len(b)-4)[0]:
            raise ValueError('Truncated or corrupt RVQ1')
        magic,model,group,mode,extension,check=HEADER.unpack_from(b)
        if magic!=b'RVQ1' or model!=self.id or (extension&15)>9 or mode&15==15:
            raise ValueError('Unknown format or wrong predictor')
        mode|=extension<<8
        rest=b[HEADER.size:-4]
        if mode&COMPACT:
            aux,size=expand(rest,self.k)
            spec=inspect(aux)
        else:
            spec=inspect(rest)
            size=spec.side
            aux=rest[:size]
        stride=self._stride(spec,group)
        n=(spec.rows+stride-1)//stride
        pos=size+4*(n-1)
        if pos+n>len(rest):
            raise ValueError('Truncated offset table')
        off=[0]+[x[0] for x in struct.iter_unpack('<I',rest[size:pos])]+[len(rest)-pos]
        if any(a>=z for a,z in zip(off,off[1:])):
            raise ValueError('Invalid block offsets')
        return spec,aux,rest[pos:],stride,off,mode,check

    def unpack(self,b):
        spec,aux,data,stride,off,mode,check=self._parse(b)
        chunks=[self._decode(data[a:z],min(stride,spec.rows-i*stride),mode&~COMPACT)
                for i,(a,z) in enumerate(zip(off,off[1:]))]
        raw=rebuild(aux,np.concatenate([reorder(x,self.delays,True) for x in chunks]))
        if zlib.crc32(raw)!=check:
            raise ValueError('Reconstruction mismatch')
        return raw

    def index_block(self,b,number):
        """Return just one block of indices. The archive CRC covers all bytes."""
        spec,_,data,stride,off,mode,_=self._parse(b)
        if not 0<=number<len(off)-1:
            raise IndexError(number)
        x=self._decode(data[off[number]:off[number+1]],
                       min(stride,spec.rows-number*stride),mode&~COMPACT)
        return reorder(x,self.delays,True)

    def pack_many(self,src,modes):
        """Produce complete, separate, whole-track RVQ1 streams in one pass."""
        aux,tokens=separate(src)
        tokens=np.ascontiguousarray(reorder(tokens,self.delays))
        self._stride(inspect(aux),0)
        modes=list(modes)
        if not 1<=len(modes)<=64 or any(not 0<=m<=65535 for m in modes):
            raise ValueError('Invalid policies')
        count=len(modes)
        table=np.array([m&~COMPACT for m in modes],dtype='i')
        stride=tokens.size*4+32
        block=np.empty((count,stride),dtype='u1')
        size=np.full(count,stride,dtype='i')
        stats=np.zeros((count,self.k))
        if self.lib.rvq_many(self.ctx,tokens.ctypes.data,len(tokens),count,table.ctypes.data,
                size.ctypes.data,stride,block.ctypes.data,0,stats.ctypes.data):
            raise ValueError('Multi-encode failed')
        streams=[]
        brief=compact(aux) if any(m&COMPACT for m in modes) else None
        for m,row,n in zip(modes,block,size):
            head=HEADER.pack(b'RVQ1',self.id,0,m&255,m>>8,zlib.crc32(src))
            data=head+(brief if m&COMPACT else aux)+row[:n].tobytes()
            streams.append(data+U32.pack(zlib.crc32(data)))
        return streams,stats

    def unpack_many(self,streams):
        """Decode a set of same-content streams. Reject any disagreement."""
        n=len(streams)
        if not 1<=n<=64: raise ValueError('Invalid batch size')
        data=[self._parse(b) for b in streams]
        spec,aux,_,_,_,_,check=data[0]
        sizes=np.array([len(row[2]) for row in data],dtype='i')
        if any(row[1]!=aux or len(row[4])!=2 or row[6]!=check for row in data):
            raise ValueError('Different side information or multiple blocks')
        stride=int(sizes.max())
        if stride>spec.rows*self.k*4+32: raise ValueError('Invalid block size')
        inputs=np.empty((n,stride),dtype='u1')
        for dest,row in zip(inputs,data):
            dest[:len(row[2])]=np.frombuffer(row[2],'u1')
        modes=np.array([row[5]&~COMPACT for row in data],dtype='i')
        out=np.zeros((spec.rows,self.k),dtype='<u2')
        if self.lib.rvq_many(self.ctx,out.ctypes.data,len(out),n,modes.ctypes.data,
                sizes.ctypes.data,stride,inputs.ctypes.data,1,None):
            raise ValueError('Decoders disagree')
        raw=rebuild(aux,reorder(out,self.delays,True))
        if zlib.crc32(raw)!=check: raise ValueError('Reconstruction mismatch')
        return raw
