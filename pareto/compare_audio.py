"""One authorized stereo input through the frozen EC6X and released LM paths.

This is a functional check. It never edits the paper, the panel, or the P1 receipts.
"""
import argparse
import importlib
import importlib.metadata
import os
from pathlib import Path
import tempfile
import benchmark as b
from common_wf import assertf, hashb, read, sha, lock
from evidence import check_models, gain


def preflight():
    if not (b.WORK/'venv/bin/python').is_file():
        raise SystemExit('Run make compare-env first. See REPRODUCE.md for environment requirements.')
    if not b.EC.is_file() or not b.LM.is_file():
        raise SystemExit('Run make ec6x-weights to obtain the two released EnCodec checkpoints.')
    if not b.MUSIC.is_file():
        raise SystemExit('Missing authorized final_pair320.rvq. See publicacion/EC6X.md for the exact '
                         'four-stage rebuild. Try make smoke to check the reader without learned weights.')
    b.check_inputs()
    assertf(b.LIB.is_file(), 'Build the reader with make dentro-lector')


def signal(path):
    from tokens import pcm
    import soundfile as sf
    info = sf.info(path)
    assertf(info.format in ('WAV','WAVEX','RF64','FLAC') and info.channels == 2,
            'Use a stereo WAV or FLAC')
    seconds = min(180, info.frames//info.samplerate)
    assertf(seconds >= 1, 'Use at least one second of audio')
    data = pcm(dict(split='local', path=str(path), seconds=seconds))
    assertf(data.shape == (48000*seconds,2), 'Unexpected resampling length')
    return data


def compare(data):
    import numpy as np
    import torch
    import encodec
    import recode
    pkg = Path(encodec.__file__).parent
    assertf(importlib.metadata.version('encodec') == '0.1.1', 'Expected encodec 0.1.1')
    for source, digest in read(b.OUT/'engines.json')['meta']['code'].items():
        assertf(sha(pkg/source) == digest, source)
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    model = encodec.EncodecModel.encodec_model_48khz().eval()
    model.set_target_bandwidth(6)
    lm = model.get_lm_model()
    assertf(not lm.training and lm.n_q == 16, 'LM definition')
    inventory = check_models(b.inventory(lm))
    model.get_lm_model = lambda: lm
    importlib.import_module('encodec.compress').MODELS[model.name] = lambda: model
    original = model.decode
    # Observe exactly what the released decoder supplies to synthesis, including scales.
    seen = []
    def observe(frames):
        seen.append([(x.detach().contiguous().cpu().numpy().tobytes(),
                      scale.detach().contiguous().cpu().numpy().tobytes()) for x,scale in frames])
        return original(frames)
    model.decode = observe
    recode.HERE = b.LIB.parent
    decoder = recode.Codec(b.MUSIC)
    try:
        with torch.inference_mode():
            source = torch.from_numpy(np.array(data.T,dtype='float32',order='C')).div_(32768)
            fixed = encodec.compress(model, source, use_lm=False)
            official = encodec.compress(model, source, use_lm=True)
            compact = decoder.pack(fixed, mode=4519, group=0)
            restored = decoder.unpack(compact)
            assertf(restored == fixed, 'EC6X did not recover the full fixed archive')
            hashes = []
            for archive in (fixed, official, restored):
                wav, rate = encodec.decompress(archive)
                assertf(rate==48000 and wav.shape==source.shape and wav.dtype==torch.float32
                        and bool(torch.isfinite(wav).all()), 'Unexpected waveform')
                hashes.append(hashb(wav.contiguous().numpy().tobytes()))
            assertf(len(seen)==3 and seen[0] and seen[0]==seen[1]==seen[2], 'Indices or scales differ')
            assertf(len(set(hashes))==1, 'Decoded waveforms differ')
    finally:
        decoder.close()
    print(f'Checked {len(data)//48000} s of stereo at 48 kHz. Identical indices, scales and float32 output.')
    print('Waveform SHA-256', hashes[0])
    print(f'Complete files in bytes. Official LM {len(official)}, EC6X {len(compact)}, '
          f'reduction {gain(len(official),len(compact)):.3f}%.')
    print(f"Installed predictor bytes. Official LM {inventory['lm_bytes']}, EC6X {inventory['ec6x_bytes']}.")
    print('Single-input functional check only. No clocks or observations added to the study.')
    return dict(lm_bytes=len(official),ec6x_bytes=len(compact),waveform=hashes[0])


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--preflight', action='store_true')
    args = p.parse_args()
    preflight()
    if args.preflight:
        return
    with lock('playback', b.RUN):
        path = os.getenv('AUDIO','')
        with tempfile.TemporaryDirectory() as tmp:
            if path:
                f = Path(path).expanduser().resolve()
            else:
                from own import fixture
                f = Path(tmp)/'fixture.wav'
                fixture(f)
            assertf(f.is_file(), 'Set AUDIO to a readable stereo WAV or FLAC')
            compare(signal(f))


if __name__ == '__main__':
    main()
