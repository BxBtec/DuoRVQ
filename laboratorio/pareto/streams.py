"""Reversible separation of 10-bit indices from ECDC v0, SS10 or MS10."""
from dataclasses import dataclass
import json
import struct
import numpy as np

MAX_ROWS = 1_000_000
MAX_JSON = 4096


@dataclass(frozen=True)
class Spec:
    kind: str
    rows: int
    levels: int
    samples: int
    sizes: tuple
    header: int

    @property
    def seconds(self):
        return self.samples/48000

    @property
    def side(self):
        return self.header+4*len(self.sizes)

    @property
    def length(self):
        return self.side+self.rows*self.levels*10//8


def inspect(b):
    if len(b)<10:
        raise ValueError('Truncated header')
    if b[:4]==b'MS10':
        n,k=struct.unpack_from('<IH',b,4)
        if k!=16 or not 1<=n<=MAX_ROWS:
            raise ValueError('Expected MS10 with 16 levels')
        return Spec('mn',n,k,n*3840,(),10)
    if b[:4]==b'SS10':
        n,k=struct.unpack_from('<IH',b,4)
        if k!=12 or not 1<=n<=MAX_ROWS:
            raise ValueError('Expected SS10 with 12 levels')
        return Spec('ss',n,k,n*1920,(),10)
    if b[:5]!=b'ECDC\x00':
        raise ValueError('Expected ECDC v0, SS10 or MS10')
    h=9+struct.unpack_from('!I',b,5)[0]
    if h>9+MAX_JSON or h>len(b):
        raise ValueError('Invalid ECDC metadata size')
    a=json.loads(b[9:h])
    if (not isinstance(a,dict) or a.get('m')!='encodec_48khz' or a.get('lm') is not False
            or a.get('nc')!=4 or type(a.get('al'))!=int or not 1<=a['al']<=MAX_ROWS*320):
        raise ValueError('Expected EnCodec 48 kHz, 4 levels, no LM')
    sizes=tuple((min(48000,a['al']-i)+319)//320 for i in range(0,a['al'],47520))
    if sum(sizes)>MAX_ROWS:
        raise ValueError('Too many frames')
    return Spec('ec',sum(sizes),4,a['al'],sizes,h)


def separate(b):
    spec=inspect(b)
    if len(b)!=spec.length:
        raise ValueError('Invalid track length')
    p=spec.header
    aux=bytearray(b[:p])
    if spec.kind=='ec':
        data=bytearray()
        for count in spec.sizes:
            aux.extend(b[p:p+4])
            data.extend(b[p+4:p+4+count*5])
            p+=4+count*5
        order='little'
        shifts=np.arange(10,dtype=np.uint16)
    else:
        data=b[p:]
        order='big'
        shifts=np.arange(9,-1,-1,dtype=np.uint16)
    bits=np.unpackbits(np.frombuffer(data,'u1'),bitorder=order)
    tokens=bits.reshape(-1,spec.levels,10).astype(np.uint16)@(1<<shifts)
    return bytes(aux),tokens


def rebuild(aux,codes):
    spec=inspect(aux)
    if (len(aux)!=spec.side or codes.shape!=(spec.rows,spec.levels)
            or codes.dtype!=np.uint16 or codes.max()>1023):
        raise ValueError('Invalid shape or symbols')
    if spec.kind in ('ss','mn'):
        return aux+np.packbits((codes.reshape(-1,1)>>np.arange(9,-1,-1,dtype='u2'))&1).tobytes()
    data=np.packbits((codes.reshape(-1,1)>>np.arange(10,dtype='u2'))&1,bitorder='little').tobytes()
    a,b=spec.header,0
    out=bytearray(aux[:a])
    for n in spec.sizes:
        out.extend(aux[a:a+4])
        out.extend(data[b:b+5*n])
        a+=4
        b+=5*n
    return bytes(out)


def ec_header(samples):
    # Match the canonical spelling of encodec 0.1.1. If the input uses ANY
    # other spelling we store the untouched bytes, including unknown keys.
    meta=b'{"m": "encodec_48khz", "al": %d, "nc": 4, "lm": false}'%samples
    return struct.pack('!4sBI',b'ECDC',0,len(meta))+meta


def compact(aux):
    """Reversibly code ECDC side data using a bounded Rice code on uint32.

    Treat the float payload as raw bits, even for NaNs and signed zero.
    For a fixed codec and model, SS10/MS10 need only the row count.
    """
    sp=inspect(aux)
    if len(aux)!=sp.side:raise ValueError('Side information length')
    if sp.kind!='ec':return sp.rows.to_bytes(3,'little')
    if aux[:sp.header]!=ec_header(sp.samples):
        return b'\xff'+aux
    scales=aux[sp.header:]
    raw=b'\xfe'+struct.pack('<I',sp.samples)+scales
    if len(scales)<=4:return raw
    words=[v for v, in struct.iter_unpack('>I',scales)]
    differences=[a-b for a,b in zip(words[1:],words)]
    zig=[2*v if v>=0 else -2*v-1 for v in differences]
    # k is transmitted, including the option to use unmodified words.
    def cost(k):
        return sum(39 if v>>k>=7 else k+1+(v>>k) for v in zig)
    k=min(range(31),key=cost)
    if (cost(k)+7)//8>=len(scales)-4:return raw
    out=bytearray(struct.pack('<BI',k,sp.samples)+scales[:4])
    acc=bits=0
    for v,a in zip(zig,words[1:]):
        q=v>>k
        if q>=7:
            acc|=a<<(bits+7)
            bits+=39
        else:
            acc|=(1+((v&((1<<k)-1))<<1))<<(bits+q)
            bits+=q+1+k
        while bits>=8:
            out.append(acc&255)
            acc>>=8
            bits-=8
    if bits:out.append(acc)
    return bytes(out)


def expand(data,levels):
    """Read exactly the coded side data, leaving offsets and payload untouched."""
    if levels in (12,16):
        if len(data)<3:raise ValueError('Truncated row count')
        return struct.pack('<4sIH',b'MS10' if levels==16 else b'SS10',
                           int.from_bytes(data[:3],'little'),levels),3
    if levels!=4 or len(data)<9:raise ValueError('Truncated ECDC side data')
    k=data[0]
    if k==255:
        sp=inspect(data[1:])
        if sp.kind!='ec' or len(data)<=sp.side:raise ValueError('Invalid raw side data')
        return data[1:1+sp.side],1+sp.side
    header=ec_header(struct.unpack_from('<I',data,1)[0])
    sp=inspect(header)
    if k==254:
        end=5+4*len(sp.sizes)
        if end>len(data):raise ValueError('Truncated scale words')
        return header+data[5:end],end
    if k>30:raise ValueError('Unknown scale code')
    acc=bits=0
    pos=9
    def take(n):
        nonlocal acc,bits,pos
        while bits<n:
            if pos==len(data):raise ValueError('Truncated Rice code')
            acc|=data[pos]<<bits
            pos+=1
            bits+=8
        v=acc&((1<<n)-1)
        acc>>=n
        bits-=n
        return v
    last=struct.unpack_from('>I',data,5)[0]
    aux=bytearray(header+data[5:9])
    for _ in range(1,len(sp.sizes)):
        q=0
        while q<7 and not take(1):q+=1
        if q==7:last=take(32)
        else:
            v=(q<<k)+take(k)
            last+=(v>>1)^-(v&1)
            if not 0<=last<2**32:raise ValueError('Scale word out of range')
        aux.extend(struct.pack('>I',last))
    if acc:raise ValueError('Nonzero scale padding')
    return bytes(aux),pos
