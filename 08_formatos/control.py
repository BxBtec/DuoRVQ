"""Check the cached original against fresh inference, and rewrap decoded MP3 samples."""
import io
import numpy as np
import soundfile as sf
from base import OUT, TABLES, X, roster, token
from common_wf import assertf, hashb, read, writerows
from preparar import quantize, resample
import tokens


def rewrap(samples, fmt):
    buf = io.BytesIO()
    sf.write(buf, samples, 48000, format=fmt, subtype="PCM_16")
    buf.seek(0)
    restored, sr = sf.read(buf, dtype="int16")
    assertf(sr == 48000 and np.array_equal(restored, samples), fmt)
    return restored


if __name__ == "__main__":
    row = next(r for r in roster() if r["edition"] == "wav")
    i = row["id"]
    rec = read(OUT / "checks" / (i + ".json"))
    path = X / "source" / i / "wav" / f"{int(row['order']):04d}.wav"
    base = tokens.pcm(dict(split="local", path=str(path), seconds=180))
    y, sr = sf.read(OUT / "music" / i / "clip.mp3", dtype="float32")
    converted = quantize(resample(y, sr), np.float32(rec["gain"]))
    tokens.init("ss")
    checks = []
    for fmt, a in [("wav", base), ("mp3", converted)]:
        wav = rewrap(a, "WAV")
        flac = rewrap(a, "FLAC")
        h = hashb(wav.tobytes())
        assertf(h == hashb(flac.tobytes()) == rec[fmt + "_pcm"], i)
        blob = tokens.ss_bytes(flac)
        assertf(blob == token(row, fmt).read_bytes(), ("Fresh inference disagrees", fmt))
        checks.append(dict(id=i, source=fmt, as_wav=h, as_flac=h, fresh=hashb(blob),
                           reference=rec[fmt + "_ss"]))
        print(i, fmt, "PCM e índices idénticos después de guardar sin pérdida", hashb(blob))
    writerows(TABLES / "control.csv", checks)
