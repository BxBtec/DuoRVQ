"""Local pilot. WF1 sources, weights and measurements are read-only."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "publicacion/codigo"))
from common_wf import RESULT, ROOT, TOKENS, X, assertf, hashb, readcsv

OUT = ROOT / "salidas/formatos"
TABLES = HERE / "resultados"
FORMATS = ("wav", "flac", "mp3")
SEEDS_MINI = (202801, 202802)
STEPS = 420
SECONDS = 180


def roster():
    tracks = readcsv(RESULT / "external/sources.csv")
    cohorts = {r["id"]: r for r in readcsv(RESULT / "cohorts/external.csv")}
    streams = {r["id"]: r for r in readcsv(RESULT / "cohorts/external-ss.csv")}
    paired = sorted((r["id"] for r in tracks if r["second_edition"] == "identical"),
                    key=lambda i: hashb(("mp3-piloto/" + i).encode()))
    wav = [r["id"] for r in tracks if r["edition"] == "wav"]
    assertf(len(paired) == 16 and len(wav) == 4, "Unexpected sources")
    result = []
    groups = {}
    for r in tracks:
        i = r["id"]
        if i not in paired + wav:
            continue
        split = "train" if i in paired[:10] else "dev" if i in paired[10:12] else "test"
        group = cohorts[i]["performer_group"]
        assertf(groups.setdefault(group, split) == split, ("Group overlap", group))
        assertf(r["pcm_sha"] == streams[i]["clip"] == cohorts[i]["pcm"], i)
        result.append(dict(r, split=split, group=group, ss=streams[i]["container"]))
    assertf(len({r["artist"] for r in result}) == len({r["ss"] for r in result}) == 20, "Overlap")
    return result


def jamendo():
    return readcsv(RESULT / "cohorts/replica-ss.csv")[:4]


def token(row, fmt):
    if fmt == "jamendo":
        return TOKENS / "replica" / (row["id"] + ".ss")
    return OUT / "inputs" / fmt / row["split"] / (row["id"] + ".ss")
