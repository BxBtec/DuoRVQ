"""Compress a stereo recording with EnCodec and DuoRVQ, and restore it.

  weights    download the published DuoRVQ predictor and check its SHA-256
  compress   WAV or FLAC -> .duorvq
  restore    .duorvq -> 48 kHz float32 WAV, identical to decoding the EnCodec file directly

EnCodec at 6 kb/s is lossy. DuoRVQ adds no further loss.
"""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent/'publicacion/codigo')]
from common_wf import X, assertf, sha
from ec6x_data import BUNDLE, EC, MUSIC, SYNTH, X_SIZE

URL = 'https://github.com/BxBtec/DuoRVQ/releases/download/v1.0/'
RATE = 48000


def weights():
    """Never replaces a file that is already there: a different one is an error."""
    from fetch import weights as fetch
    if MUSIC.is_file() and sha(MUSIC) != BUNDLE:
        raise SystemExit(f'{MUSIC} exists and is not the published predictor. Move it away and try again.')
    try:
        fetch(MUSIC.parent, URL, {MUSIC.name: BUNDLE})
    except subprocess.CalledProcessError:
        raise SystemExit(f'Could not download {URL}{MUSIC.name}. Check the connection, or save the file as {MUSIC}.')
    assertf(MUSIC.stat().st_size == X_SIZE, 'Unexpected size')
    print('Ready', MUSIC)


def load():
    for path, digest, fix in ((MUSIC, BUNDLE, 'make weights'), (EC, SYNTH, 'make setup')):
        if not path.is_file():
            raise SystemExit(f'Missing {path}. Run {fix} first.')
        if sha(path) != digest:
            raise SystemExit(f'{path} does not match the published file.')
    import torch
    import encodec
    import recode
    from encodec.compress import MODELS
    torch.hub.set_dir(str(EC.parents[1]))
    model = encodec.EncodecModel.encodec_model_48khz().eval()
    model.set_target_bandwidth(6)
    MODELS[model.name] = lambda: model
    recode.HERE = X/'build'
    return torch, encodec, model, recode.Codec(MUSIC)


def write(path, fn):
    """Write next to the destination and rename, so a failure never leaves a partial file."""
    if path.exists():
        raise SystemExit(f'{path} already exists. Choose another name with OUT.')
    with tempfile.TemporaryDirectory(dir=path.parent, prefix='.duorvq-') as folder:
        tmp = Path(folder)/'output'
        fn(tmp)
        os.replace(tmp, path)


def compress(source, dest):
    import math
    import soundfile as sf
    from scipy.signal import resample_poly
    info = sf.info(source)
    if info.format not in ('WAV', 'WAVEX', 'RF64', 'FLAC') or info.channels != 2 or info.frames < info.samplerate:
        raise SystemExit('Use a stereo WAV or FLAC of at least one second.')
    x, rate = sf.read(source, dtype='float32', always_2d=True)
    if rate != RATE:
        g = math.gcd(rate, RATE)
        x = resample_poly(x, RATE//g, rate//g, axis=0).astype('float32')
    torch, encodec, model, codec = load()
    try:
        with torch.inference_mode():
            fixed = encodec.compress(model, torch.from_numpy(x.T.copy()), use_lm=False)
        packed = codec.pack(fixed, mode=4519, group=0)
        assertf(codec.unpack(packed) == fixed, 'The archive does not restore the EnCodec file')
    finally:
        codec.close()
    write(dest, lambda p: p.write_bytes(packed))
    print(f'{len(x)/RATE:.1f} s of audio. EnCodec without entropy coding {len(fixed):,} B, DuoRVQ {len(packed):,} B.')
    print('Verified and written to', dest)


def restore(source, dest):
    import soundfile as sf
    data = source.read_bytes()
    torch, encodec, _, codec = load()
    try:
        fixed = codec.unpack(data)
    finally:
        codec.close()
    with torch.inference_mode():
        wav, rate = encodec.decompress(fixed)
    write(dest, lambda p: sf.write(p, wav.T.numpy(), rate, format='WAV', subtype='FLOAT'))
    print(f'{wav.shape[1]/rate:.1f} s of audio written to', dest)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('action', choices=['weights', 'compress', 'restore'])
    p.add_argument('source', nargs='?', type=Path)
    p.add_argument('dest', nargs='?', type=Path)
    a = p.parse_args()
    if a.action == 'weights':
        return weights()
    if a.source is None or not a.source.expanduser().is_file():
        raise SystemExit('Give an existing file, for example make '+
                         ('compress AUDIO=song.flac' if a.action == 'compress' else 'restore FILE=song.duorvq'))
    source = a.source.expanduser().resolve()
    ending = '.duorvq' if a.action == 'compress' else '.restored.wav'
    dest = (a.dest or source.with_suffix(ending)).expanduser().resolve()
    (compress if a.action == 'compress' else restore)(source, dest)


if __name__ == '__main__':
    main()
