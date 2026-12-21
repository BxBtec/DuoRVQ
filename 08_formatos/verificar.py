"""Read-only cross-checks on the material, fit metadata and actual file lengths."""
import json
import subprocess
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from itertools import product

from base import FORMATS, HERE, OUT, SEEDS_MINI, STEPS, TABLES, roster, token
from common_wf import ARMS, RESULT, ROOT, SEEDS, assertf, read, readcsv, sha
from paths_lab import DATA
from engine import Reader, causal, excerpt
from medir import archive_path, model_path, tasks
from reference_wf import unpack
from resumen import panels, tables
from streams import separate


def probe(path):
    info = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "a:0",
                      "-show_entries", "stream=codec_name,sample_rate,channels,bit_rate",
                      "-of", "json", path]))["streams"]
    assertf(len(info) == 1 and info[0]["codec_name"] == "mp3" and info[0]["bit_rate"] == "320000"
            and info[0]["channels"] == 2, (path, info))
    return int(info[0]["sample_rate"])


def original_mp3():
    expected = {q["id"]: q["source"] for q in readcsv(RESULT / "cohorts/fit-ss.csv")
                if q["split"] == "train"}
    paths = [DATA / q["path"] for q in readcsv(ROOT / "06_pareto/muestra.csv")
             if expected.get(q["id"]) == q["sha256"]]
    assertf(len(paths) == len(expected) == 525, "WF1 roster")
    with ThreadPoolExecutor(max_workers=4) as pool:
        rates = Counter(pool.map(probe, paths))
    assertf(rates == {44100: 508, 48000: 17}, rates)
    print("MP3 de entrenamiento WF1 a 320 kb/s", sum(rates.values()), dict(rates))


def check_inputs():
    rows = readcsv(TABLES / "fuentes.csv")
    sources = {r["id"]: r for r in roster()}
    assertf([q["id"] for q in rows] == list(sources), "Roster changed")
    for q in rows:
        i = q["id"]
        row = sources[i]
        assertf(q["delay"] == "0/0/0" and float(q["min_corr"]) > .95 and q["frames"] == "8640000", i)
        assertf(q["wav_pcm"] == q["flac_pcm"] == row["pcm_sha"] != q["mp3_pcm"], i)
        assertf(q["wav_ss"] == q["flac_ss"] == row["ss"] != q["mp3_ss"], i)
        assertf(q["script"] == sha(HERE / "preparar.py"), ("Preparation changed", i))
        for fmt in FORMATS:
            assertf(sha(token(row, fmt)) == q[fmt + "_ss"], (i, fmt))
        path = OUT / "music" / i / "clip.mp3"
        assertf(sha(path) == q["mp3_file"], i)
        assertf(probe(path) == int(q["rate"]), i)
    control = readcsv(TABLES / "control.csv")
    assertf([r["source"] for r in control] == ["wav", "mp3"], "Controls")
    for r in control:
        q = next(t for t in rows if t["id"] == r["id"])
        assertf(r["as_wav"] == r["as_flac"] == q[r["source"] + "_pcm"] and
                r["fresh"] == r["reference"] == q[r["source"] + "_ss"], r["id"])


def check_training():
    fits = readcsv(TABLES / "ajustes.csv")
    want = set(product(FORMATS, SEEDS_MINI, ARMS))
    assertf(len(fits) == len(want) and
            {(r["source"], int(r["seed"]), r["arm"]) for r in fits} == want, "Fits")
    for seed in SEEDS_MINI:
        paired = [r for r in fits if int(r["seed"]) == seed]
        for key in ("steps", "params", "init", "offsets", "mlx", "checkpoints", "export_bytes"):
            assertf(len({r[key] for r in paired}) == 1, (seed, key))
        for q in paired:
            f = q["source"]
            d = OUT / "fits" / f
            fit = d / "fit" / q["name"]
            done = read(fit / "done.json")
            assertf(done["export"] == q["export"] and done["steps"] == STEPS, q["name"])
            for path, expected in done["files"].items():
                assertf(sha(d / path) == expected, (f, path))
            manifest = {r["split"] + "/" + r["id"] + ".ss": sha(token(r, f))
                        for r in roster() if r["split"] in ("train", "dev")}
            assertf(read(fit / "files.json") == manifest, ("Test leakage", f))
    print("Ajustes pareados y sin solapamiento", len(fits))


def check_reader():
    dev = next(r for r in roster() if r["split"] == "dev")
    changes = 0
    for q in readcsv(TABLES / "ajustes.csv"):
        model = model_path(q["source"], int(q["seed"]), q["arm"])
        raw = excerpt("ss", token(dev, q["source"]).read_bytes(), n=12)
        with Reader(model) as reader:
            changes += causal(reader, separate(raw)[1], q["arm"])
            packed = reader.archive(raw)[0]
        assertf(unpack(model.read_bytes(), packed) == raw, ("Independent reader", q["name"]))
    print("Perturbaciones de causalidad con lectura independiente de cada ejemplo", changes)


def check_tables():
    raw = readcsv(TABLES / "archivos.csv")
    by = {(q["fit"], int(q["seed"]), q["arm"], q["id"], q["test"]): q for q in raw}
    assertf(len(by) == len(raw) == 1360, "Incomplete archive grid")
    checked = set()
    model_sha = lru_cache(None)(sha)
    for fit, s, arm, model, row, fmt, fixed, ref in tasks("all"):
        key = fit, s, arm, row["id"], fmt
        q = by[key]
        path = archive_path(*key)
        assertf(q["ss"] == q["decoded"] == fixed == model_sha(token(row, fmt)), key)
        assertf(q["model"] == model == model_sha(model_path(fit, s, arm)), key)
        assertf(int(q["bytes"]) == path.stat().st_size and sha(path) == q["archive"], key)
        if ref:
            assertf(q["archive"] == ref["archive"], ("WF1 changed", key))
        if fmt == "flac":
            assertf(q["archive"] == by[key[:-1] + ("wav",)]["archive"], ("WAV vs FLAC", key))
        checked.add(key)
    assertf(checked == set(by), "Coverage")
    results, tracks = tables(raw)
    for filename, values in [("resumen.csv", results), ("por_tema.csv", tracks)]:
        assertf(readcsv(TABLES / filename) == [{k: str(v) for k, v in r.items()} for r in values], filename)
    # Recompute each displayed ratio from physical file sizes without the CSV byte field.
    for q in results:
        seeds = SEEDS if q["fit"] == "WF1" else SEEDS_MINI
        files = product(seeds, ARMS, panels()[q["panel"]])
        sums = Counter()
        for s, arm, i in files:
            sums[arm] += archive_path(q["fit"], s, arm, i, q["test"]).stat().st_size
        value = 100 * (1 - sums["now"] / sums["lag"])
        assertf(abs(value - q["saving_pct"]) < 1e-10 and sums["now"] == q["now_bytes"]
                and sums["lag"] == q["lag_bytes"], q)
    print("Archivos recuperados y cotejados", len(by), "· comparaciones", len(results))


if __name__ == "__main__":
    original_mp3()
    check_inputs()
    check_training()
    check_reader()
    check_tables()
