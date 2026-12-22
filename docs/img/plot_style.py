"""Shared matplotlib style for docs plots. Copy this file into docs/img/ of a repo.

    from plot_style import save

    def draw(fig, theme, data):
        ax = fig.subplots()
        ax.barh(list(data), list(data.values()), color=theme["series"][0])
        ax.set_xlabel("PER (%)")

    save("docs/img/per-by-language", draw, per)   # writes .json and .png

save() writes the data to <stem>.json, then draws one white-background PNG,
<stem>.png. A figure check compares the JSON with a fresh read, because the
PNG bytes move between matplotlib versions. With DOCS_FIGURES_DATA_ONLY set,
only the JSON is written, and matplotlib is not needed. Embed the figure with
![alt text](img/per-by-language.png).

The categorical order is fixed: series 1 takes theme["series"][0], and so on.
Fold a ninth series into "Other". Colours come from the reference palette of the
dataviz skill; the steps are validated for colour-vision deficiency.
"""
import json
import os

THEME = {
    "surface": "#ffffff", "text": "#191919", "muted": "#666666", "grid": "#e6e6e6",
    "series": ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"],
    "sequential": "Blues",
}


def style(theme=THEME):
    import matplotlib

    return {
        "figure.facecolor": theme["surface"], "axes.facecolor": theme["surface"],
        "savefig.facecolor": theme["surface"],
        "text.color": theme["text"], "axes.labelcolor": theme["text"], "axes.titlecolor": theme["text"],
        "xtick.color": theme["muted"], "ytick.color": theme["muted"], "axes.edgecolor": theme["muted"],
        "axes.grid": True, "axes.axisbelow": True, "grid.color": theme["grid"], "grid.linewidth": 0.8,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.prop_cycle": matplotlib.cycler(color=theme["series"]),
        "font.family": "sans-serif", "font.size": 10,
        "axes.titlesize": 11, "axes.titleweight": "bold", "axes.titlelocation": "left",
        "lines.linewidth": 2, "lines.markersize": 6,
        "legend.frameon": False,
    }


def save(stem, draw, data, width=7.0, height=3.6):
    """Write <stem>.json and <stem>.png. draw(fig, theme, data) builds the plot."""
    with open(f"{stem}.json", "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=1, ensure_ascii=False)
        handle.write("\n")
    if os.environ.get("DOCS_FIGURES_DATA_ONLY"):
        return
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    with plt.rc_context(style()):
        fig = plt.figure(figsize=(width, height), layout="constrained")
        draw(fig, THEME, data)
        fig.savefig(f"{stem}.png", dpi=150, facecolor="white", bbox_inches="tight")
        plt.close(fig)
