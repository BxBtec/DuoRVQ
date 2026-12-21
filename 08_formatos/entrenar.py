"""Fit the actual WF1 predictor and integer export, on the pilot copies only."""
from base import HERE, OUT, TABLES, FORMATS, SEEDS_MINI, STEPS, roster
from common_wf import ARMS, assertf, digest, lock, read, readcsv, sha, writerows
import training as wf


def run():
    assertf(wf.seal_items() == read(wf.TSEAL), "WF1 training code or codebooks changed")
    wf.perturb("ss")
    checks = {r["id"]: r for r in readcsv(TABLES / "fuentes.csv")}
    stamp = digest(dict(plan=sha(HERE / "plan.md"), wf=sha(wf.TSEAL), steps=STEPS,
                        seeds=SEEDS_MINI))
    materials = {}
    for fmt in FORMATS:
        paths = {x["split"] + "/" + x["id"] + ".ss": checks[x["id"]][fmt + "_ss"]
                 for x in roster() if x["split"] in {"train", "dev"}}
        data = wf.inputs("ss", custom=OUT / "inputs" / fmt)
        assertf(data[2] == paths and len(paths) == 12, ("Fitting manifest", fmt))
        materials[fmt] = data
    assertf(materials["wav"][2] == materials["flac"][2], "Lossless inputs differ")
    assertf(set(materials["wav"][2].values()).isdisjoint(materials["mp3"][2].values()),
            "Unchanged MP3 input")
    rows = []
    for n, seed in enumerate(SEEDS_MINI):
        paired = []
        for j, fmt in enumerate(FORMATS if n == 0 else FORMATS[::-1]):
            root = OUT / "fits" / fmt
            for arm in (ARMS if (n + j) % 2 == 0 else ARMS[::-1]):
                cfg = wf.recipe("ss", seed, arm)
                cfg.update(steps=STEPS, interval=105, valid_batches=4,
                           ntrain=10, nvalid=2, frames=45000)
                wf.fit(cfg, root, materials[fmt], stamp)
            pair = wf.audit_pair(root, "ss", seed)
            paired += [dict(source=fmt, **q) for q in pair]
        for key in ("init", "offsets", "mlx", "params", "export_bytes", "checkpoints", "steps"):
            assertf(len({q[key] for q in paired}) == 1, (seed, key))
        rows.extend(paired)
    print("Ajustes completos", len(rows), writerows(TABLES / "ajustes.csv", rows))


if __name__ == "__main__":
    with lock("mini", OUT):
        run()
