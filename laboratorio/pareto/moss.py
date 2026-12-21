"""Pinned OpenMOSS Nano graph on CPU. MS10 is an experimental wrapper."""
from paths_lab import WORK
import struct
import numpy as np

T=3840
GROUP=100
CONTEXT=25


def setup(which,serialized=None):
    import onnxruntime as ort
    ort.disable_telemetry_events()
    options=ort.SessionOptions()
    options.intra_op_num_threads=options.inter_op_num_threads=1
    options.execution_mode=ort.ExecutionMode.ORT_SEQUENTIAL
    p=WORK/'moss'/('moss_audio_tokenizer_'+which+'.onnx')
    return ort.InferenceSession(str(p) if serialized is None else serialized,
                                options,providers=['CPUExecutionProvider'])


def books():
    import onnx
    gr=onnx.load(WORK/'moss/moss_audio_tokenizer_decode_full.onnx')
    init={i.name:i for i in gr.graph.initializer}
    return np.stack([onnx.numpy_helper.to_array(init[f'model.quantizer.quantizers.{j}.codebook.weight'])
                     for j in range(16)]).astype('f')


def encode(enc,x):
    if x.shape[1]!=2 or x.dtype!=np.int16 or len(x)%T:
        raise ValueError('Expected stereo PCM16, whole 80 ms frames')
    out=[]
    for i in range(0,len(x)//T,GROUP):
        start=max(0,i-CONTEXT)
        a=x[start*T:(i+GROUP)*T]
        y,n=enc.run(None,dict(waveform=np.ascontiguousarray(a.T[None],'f')/32768,
                              input_lengths=np.array([len(a)],'i4')))
        if n[0]*T!=len(a) or y.shape[2]!=16 or y.shape[1]<n[0]:
            raise ValueError((n,y.shape,len(a)))
        out.append(y[0,i-start:n[0]])
    t=np.concatenate(out)
    if t.shape!=(len(x)//T,16) or t.min()<0 or t.max()>=1024:
        raise ValueError('MOSS symbol range')
    return struct.pack('<4sIH',b'MS10',*t.shape)+np.packbits(t.reshape(-1,1)>>np.arange(9,-1,-1)&1).tobytes()


def decode(dec,codes):
    if codes.ndim!=2 or codes.shape[1]!=16: raise ValueError('Expected 16 levels')
    out=[]
    for i in range(0,len(codes),GROUP):
        start=max(0,i-CONTEXT)
        c=codes[start:i+GROUP]
        y,n=dec.run(None,dict(audio_codes=np.ascontiguousarray(c[None],dtype='i4'),
                              audio_code_lengths=np.array([len(c)],'i4')))
        if n[0]!=len(c)*T or y.shape[:2]!=(1,2) or y.shape[2]<n[0]:
            raise ValueError((y.shape,n))
        out.append(y[0,:,(i-start)*T:n[0]].T)
    x=np.concatenate(out)
    if x.shape!=(len(codes)*T,2) or not np.isfinite(x).all():
        raise ValueError('Invalid PCM')
    return x
