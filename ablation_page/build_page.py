"""Build the self-contained ablation page (index.html) from the expert label file.

The page holds the excerpts, generates one prompt per codebook version and batch,
and scores pasted model replies against the AGREE labels in the browser.

Usage: python ablation_page/build_page.py data/expert_labels.tsv --out ablation_page/index.html
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "analysis"))
from common import load_labels  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))


def batches(excerpts, cap):
    """First-fit-decreasing packing by text length so no batch exceeds `cap` characters."""
    bins = []
    for e in sorted(excerpts, key=lambda e: -len(e["c"])):
        for b in bins:
            if b[0] + len(e["c"]) <= cap:
                b[0] += len(e["c"])
                b[1].append(e["id"])
                break
        else:
            bins.append([len(e["c"]), [e["id"]]])
    out = [sorted(b[1], key=int) for b in bins]
    return sorted(out, key=lambda b: int(b[0]))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("labels")
    ap.add_argument("--out", default=os.path.join(HERE, "index.html"))
    ap.add_argument("--exclude", default="50", help="comma-separated excerpt IDs to leave out")
    ap.add_argument("--batch-chars", type=int, default=65000)
    args = ap.parse_args()

    skip = {s.strip() for s in args.exclude.split(",") if s.strip()}
    labels = load_labels(args.labels)
    # The page keeps the raw AGREE strings; it normalises them when scoring
    ex = [{"id": r["id"], "h": r["header"], "c": r["content"], "g1": r["g1"], "g2": r["g2"]}
          for r in labels.values() if r["id"] not in skip]
    data = {"ex": ex, "batches": batches(ex, args.batch_chars),
            "hard": ["19", "24", "34", "45"]}
    js = (json.dumps(data, ensure_ascii=False)
          .replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029"))
    template = open(os.path.join(HERE, "template.html"), encoding="utf-8").read()
    open(args.out, "w", encoding="utf-8").write(template.replace("__DATA__", js))
    print(f"Wrote {args.out}: {len(ex)} excerpts in {len(data['batches'])} batches")


if __name__ == "__main__":
    main()
