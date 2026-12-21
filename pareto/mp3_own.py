"""Paired source check for authorized local audio, isolated from all study observations."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
import os
from pathlib import Path
import subprocess
import tempfile

import mp3_panel as p
from common_wf import assertf, lock, hashb


def prepare(path,tmp):
    import numpy as np
    import soundfile as sf
    import preparar as pilot
    with sf.SoundFile(path) as f:
        sr=f.samplerate
        assertf(f.channels==2 and f.format in ('WAV','WAVEX','RF64','FLAC') and sr in (44100,48000),
                'Use a stereo WAV or FLAC at 44.1 or 48 kHz')
        seconds=min(180,len(f)//sr)
        assertf(seconds>=6,'At least six seconds of stereo are needed for the three lag checks')
        n=seconds*sr
        f.seek((len(f)-n)//2)
        original=f.read(n,dtype='float32')
    output=tmp/'encoded.mp3'
    subprocess.run(['ffmpeg','-v','error','-f','f32le','-ar',str(sr),'-ac','2','-i','pipe:0',
                    '-c:a','libmp3lame','-b:a','320k','-write_xing','1',str(output)],
                   input=original.tobytes(),check=True)
    lossy,rate=sf.read(output,dtype='float32')
    assertf(sr==rate and original.shape==lossy.shape,'Length or sample rate changed')
    # The pilot fixes a global duration. This isolated check can use shorter audio.
    prev=pilot.SECONDS
    try:
        pilot.SECONDS=seconds
        offsets,corr=pilot.alignment(original,lossy,sr)
    finally:
        pilot.SECONDS=prev
    native=pilot.resample(original,sr)
    gain=min(1.0,0.88/(abs(native).max()+1.e-12))
    x=pilot.quantize(native,gain)
    y=pilot.quantize(pilot.resample(lossy,sr),gain)
    assertf(x.shape==y.shape==(seconds*48000,2) and not np.array_equal(x,y),'No source change')
    print(f'PCM {seconds} s. Source {sr} Hz. Lags {offsets}. Minimum correlation {corr:.6f}. Gain {gain:.7f}.')
    for label,q in (('original',x),('mp3',y)):
        print(label,'48 kHz signed PCM SHA-256',hashb(q.tobytes()))
    return x,y


def check_formats(tmp):
    """A lossless control starts with the same integers, including at the native rate."""
    from own import fixture
    import numpy as np
    import soundfile as sf
    from scipy.signal import resample_poly
    from common_wf import sha
    initial=tmp/'fixture.wav'
    fixture(initial)
    x,rate=sf.read(initial,dtype='float32')
    assertf(rate==48000,'Unexpected test rate')
    for sr in (44100,48000):
        source=x if sr==rate else resample_poly(x,147,160,axis=0)
        pcm=np.rint(source*32768).clip(-32768,32767).astype('<i2')
        pairs=[]
        for ext in ('wav','flac'):
            path=tmp/('control.'+ext)
            sf.write(path,pcm,sr,subtype='PCM_16')
            assertf(np.array_equal(sf.read(path,dtype='int16')[0],pcm),'Lossless round trip')
            before=sha(path)
            with tempfile.TemporaryDirectory(dir=tmp) as folder:
                pairs.append(prepare(path,Path(folder)))
            assertf(sha(path)==before,'Source file changed')
        assertf(all(np.array_equal(x0,x1) for x0,x1 in zip(*pairs,strict=True)),'Format mismatch')
        print('WAV and FLAC inputs agree before and after MP3 at',sr,'Hz.')


def main():
    parser=argparse.ArgumentParser()
    group=parser.add_mutually_exclusive_group()
    group.add_argument('--input-only',action='store_true')
    group.add_argument('--check-formats',action='store_true')
    args=parser.parse_args()
    if args.check_formats:
        with tempfile.TemporaryDirectory() as tmp:
            check_formats(Path(tmp))
        return
    if not args.input_only:
        import compare_audio as single
        single.preflight()
    source=os.getenv('AUDIO','')
    with tempfile.TemporaryDirectory() as tmp:
        if source:
            path=Path(source).expanduser().resolve()
        else:
            from own import fixture
            path=Path(tmp)/'fixture.wav'
            fixture(path)
        assertf(path.is_file(),'Use a readable audio file')
        pair=prepare(path,Path(tmp))
    if args.input_only:
        print('Input check only. No neural encoding, file savings or listening test.')
        return
    gains=[]
    with lock('playback',p.b.RUN):
        for label,data in zip(('original','mp3'),pair,strict=True):
            print(label,flush=True)
            # Reset all codec state, including framework thread settings.
            with ProcessPoolExecutor(1,mp_context=get_context('spawn')) as worker:
                result=worker.submit(single.compare,data).result()
            gains.append(100*(1-result['ec6x_bytes']/result['lm_bytes']))
    print(f'Change in DuoRVQ saving vs LM {gains[1]-gains[0]:+.4f} pp. Local example only.')


if __name__=='__main__':
    main()
