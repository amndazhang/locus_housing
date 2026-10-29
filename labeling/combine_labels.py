"""
Combine each person's filled-in labeling sheet (and optionally the LLM labels)
into one CSV that merge_labels.py can score.

Usage:
    python3 combine_labels.py arshad=arshad.xlsx amanda=amanda.xlsx sam=sam.xlsx \
        --llm llm_labels.csv
    python3 merge_labels.py --merged combined_labels.csv --label-cols arshad amanda sam
    python3 merge_labels.py --merged combined_labels.csv --label-cols arshad amanda sam llm --out results_with_llm
"""

import argparse

import pandas as pd

ap = argparse.ArgumentParser()
ap.add_argument("sheets", nargs="+", help="name=path.xlsx for each labeler")
ap.add_argument("--sample", default="labeling_sample.csv")
ap.add_argument("--llm", help="llm_labels.csv from label_with_llm.py")
ap.add_argument("--out", default="combined_labels.csv")
a = ap.parse_args()

df = pd.read_csv(a.sample)
for spec in a.sheets:
    name, path = spec.split("=", 1)
    sheet = pd.read_excel(path, sheet_name="Labels")[["item", "label"]].rename(columns={"label": name})
    df = df.merge(sheet, on="item", how="left")
    print(f"{name}: {df[name].notna().sum()} of {len(df)} rows labeled")
if a.llm:
    llm = pd.read_csv(a.llm)[["item", "llm_label"]].rename(columns={"llm_label": "llm"})
    df = df.merge(llm, on="item", how="left")
df.to_csv(a.out, index=False)
print(f"Wrote {a.out}")
