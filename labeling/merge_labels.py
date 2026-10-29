"""
Merge labeler sheets, measure agreement, and score every keyword.

Usage (Round 2):
  python merge_labels.py --key round2/round2_key.csv \
      --sheets round2/round2_amanda.xlsx round2/round2_arshad.xlsx round2/round2_third.xlsx

Usage (any already-merged file, e.g. Round 1):
  python merge_labels.py --merged round1_merged.csv --label-cols amanda arshad third
  (needs header + content columns so keywords can be re-matched)

Outputs (in --out, default results/):
  merged.csv              one row per item: each person's label, majority, keywords
  disagreements.csv       rows where labelers differ, for the edge-case log
  keyword_precision.csv   per keyword: hits, precision (core) and (core+adjacent)
  report.md               the numbers in a form you can paste into the summary/paper
"""

from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path

import pandas as pd

from keywords import KEYWORDS_V0, KEYWORDS_V1, chunk_text, match_keywords

CANON = {
    "core housing": "core", "core": "core",
    "housing-adjacent": "adjacent", "housing adjacent": "adjacent", "adjacent": "adjacent",
    "not housing": "not", "not-housing": "not", "not": "not", "not commerce": "not",
    "unsure": "unsure",
}
CATS = ["core", "adjacent", "not", "unsure"]


def canon(v):
    if pd.isna(v) or str(v).strip() == "":
        return None
    return CANON.get(str(v).strip().lower(), str(v).strip().lower())


# ------------------------------------------------------------------ agreement
def fleiss_kappa(table: pd.DataFrame) -> float:
    """table: items x categories, counts of raters choosing each category."""
    n = table.sum(axis=1).iloc[0]
    N = len(table)
    if N == 0 or n < 2:
        return float("nan")
    p_j = table.sum(axis=0) / (N * n)
    P_i = ((table ** 2).sum(axis=1) - n) / (n * (n - 1))
    P_bar, P_e = P_i.mean(), (p_j ** 2).sum()
    return float("nan") if P_e == 1 else (P_bar - P_e) / (1 - P_e)


def kappa_for(labels: pd.DataFrame, mapping=None) -> tuple[float, int]:
    lab = labels.dropna()
    if mapping:
        lab = lab.apply(lambda col: col.map(mapping))
    cats = sorted(set(lab.values.ravel()))
    table = pd.DataFrame([[Counter(r)[c] for c in cats] for r in lab.values], columns=cats)
    return fleiss_kappa(table), len(lab)


def pairwise_agreement(labels: pd.DataFrame) -> pd.DataFrame:
    cols, out = list(labels.columns), []
    for i in range(len(cols)):
        for j in range(i + 1, len(cols)):
            both = labels[[cols[i], cols[j]]].dropna()
            out.append({"pair": f"{cols[i]} vs {cols[j]}", "n": len(both),
                        "pct_agree": round((both[cols[i]] == both[cols[j]]).mean(), 3) if len(both) else None})
    return pd.DataFrame(out)


def majority(row) -> str | None:
    vals = [v for v in row if v]
    if not vals:
        return None
    (top, c), *rest = Counter(vals).most_common()
    if rest and rest[0][1] == c:
        return "tie"
    return top


# ------------------------------------------------------------------ precision
def keyword_precision(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    gold = df[df.majority.isin(["core", "adjacent", "not"])]
    for kws, col in ((KEYWORDS_V0, "kw_v0"), (KEYWORDS_V1, "kw_v1")):
        for kw in kws:
            hit = gold[gold[col].fillna("").str.split("; ").apply(lambda xs: kw.name in xs)]
            n = len(hit)
            rows.append({
                "version": kw.version, "keyword": kw.name, "n_labeled_hits": n,
                "precision_core": round((hit.majority == "core").mean(), 3) if n else None,
                "precision_core_adj": round(hit.majority.isin(["core", "adjacent"]).mean(), 3) if n else None,
                "note": kw.note,
            })
    return pd.DataFrame(rows)


def recommend(p: float | None, n: int, keep: float, drop: float, min_n: int) -> str:
    if p is None or n < min_n:
        return f"too few labeled hits (<{min_n})"
    if p >= keep:
        return "keep"
    if p < drop:
        return "drop or rewrite"
    return "tighten (phrase / co-occurrence)"


# ------------------------------------------------------------------ io
def load_sheets(key_path: str, sheets: list[str]) -> tuple[pd.DataFrame, list[str]]:
    key = pd.read_csv(key_path)
    names = []
    for s in sheets:
        name = Path(s).stem.replace("round2_", "")
        lab = pd.read_excel(s, sheet_name="Labels")[["row_id", "category", "notes"]]
        lab = lab.rename(columns={"category": name, "notes": f"notes_{name}"})
        key = key.merge(lab, on="row_id", how="left")
        names.append(name)
    return key, names


def load_merged(path: str, label_cols: list[str]) -> pd.DataFrame:
    df = pd.read_csv(path) if path.endswith(".csv") else pd.read_excel(path)
    texts = [chunk_text(h, c) for h, c in zip(df.get("header", ""), df.get("content", ""))]
    df["kw_v0"] = ["; ".join(match_keywords(t, KEYWORDS_V0)) for t in texts]
    df["kw_v1"] = ["; ".join(match_keywords(t, KEYWORDS_V1)) for t in texts]
    if "slice" not in df:
        df["slice"] = "n/a"
    return df


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--key")
    ap.add_argument("--sheets", nargs="+")
    ap.add_argument("--merged")
    ap.add_argument("--label-cols", nargs="+")
    ap.add_argument("--out", default="results")
    ap.add_argument("--keep", type=float, default=0.70, help="precision (core+adj) to keep a keyword")
    ap.add_argument("--drop", type=float, default=0.40, help="precision (core+adj) below which to drop")
    ap.add_argument("--min-n", type=int, default=8)
    a = ap.parse_args()

    if a.key and a.sheets:
        df, names = load_sheets(a.key, a.sheets)
    elif a.merged and a.label_cols:
        df, names = load_merged(a.merged, a.label_cols), a.label_cols
    else:
        ap.error("give --key and --sheets, or --merged and --label-cols")

    for n in names:
        df[n] = df[n].map(canon)
    labels = df[names]
    df["n_labeled"] = labels.notna().sum(axis=1)
    df["majority"] = labels.apply(majority, axis=1)
    df["unanimous"] = labels.nunique(axis=1, dropna=True).eq(1) & df.n_labeled.eq(len(names))

    complete = labels[df.n_labeled == len(names)]
    k3, n3 = kappa_for(complete)
    k_bin, _ = kappa_for(complete[~complete.isin(["unsure"]).any(axis=1)],
                         {"core": "housing", "adjacent": "housing", "not": "not"})
    k_core, _ = kappa_for(complete[~complete.isin(["unsure"]).any(axis=1)],
                          {"core": "core", "adjacent": "other", "not": "other"})
    pair = pairwise_agreement(labels)

    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    df.to_csv(out / "merged.csv", index=False)
    dis = df[(df.n_labeled == len(names)) & ~df.unanimous]
    dis.to_csv(out / "disagreements.csv", index=False)

    prec = keyword_precision(df)
    prec["recommendation"] = [recommend(p, n, a.keep, a.drop, a.min_n)
                              for p, n in zip(prec.precision_core_adj, prec.n_labeled_hits)]
    prec.to_csv(out / "keyword_precision.csv", index=False)

    gold = df[df.majority.isin(["core", "adjacent", "not"])]
    has_permit = gold.kw_v0.fillna("").str.split("; ").apply(lambda xs: "permit*" in xs)
    kept = gold.kw_v1.fillna("").str.contains(r"permit", regex=True)
    permit_lines = []
    for label, mask in (("kept by v1 phrases", has_permit & kept), ("dropped by v1", has_permit & ~kept)):
        sub = gold[mask]
        if len(sub):
            permit_lines.append(f"| {label} | {len(sub)} | {(sub.majority == 'core').mean():.2f} | "
                                f"{sub.majority.isin(['core', 'adjacent']).mean():.2f} |")

    rnd = df[df.slice.astype(str).str.startswith("random") & df.majority.isin(["core", "adjacent", "not"])]
    dist = df.majority.value_counts().reindex(CATS + ["tie"], fill_value=0)
    confusion = Counter(tuple(sorted(set(r))) for r in complete.values if len(set(r)) > 1)

    lines = [
        "# Labeling results", "",
        f"Labelers: {', '.join(names)}  ",
        f"Rows: {len(df)} total, {n3} labeled by all {len(names)}", "",
        "## Agreement (Fleiss' kappa)", "",
        "| scheme | kappa |", "|---|---|",
        f"| 3-way (core / adjacent / not / unsure) | {k3:.3f} |",
        f"| housing vs not (core+adjacent vs not) | {k_bin:.3f} |",
        f"| core vs everything else | {k_core:.3f} |", "",
        pair.to_markdown(index=False), "",
        "## Majority label distribution", "",
        dist.to_frame("rows").to_markdown(), "",
        "## Most common disagreements", "",
        "| labels in conflict | rows |", "|---|---|",
        *[f"| {' / '.join(k)} | {v} |" for k, v in confusion.most_common(6)], "",
        f"{len(dis)} disagreement rows written to disagreements.csv; start the edge-case log from these.", "",
        "## Keyword precision", "",
        f"Keep at precision (core+adjacent) >= {a.keep}, drop below {a.drop}, needs >= {a.min_n} labeled hits.", "",
        prec.drop(columns=["note"]).to_markdown(index=False), "",
    ]
    if permit_lines:
        lines += ["## permit*: what phrase matching keeps vs drops", "",
                  "| bare permit* hits | rows | share core | share core+adj |", "|---|---|---|---|",
                  *permit_lines, "",
                  "If the dropped group is mostly 'not', the phrase rules are working. "
                  "Any core rows in it are patterns to add to keywords.py.", ""]
    if len(rnd):
        miss = rnd.majority.isin(["core", "adjacent"]).mean()
        lines += ["## Recall check (random rows with no keyword)", "",
                  f"{len(rnd)} labeled; {miss:.0%} were core or adjacent housing, i.e. missed by every keyword.", ""]
    lines += ["Caveat: rows were sampled per v1 keyword, so v0 precision here is only indicative; "
              "use Round 1 for v0 numbers."]
    (out / "report.md").write_text("\n".join(lines))
    print("\n".join(lines))


if __name__ == "__main__":
    main()
