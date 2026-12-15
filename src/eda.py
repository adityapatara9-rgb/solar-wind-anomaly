"""Plots for the exploratory analysis and the detector results."""
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
from matplotlib.ticker import NullFormatter
from scipy.stats import skew

BLUE, ORANGE, INK, GREY = "#257de0", "#f47230", "#191919", "#666666"
TYPE_COLORS = {"ICME": "#d62728", "ICME candidate": "#e377c2", "SIR": "#f5a623", "HSS": "#2ca02c", "Unclassified": "#888888"}
CORE = ["V", "Np", "Tp", "B", "Bz"]
LOG_COLS = ["Np", "Tp", "B"]          # right-skewed, ~symmetric after log10
LABELS = {"V": "V (km/s)", "Np": "Np (cm$^{-3}$)", "Tp": "Tp (K)", "B": "|B| (nT)", "Bz": "Bz GSM (nT)",
          "beta": "plasma β", "alpha_ratio": "Na/Np", "Dst": "Dst (nT)"}


def style(ax):
    ax.grid(True, color="#e6e6e6", lw=0.6)
    ax.set_axisbelow(True)
    ax.spines[["top", "right"]].set_visible(False)
    ax.tick_params(colors=GREY, labelsize=8)


def expected_tp(v):
    """Tp of ordinary solar wind at speed v (Lopez 1987), K. ICMEs are much colder than this."""
    return np.where(v < 500, (0.031 * v - 5.1) ** 2, 0.51 * v - 142) * 1e3


def skewness_table(df):
    return {c: (skew(df[c].dropna()), skew(np.log10(df[c].dropna())) if c in LOG_COLS else None) for c in CORE}


def plot_distributions(df, path):
    fig, axes = plt.subplots(2, 5, figsize=(15, 5.5))
    for i, c in enumerate(CORE):
        x = df[c].dropna()
        axes[0, i].hist(x, bins=80, color=BLUE)
        axes[0, i].set_ylabel("number of hours", fontsize=8)
        axes[0, i].set_title(f"{LABELS[c]}   skew = {skew(x):.2f}", fontsize=9)
        style(axes[0, i])
        if c in LOG_COLS:
            axes[1, i].hist(np.log10(x), bins=80, color=ORANGE)
            axes[1, i].set_title(f"log10 {c}   skew = {skew(np.log10(x)):.2f}", fontsize=9)
            style(axes[1, i])
        else:
            axes[1, i].axis("off")
    fig.suptitle("Hourly distributions (top: raw, bottom: log10 of the skewed ones)", fontsize=11)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def plot_long_series(df, path):
    cols = ["sunspot", "V", "Np", "B", "Bz", "Dst"]
    daily = df[cols].resample("1D").mean()
    fig, axes = plt.subplots(len(cols), 1, figsize=(14, 12), sharex=True)
    for ax, c in zip(axes, cols):
        ax.plot(daily.index, daily[c], color=GREY if c == "sunspot" else BLUE, lw=0.6, label="daily mean")
        if c != "sunspot":
            ax.plot(daily.index, daily[c].rolling(27, center=True).median(), color=ORANGE, lw=1.6,
                    label="27-day rolling median")
        ax.set_ylabel(LABELS.get(c, "sunspot no."), fontsize=9)
        style(ax)
    axes[1].legend(loc="upper left", fontsize=8, frameon=False)
    axes[0].set_title("Solar wind and Dst over the solar cycle", fontsize=11)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def plot_event(df, start, end, path, title, marks=(), intervals=None):
    """Stacked panels for one event; marks = [(timestamp, label), ...]; intervals = catalogue rows to shade, coloured by type."""
    w = df.loc[start:end]
    panels = ["B", "Bz", "V", "Np", "Tp", "beta", "alpha_ratio", "Dst"]
    fig, axes = plt.subplots(len(panels), 1, figsize=(12, 13), sharex=True)
    for ax, c in zip(axes, panels):
        ax.plot(w.index, w[c], color=BLUE, lw=1.4)
        if c == "Bz":
            ax.plot(w.index, w.By, color=ORANGE, lw=1.4)
            ax.legend(["Bz", "By"], loc="upper right", fontsize=8, frameon=False)
        if c == "Tp":
            ax.plot(w.index, expected_tp(w.V), color=GREY, lw=1, ls="--")
            ax.legend(["Tp", "Texp(V)"], loc="upper right", fontsize=8, frameon=False)
        if c in ("Tp", "beta"):
            ax.set_yscale("log")
            ax.yaxis.set_minor_formatter(NullFormatter())
        if c in ("Bz", "Dst"):
            ax.axhline(0, color=GREY, lw=0.6)
        ax.set_ylabel(LABELS[c] if c != "Bz" else "By, Bz GSM (nT)", fontsize=9)
        style(ax)
        for t, _ in marks:
            ax.axvline(t, color=INK, lw=0.8, ls=":")
        if intervals is not None:
            for iv in intervals.itertuples():
                ax.axvspan(iv.start, iv.end, color=TYPE_COLORS[iv.type], alpha=0.18, lw=0)
    for t, label in marks:
        axes[0].annotate(label, (t, 1.02), xycoords=("data", "axes fraction"), fontsize=8, ha="center")
    if intervals is not None:
        axes[0].legend(handles=[Patch(color=TYPE_COLORS[t], alpha=0.3, label=t) for t in intervals.type.unique()],
                       loc="upper right", fontsize=8, frameon=False)
    axes[0].set_title(title, fontsize=11, pad=30)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def plot_yearly_rate(rates, path, title):
    """rates: index = year, one column per method, values = % of hours flagged."""
    ax = rates.plot.bar(figsize=(16, 4), color=[BLUE, ORANGE], width=0.75, rot=0)
    ax.set_ylabel("% of hours flagged")
    ax.set_xlabel("")
    ax.legend(frameon=False, fontsize=9)
    ax.set_title(title, fontsize=11)
    style(ax)
    ax.figure.tight_layout()
    ax.figure.savefig(path, dpi=150)
    plt.close(ax.figure)


def plot_types(cat, path):
    """Violin per structure type; types with few intervals are left out."""
    types = [t for t in ("ICME", "SIR", "HSS", "Unclassified") if (cat.type == t).sum() >= 20]
    panels = {"max_V": "max V (km/s)", "median_T_ratio": "log10 (Tp / expected Tp)", "max_B": "max |B| (nT)", "min_dst": "min Dst (nT)"}
    fig, axes = plt.subplots(1, 4, figsize=(16, 4.5))
    for ax, (c, label) in zip(axes, panels.items()):
        data = [cat.loc[cat.type == t, c].dropna() for t in types]
        parts = ax.violinplot([np.log10(d) for d in data] if c == "median_T_ratio" else data, showmedians=True, showextrema=False)
        for body in parts["bodies"]:
            body.set(facecolor=BLUE, alpha=0.5)
        parts["cmedians"].set_color(INK)
        ax.set_xticks(range(1, len(types) + 1), [f"{t}\nn={len(d)}" for t, d in zip(types, data)])
        ax.set_ylabel(label, fontsize=9)
        style(ax)
    axes[1].axhline(np.log10(0.5), color=ORANGE, lw=1, ls="--")          # below this line = too cold, ICME sign
    axes[3].axhline(-50, color=ORANGE, lw=1, ls="--")                    # storm threshold
    fig.suptitle("Anomalous intervals by type (line in each violin = median)", fontsize=11)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)
