"""Inter-annotator agreement between the two experts' first-pass labels.

Usage: python analysis/agreement.py data/expert_labels.tsv
"""
import argparse
from collections import Counter

from common import load_labels


def kappa(a, b):
    n = len(a)
    po = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b)
    pe = sum(ca[k] * cb[k] for k in ca) / (n * n)
    return (po - pe) / (1 - pe), po


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("labels")
    args = ap.parse_args()
    rows = list(load_labels(args.labels).values())
    for tier, x, y in (("Tier 1", "a1", "b1"), ("Tier 2", "a2", "b2")):
        k, po = kappa([r[x] for r in rows], [r[y] for r in rows])
        print(f"{tier}: agreement {po:.1%} ({round(po * len(rows))}/{len(rows)}), Cohen's kappa {k:.2f}")
    print("\nAgreed Tier 1 distribution:", dict(Counter(r["g1"] for r in rows)))
    print("Agreed Tier 2 distribution:", dict(Counter(r["g2"] for r in rows)))
    hard = [r["id"] for r in rows if r["g2"] not in (r["a2"], r["b2"])]
    print("\nAgreed label matches neither first answer:", ", ".join(hard))


if __name__ == "__main__":
    main()
