"""Cross source encodings at fixed gain, native rate, length and content."""
import math
import multiprocessing as mp
import subprocess
import sys
from base import HERE, OUT, TABLES, SECONDS, TOKENS, X, roster, token
from common_wf import assertf, at, hashb, put, read, save, sha, writerows
import numpy as np
import soundfile as sf
from scipy.signal import correlate, resample_poly
from streams import separate
import tokens


def center(path, expected, rate):
    assertf(sha(path) == expected, path)
    with sf.SoundFile(path) as f:
        n = SECONDS * rate
        assertf(len(f) >= n and f.samplerate == rate and f.channels == 2, path)
        f.seek((len(f) - n) // 2)
        return f.read(n, dtype="float32")


def resample(a, rate):
    if rate == 48000:
        return a.copy()
    g = math.gcd(48000, rate)
    return resample_poly(a, 48000 // g, rate // g, axis=0)


def quantize(x, gain):
    x *= gain
    assertf(abs(x).max() < 0.99998, "Clipping with original gain")
    return np.rint(x * 32768).astype("<i2")


def alignment(x, y, rate):
    # Check the loudest second in each third, allowing ±4096 samples of delay.
    assertf(x.shape == y.shape == (rate * SECONDS, 2), (x.shape, y.shape))
    energy = np.sum(x.reshape(SECONDS, rate, 2) ** 2, axis=1)
    offsets, correlations = [], []
    for block in np.array_split(np.arange(1, SECONDS - 1), 3):
        sec, ch = np.unravel_index(np.argmax(energy[block]), (len(block), 2))
        t = block[sec] * rate
        search = y[t-4096:t+rate+4096, ch].astype(float)
        target = x[t:t+rate, ch].astype(float)
        match = correlate(search, target, mode="valid", method="fft")
        # Compare like energies. In repetitive music a louder neighbouring cycle
        # can have a larger raw dot product than the correctly aligned signal.
        power = np.r_[0., np.cumsum(search ** 2)]
        norm = np.sqrt((power[rate:] - power[:-rate]) * np.sum(target ** 2))
        score = match / np.maximum(norm, 1e-20)
        offsets.append(int(score.argmax()) - 4096)
        correlations.append(float(score[4096]))
    assertf(offsets == [0, 0, 0] and min(correlations) > .95, ("MP3 delay", offsets, correlations))
    return offsets, min(correlations)


def encode(row):
    i, rate = row["id"], int(row["rate"])
    receipt = OUT / "checks" / (i + ".json")
    folder = OUT / "music" / i
    folder.mkdir(parents=True, exist_ok=True)
    mp3 = folder / "clip.mp3"
    version = sha(HERE / "preparar.py")
    prev = read(receipt) if receipt.exists() else {}
    print(at(), "Preparando", i, row["split"], flush=True)
    primary = X / "source" / i
    if row["edition"] == "wav":
        wav = primary / "wav" / f"{int(row['order']):04d}.wav"
        x = center(wav, row["source_sha"], rate)
        flac = folder / "clip.flac"
        sf.write(flac, x, rate, subtype=row["subtype"])
        z, sr = sf.read(flac, dtype="float32")
        assertf(sr == rate, i)
    else:
        other = read(primary / "second.json")
        wav = primary / "wav" / f"{other['order']:04d}.wav"
        flac = primary / "flac" / f"{int(row['order']):04d}.flac"
        assertf(row["native_sha"] == row["second_native_sha"] == other["native_sha"], i)
        x = center(wav, row["second_source_sha"], rate)
        z = center(flac, row["source_sha"], rate)
    assertf(np.array_equal(x, z), ("Lossless mismatch", i))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(rate),
                    "-ac", "2", "-i", "pipe:0", "-c:a", "libmp3lame", "-b:a", "320k",
                    "-write_xing", "1", str(mp3)], input=x.tobytes(), check=True)
    y, sr = sf.read(mp3, dtype="float32")
    assertf(sr == rate, i)
    offsets, corr = alignment(x, y, rate)
    a = resample(x, rate)
    gain = min(1.0, 0.88 / (abs(a).max() + 1e-12))
    a = quantize(a, gain)
    b = quantize(resample(z, rate), gain)
    c = quantize(resample(y, rate), gain)
    del x, y, z
    ha, hb, hc = (hashb(v.tobytes()) for v in (a, b, c))
    assertf(ha == hb == row["pcm_sha"] and hc != ha, ("WF1 PCM mismatch", i, ha))
    original = (TOKENS / "external" / (i + ".ss")).read_bytes()
    assertf(hashb(original) == row["ss"], ("WF1 SS10 mismatch", i))
    # Reuse the paper's exact stream only after matching both decoded PCM hashes.
    for fmt in ("wav", "flac"):
        put(token(row, fmt), original)
    del a, b
    # A new alignment audit need not change the neural encoding. Only reuse a
    # completed output for the exact same post-quantization input and file hash.
    cached = token(row, "mp3")
    if prev.get("mp3_pcm") == hc and cached.exists() and sha(cached) == prev["mp3_ss"]:
        converted = cached.read_bytes()
    else:
        converted = tokens.ss_bytes(c)
    j, k = separate(original)[1], separate(converted)[1]
    assertf(j.shape == k.shape == (4500, 12) and len(converted) == 67510, i)
    put(token(row, "mp3"), converted)
    rec = dict(id=i, artist=row["artist"], group=row["group"], split=row["split"],
               primary=row["edition"], rate=rate, gain=float(gain), frames=len(c),
               delay="/".join(map(str, offsets)), min_corr=corr, mp3_file=sha(mp3), wav_pcm=ha, flac_pcm=hb,
               mp3_pcm=hc, wav_ss=hashb(original), flac_ss=hashb(original), mp3_ss=hashb(converted),
               changed_indices=int(np.count_nonzero(j != k)), script=version)
    save(receipt, rec)
    print(at(), i, rec["changed_indices"], "índices distintos de 54000", flush=True)
    return rec


if __name__ == "__main__":
    rows = roster()
    # Schedule the four WAVs first. No outcomes influence the split.
    order = sorted(rows, key=lambda r: (r["edition"] != "wav", r["split"] != "test"))
    jobs = int(sys.argv[1])
    with mp.get_context("spawn").Pool(jobs, initializer=tokens.init, initargs=("ss",)) as pool:
        results = {r["id"]: r for r in pool.imap_unordered(encode, order)}
    print("Fuentes verificadas", writerows(TABLES / "fuentes.csv", [results[r["id"]] for r in rows]))
