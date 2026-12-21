"""Draw the paired comparison from the measured file sizes."""
import os
from base import OUT, TABLES
from common_wf import RESULT, readcsv

os.environ.setdefault("MPLCONFIGDIR", str(OUT / "matplotlib"))
import matplotlib
matplotlib.use("Agg")
from matplotlib import pyplot as plt


def pct(v, places=1):
    return f"{v:+.{places}f} %".replace(".", ",").replace("-", "−")


def plot(rows, summary, dest):
    artists = {r["id"]: r["artist"] for r in readcsv(RESULT / "external/releases.csv")}
    titles = {"wav": "WAV / FLAC", "mp3": "Tras MP3"}
    colors = {"wav": "#944318", "mp3": "#006D76"}
    ink, muted = "#152B3E", "#475F6C"
    data = [r for r in rows if r["fit"] == "WF1"]
    data.sort(key=lambda q: float(q["wav_pct"]))
    values = {r["test"]: float(r["saving_pct"]) for r in summary
              if r["fit"] == "WF1" and r["panel"] == "pueblo20"}
    fig = plt.figure(figsize=(12.4, 9), facecolor="white")
    fig.text(.04, .95, "El mismo tema antes y después de pasar por MP3",
             fontsize=21, color=ink, weight="bold")
    fig.text(.04, .907, "Ahorro al usar el cuadro actual frente al anterior, con los predictores originales de WF1.",
             fontsize=12.3, color=muted)
    fig.text(.04, .87, "Un valor negativo indica que el archivo de índices ocupa más bytes.",
             fontsize=11, color=muted)
    ax = fig.add_axes([.375, .09, .418, .70])
    ax.spines[:].set_visible(False)
    ax.set_xlim(-26, 13)
    ax.set_ylim(len(data) + 1.2, -.6)
    ax.set_yticks([])
    ax.xaxis.tick_top()
    ticks = list(range(-25, 11, 5))
    ax.set_xticks(ticks, [pct(t, 0) if t else "0 %" for t in ticks])
    ax.tick_params(axis="x", labelsize=9, pad=7, length=0, colors=muted)
    for t in ticks:
        ax.axvline(t, color="#758696" if t == 0 else "#E4EBED", lw=1.15 if t == 0 else .75, zorder=0)
    # Left and right columns share the exact y coordinates of the paired points.
    def label(x, y, name, **kw):
        ax.text(x, y, name, transform=ax.get_yaxis_transform(), clip_on=False, va="center", **kw)
    label(-.80, -1.26, "ARTISTA  /  PUEBLO NUEVO", size=9, weight="bold", color=muted)
    for j, fmt in enumerate(("wav", "mp3")):
        label(1.19 + .21*j, -1.26, titles[fmt], ha="right", color=colors[fmt], size=10, weight="bold")
    for idx, row in enumerate([*data, None]):
        total = row is None
        pos = idx + .55 if total else idx
        val = values if total else {f: float(row[f + "_pct"]) for f in titles}
        if total:
            ax.plot([-.80, 1.40], [idx-.25]*2, transform=ax.get_yaxis_transform(),
                    color="#A9B8BD", clip_on=False, linewidth=1)
            label(-.8, pos, "Total por suma de bytes", size=11, color=ink, weight="bold")
        else:
            label(-.80, pos, row["id"].upper(), size=8.5, color=muted)
            label(-.65, pos, artists[row["id"]], size=9.5, color=ink,
                  weight="bold" if row["primary"] == "wav" else "normal")
        ax.plot([val["wav"], val["mp3"]], [pos, pos], lw=2, color="#B3C3C9", zorder=1)
        for j, fmt in enumerate(("wav", "mp3")):
            ax.scatter(val[fmt], pos, s=76 if total else 48, zorder=2, edgecolor="white",
                       lw=.8, facecolor=colors[fmt], marker="o" if j == 0 else "D")
            label(1.19 + .21*j, pos, pct(val[fmt], 2), size=10, ha="right",
                  weight="bold" if total else "normal", color=colors[fmt])
    fig.text(.04, .035, "SpectroStream   ·   180 s por tema   ·   8 semillas   ·   MP3 a 320 kb/s   ·   En negrita, las cuatro fuentes WAV del paper.",
             fontsize=10, color=muted)
    fig.savefig(dest, dpi=165, facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    plot(readcsv(TABLES / "por_tema.csv"), readcsv(TABLES / "resumen.csv"), TABLES / "por_tema.png")
