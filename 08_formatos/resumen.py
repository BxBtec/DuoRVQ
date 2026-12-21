"""Ratios of pooled bytes. Never pool the two copies of lossless audio."""
from base import FORMATS, TABLES, roster, jamendo
from common_wf import ARMS, assertf, readcsv, writerows


def saving(now, lag):
    return 100 * (lag - now) / lag


def totals(rows):
    now, lag = (sum(int(r["bytes"]) for r in rows if r["arm"] == a) for a in ARMS)
    return now, lag, saving(now, lag)


def summary(rows):
    ids = sorted({q["id"] for q in rows})
    seeds = sorted({q["seed"] for q in rows})
    n = len(ids) * len(seeds)
    assertf(len(rows) == n * 2, "Incomplete pairs")
    now, lag, pct = totals(rows)
    artist = [totals([q for q in rows if q["id"] == i])[2] for i in ids]
    paired = [totals([q for q in rows if q["seed"] == s])[2] for s in seeds]
    def level_gain(first, last):
        return sum((1 if q["arm"] == "lag" else -1) * float(q[f"bits{j:02d}"])
                   for q in rows for j in range(first, last + 1)) / (n * (last - first + 1) * 4500)
    return dict(tracks=len(ids), seeds=len(seeds), now_bytes=now, lag_bytes=lag,
                now_mean=now/n, lag_mean=lag/n, saving_pct=pct,
                wins=sum(v > 0 for v in artist), ties=artist.count(0),
                seed_min=min(paired), seed_max=max(paired),
                gain_bits_1=level_gain(1, 1), gain_bits_2_12=level_gain(2, 12))


def panels():
    all_rows = roster()
    held = [r for r in all_rows if r["split"] == "test"]
    def distinct(data):
        ids = {}
        for row in data:
            ids.setdefault(row["group"], row["id"])
        return list(ids.values())
    return dict(pueblo20=[r["id"] for r in all_rows],
                originales4=[r["id"] for r in all_rows if r["edition"] == "wav"],
                pares16=[r["id"] for r in all_rows if r["edition"] == "flac"],
                grupos18=distinct(all_rows), prueba8=[r["id"] for r in held],
                grupos6=distinct(held), jamendo4=[r["id"] for r in jamendo()])


def tables(rows):
    out, details = [], []
    for fit in ("WF1", *FORMATS):
        for group, ids in panels().items():
            if fit != "WF1" and group not in ("prueba8", "grupos6", "jamendo4", "originales4"):
                continue
            for fmt in (("jamendo",) if group == "jamendo4" else FORMATS):
                subset = [r for r in rows if r["fit"] == fit and r["test"] == fmt and r["id"] in ids]
                out.append(dict(fit=fit, panel=group, test=fmt, **summary(subset)))
        for row in roster():
            if fit != "WF1" and row["split"] != "test":
                continue
            pair = [r for r in rows if r["fit"] == fit and r["id"] == row["id"]]
            raw, mp3 = (summary([r for r in pair if r["test"] == f]) for f in ("wav", "mp3"))
            details.append(dict(fit=fit, id=row["id"], split=row["split"], primary=row["edition"],
                                wav_pct=raw["saving_pct"], mp3_pct=mp3["saving_pct"],
                                shift_pp=mp3["saving_pct"] - raw["saving_pct"],
                                wav_now=raw["now_mean"], wav_lag=raw["lag_mean"],
                                mp3_now=mp3["now_mean"], mp3_lag=mp3["lag_mean"]))
    return out, details


if __name__ == "__main__":
    results, tracks = tables(readcsv(TABLES / "archivos.csv"))
    writerows(TABLES / "resumen.csv", results)
    writerows(TABLES / "por_tema.csv", tracks)
    for q in results:
        if q["panel"] in ("pueblo20", "originales4", "prueba8", "jamendo4"):
            print(q["fit"], q["panel"], q["test"], round(q["saving_pct"], 3), q["wins"], "/", q["tracks"])
