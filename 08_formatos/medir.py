"""Measure complete archives. Each new archive is decoded in its own process."""
import argparse
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from base import OUT, TABLES, FORMATS, SEEDS_MINI, jamendo, roster, token
from common_wf import (ARMS, SEEDS, X, RESULT, assertf, at, hashb, name, put,
                       read, readcsv, save, sha, writerows)
from engine import Reader, cli


def model_path(fit, seed, arm):
    folder = X if fit == "WF1" else OUT / "fits" / fit
    return folder / "models" / (name("ss", seed, arm) + ".rvq")


def archive_path(fit, seed, arm, i, fmt):
    return OUT / "archives" / fit / str(seed) / arm / fmt / (i + ".rvq1")


def measure(job):
    fit, seed, arm, model_hash, row, fmt, fixed, known = job
    i = row["id"]
    model = model_path(fit, seed, arm)
    dest = archive_path(fit, seed, arm, i, fmt)
    receipt = dest.with_suffix(".json")
    tag = dict(fit=fit, seed=seed, arm=arm, id=i, test=fmt, model=model_hash, ss=fixed)
    raw = token(row, fmt).read_bytes()
    assertf(hashb(raw) == fixed and len(raw) == 67510 and sha(model) == model_hash, tag)
    if receipt.exists():
        result = read(receipt)
        assertf(all(result[k] == v for k, v in tag.items()), ("Stale result", tag))
    else:
        with Reader(model) as obj:
            blob, levels, payload = obj.archive(raw)
        put(dest, blob)
        with tempfile.TemporaryDirectory(dir=OUT) as tmp:
            decoded = cli(model, dest, Path(tmp) / "decoded.ss")
        assertf(decoded == raw and len(blob) == payload + 31, tag)
        result = dict(tag, bytes=len(blob), archive=hashb(blob), decoded=hashb(decoded),
                      **{f"bits{j+1:02d}": float(bits) for j, bits in enumerate(levels)})
        save(receipt, result)
    assertf(sha(dest) == result["archive"] and dest.stat().st_size == result["bytes"]
            and result["decoded"] == fixed, tag)
    if known:
        assertf(known["archive"] == result["archive"] and int(known["bytes"]) == result["bytes"]
                and known["fixed"] == fixed and known["model"] == model_hash, ("WF1 mismatch", tag))
    return result


def tasks(stage):
    old = {(q["id"], int(q["seed"]), q["train"]): q
           for panel in ("external", "replica")
           for q in readcsv(RESULT / "primary" / panel / "files.csv")
           if q["codec"] == "ss" and q["train"] == q["route"]}
    weights = {("WF1", int(q["seed"]), q["arm"]): q["export"]
               for q in readcsv(RESULT / "training.csv") if q["codec"] == "ss"}
    if stage == "all":
        weights.update({(q["source"], int(q["seed"]), q["arm"]): q["export"]
                        for q in readcsv(TABLES / "ajustes.csv")})
    for row in roster() + jamendo():
        i = row["id"]
        if stage == "wav" and row.get("edition") != "wav":
            continue
        if row["split"] == "replica":
            tests = {"jamendo": row["container"]}
        else:
            receipt = OUT / "checks" / (i + ".json")
            if stage == "ready" and not receipt.is_file():
                tests = {f: row["ss"] for f in ("wav", "flac") if token(row, f).is_file()}
            else:
                info = read(receipt)
                tests = {f: info[f + "_ss"] for f in FORMATS}
        for fit in (("WF1", *FORMATS) if stage == "all" and row["split"] in ("test", "replica")
                    else ("WF1",)):
            for s in (SEEDS if fit == "WF1" else SEEDS_MINI):
                for a in ARMS:
                    for f, fixed in tests.items():
                        ref = old[i, s, a] if fit == "WF1" and f != "mp3" else None
                        yield fit, s, a, weights[fit, s, a], row, f, fixed, ref


def run(workers, stage):
    jobs = list(tasks(stage))
    print(at(), stage, len(jobs), "archivos", flush=True)
    results = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for q in pool.map(measure, jobs):
            results.append(q)
            if len(results) % 48 == 0:
                print(at(), len(results), q["id"], flush=True)
    # Never publish partial runs as the complete table.
    target = TABLES / "archivos.csv" if stage == "all" else OUT / f"{stage}.csv"
    keys = ["fit", "seed", "arm", "id", "test", "bytes", "ss", "decoded", "archive", "model"]
    print(target, len(results), writerows(target, results, keys + [f"bits{j:02d}" for j in range(1, 13)]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("jobs", type=int)
    parser.add_argument("--stage", choices=["wav", "ready", "all"], default="all")
    args = parser.parse_args()
    run(args.jobs, args.stage)
