"""Draw Tier 1 and Tier 2 confusion matrices for each codebook version.

Writes, into --out-dir:
  tier1_confusion_2_columns.png      all versions, two per row
  tier2_confusion_2_columns.png      all versions, two per row
  tier2_confusion_<version>.png      one full-size Tier 2 matrix per version

Usage:
  python analysis/confusion_matrices.py data/expert_labels.tsv data/ablation_results.tsv --out-dir outputs
"""
import argparse
import os
import re

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from common import TIER1, TIER2, VERSIONS, load_labels, load_results  # noqa: E402

T1_SHORT = ["Core\nHousing", "Housing-\nAdjacent", "Not\nHousing"]
T2_SHORT = ["Occupants &\nTenants", "Res. Building\nCode", "Res. Development\nStandards", "Land Use &\nZoning",
            "Environment &\nLandscaping", "Property Maint.\n& Nuisance", "Public\nRight-of-Way", "Business",
            "Parks & Public\nSpaces", "Utilities &\nEnv. Health", "Government\nAdmin."]
INK, MUTED = "#1b2422", "#5d6966"


def matrix(answers, gold, labels, tier):
    low = [x.lower() for x in labels]
    m = np.zeros((len(labels), len(labels)), int)
    for i, (t1, t2) in answers.items():
        truth = gold[i]["g1" if tier == 1 else "g2"]
        pred = t1 if tier == 1 else t2
        if truth.lower() in low and pred.lower() in low:
            m[low.index(truth.lower()), low.index(pred.lower())] += 1
    return m


def draw(ax, m, labels, title, size=13, rotate=0, tier_lines=False):
    vmax = max(m.max(), 1)
    ax.imshow(m, cmap="Blues", vmin=0, vmax=vmax)
    n = len(m)
    for i in range(n):
        for j in range(n):
            ax.text(j, i, m[i, j], ha="center", va="center", fontsize=size, fontweight="bold",
                    color="white" if m[i, j] > 0.55 * vmax else INK)
    ax.set_xticks(range(n))
    ax.set_yticks(range(n))
    ax.set_xticklabels(labels, fontsize=8.5, rotation=rotate, ha="right" if rotate else "center")
    ax.set_yticklabels(labels, fontsize=8.5)
    ax.set_xticks(np.arange(-.5, n), minor=True)
    ax.set_yticks(np.arange(-.5, n), minor=True)
    ax.grid(which="minor", color="white", lw=2)
    ax.tick_params(which="both", length=0)
    for sp in ax.spines.values():
        sp.set_visible(False)
    if tier_lines:
        for b in (2.5, 5.5):
            ax.axhline(b, color=MUTED, lw=1.2)
            ax.axvline(b, color=MUTED, lw=1.2)
    ax.set_title(title, fontsize=11, fontweight="bold", pad=8)
    ax.set_xlabel("Model prediction", fontsize=9, fontweight="bold")
    ax.set_ylabel("Agreed label", fontsize=9, fontweight="bold")


def note(ax, text, size):
    ax.axis("off")
    ax.text(.05, .9, "How to read", fontsize=size + 2, fontweight="bold", va="top")
    ax.text(.05, .8, text, fontsize=size, va="top", linespacing=1.7)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("labels")
    ap.add_argument("results")
    ap.add_argument("--out-dir", default="outputs")
    ap.add_argument("--run", default="1")
    args = ap.parse_args()
    os.makedirs(args.out_dir, exist_ok=True)

    gold = load_labels(args.labels)
    allres = load_results(args.results)
    res = {v: allres[(v, args.run)] for v in VERSIONS if (v, args.run) in allres}
    n_ex = len(next(iter(res.values())))
    base_note = (f"Rows are the agreed (AGREE) label.\nColumns are the model's answer.\n"
                 f"The diagonal is correct answers.\n\n{n_ex} excerpts per version, run {args.run}.")

    rows = (len(res) + 2) // 2

    # Tier 1, two per row
    fig, axs = plt.subplots(rows, 2, figsize=(10.5, 5 * rows))
    axs = axs.ravel()
    for k, (v, ans) in enumerate(res.items()):
        m = matrix(ans, gold, TIER1, 1)
        draw(axs[k], m, T1_SHORT, f"{v}\nTier 1 accuracy {np.trace(m) / m.sum():.1%}")
    for ax in axs[len(res):]:
        ax.axis("off")
    note(axs[len(res)], base_note, 10)
    fig.suptitle("Tier 1 confusion matrices by codebook version", fontsize=15, fontweight="bold", y=.99)
    fig.subplots_adjust(left=.12, right=.97, top=.92, bottom=.06, hspace=.45, wspace=.35)
    fig.savefig(os.path.join(args.out_dir, "tier1_confusion_2_columns.png"), dpi=160, facecolor="white")
    plt.close(fig)

    # Tier 2, two per row
    t2_note = base_note + "\nGrey lines separate the tiers: Core Housing,\nHousing-Adjacent, Not Housing."
    fig, axs = plt.subplots(rows, 2, figsize=(18.5, 9.7 * rows))
    axs = axs.ravel()
    for k, (v, ans) in enumerate(res.items()):
        m = matrix(ans, gold, TIER2, 2)
        draw(axs[k], m, T2_SHORT, f"{v}\nexact subcategory match {np.trace(m) / max(m.sum(), 1):.1%}",
             size=11, rotate=40, tier_lines=True)
        axs[k].title.set_fontsize(14)
    for ax in axs[len(res):]:
        ax.axis("off")
    note(axs[len(res)], t2_note, 13)
    fig.suptitle("Tier 2 confusion matrices by codebook version", fontsize=20, fontweight="bold", y=.992)
    fig.subplots_adjust(left=.09, right=.985, top=.95, bottom=.06, hspace=.38, wspace=.26)
    fig.savefig(os.path.join(args.out_dir, "tier2_confusion_2_columns.png"), dpi=110, facecolor="white")
    plt.close(fig)

    # Tier 2, one per version
    for v, ans in res.items():
        m = matrix(ans, gold, TIER2, 2)
        fig, ax = plt.subplots(figsize=(11.5, 9.6))
        draw(ax, m, T2_SHORT, f"Tier 2 confusion matrix: {v}\nexact subcategory match {np.trace(m) / max(m.sum(), 1):.1%}",
             size=11, rotate=40, tier_lines=True)
        fig.text(.5, .012, "Grey lines separate the tiers: Core Housing, Housing-Adjacent, Not Housing.",
                 ha="center", fontsize=9, color=MUTED)
        fig.tight_layout(rect=(0, .03, 1, 1))
        slug = re.sub(r"[^a-z0-9]+", "_", v.lower()).strip("_")
        fig.savefig(os.path.join(args.out_dir, f"tier2_confusion_{slug}.png"), dpi=160, facecolor="white")
        plt.close(fig)
    print(f"Wrote confusion matrices to {args.out_dir}/")


if __name__ == "__main__":
    main()
