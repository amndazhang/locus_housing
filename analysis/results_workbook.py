"""Build the Excel results workbook (Summary, By excerpt, Wrong in every version).

Accuracy cells are live formulas over the 'By excerpt' sheet, so editing an
agreed label there updates every score.

Usage:
  python analysis/results_workbook.py data/expert_labels.tsv data/ablation_results.tsv \
      --out outputs/Locus_ablation_results.xlsx [--run 1]
"""
import argparse
import os

from openpyxl import Workbook
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter as L

from common import DISPUTED, VERSIONS, load_labels, load_results

REMOVED = ["Nothing (baseline)", "The three Tier 1 definitions",
           "The Examples column in the Tier 2 table", "The instructions under both tables",
           "Definitions, examples and instructions"]

ARIAL = Font(name="Arial", size=10)
BOLD = Font(name="Arial", size=10, bold=True)
HEAD = Font(name="Arial", size=10, bold=True, color="FFFFFF")
HEAD_FILL = PatternFill("solid", fgColor="0F5E59")
GREY = PatternFill("solid", fgColor="E8EEEC")
MISS = PatternFill("solid", fgColor="F6D5CE")
WRAP = Alignment(wrap_text=True, vertical="top")


def header(ws, values, row=1):
    for i, v in enumerate(values, 1):
        c = ws.cell(row, i, v)
        c.font, c.fill = HEAD, HEAD_FILL
        c.alignment = Alignment(wrap_text=True, vertical="center")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("labels")
    ap.add_argument("results")
    ap.add_argument("--out", default="outputs/Locus_ablation_results.xlsx")
    ap.add_argument("--run", default="1")
    args = ap.parse_args()

    gold = load_labels(args.labels)
    allres = load_results(args.results)
    res = {v: allres[(v, args.run)] for v in VERSIONS if (v, args.run) in allres}
    versions = [v for v in VERSIONS if v in res]
    ids = sorted(res[versions[0]], key=int)
    last = len(ids) + 1

    wb = Workbook()
    # ---- By excerpt
    ex = wb.active
    ex.title = "By excerpt"
    cols = ["Excerpt", "Heading", "Disputed label", "Agreed Tier 1", "Agreed Tier 2"]
    for v in versions:
        cols += [f"{v}: model Tier 1", f"{v}: model Tier 2", f"{v}: Tier 1 correct", f"{v}: Tier 2 correct"]
    wrong_col = len(cols) + 1
    cols.append(f"Versions wrong on Tier 2 (of {len(versions)})")
    header(ex, cols)
    for r, i in enumerate(ids, 2):
        g = gold[i]
        for c, val in enumerate([int(i), g["header"], "Yes" if i in DISPUTED else "No", g["g1"], g["g2"]], 1):
            ex.cell(r, c, val)
        for k, v in enumerate(versions):
            b = 6 + 4 * k
            ex.cell(r, b, res[v][i][0])
            ex.cell(r, b + 1, res[v][i][1])
            ex.cell(r, b + 2, f"=IF({L(b)}{r}=$D{r},1,0)")
            ex.cell(r, b + 3, f"=IF(AND({L(b)}{r}=$D{r},{L(b + 1)}{r}=$E{r}),1,0)")
        ex.cell(r, wrong_col, f"={len(versions)}-(" + "+".join(f"{L(9 + 4 * k)}{r}" for k in range(len(versions))) + ")")
    for row in ex.iter_rows(min_row=2, max_row=last):
        for c in row:
            c.font, c.alignment = ARIAL, WRAP
    for k in range(len(versions)):
        for off in (2, 3):
            col = L(6 + 4 * k + off)
            ex.conditional_formatting.add(f"{col}2:{col}{last}", CellIsRule(operator="equal", formula=["0"], fill=MISS))
    wc = L(wrong_col)
    ex.conditional_formatting.add(f"{wc}2:{wc}{last}", CellIsRule(operator="equal", formula=[str(len(versions))], fill=MISS))
    for c, w in zip(range(1, wrong_col + 1), [8, 38, 10, 17, 34] + [17, 34, 9, 9] * len(versions) + [14]):
        ex.column_dimensions[L(c)].width = w
    ex.row_dimensions[1].height = 44
    ex.freeze_panes = "C2"
    ex.auto_filter.ref = f"A1:{wc}{last}"

    # ---- Summary
    s = wb.create_sheet("Summary", 0)
    s["A1"] = f"Locus housing ablation: results, run {args.run}"
    s["A1"].font = Font(name="Arial", size=14, bold=True)
    s["A2"] = f"{len(ids)} excerpts scored against the AGREE labels."
    s["A2"].font = ARIAL
    header(s, ["Codebook version", "What was removed", "Excerpts scored", "Tier 1 accuracy", "Tier 2 accuracy",
               "Tier 1 change vs full", "Tier 2 change vs full", "Tier 1 excl. disputed", "Tier 2 excl. disputed"], row=4)

    def rng(col):
        return f"'By excerpt'!${col}$2:${col}${last}"

    for k, v in enumerate(versions):
        r = 5 + k
        t1, t2 = L(8 + 4 * k), L(9 + 4 * k)
        vals = [v, REMOVED[VERSIONS.index(v)], f"=COUNTA({rng(L(6 + 4 * k))})",
                f"=AVERAGE({rng(t1)})", f"=AVERAGE({rng(t2)})",
                "" if k == 0 else f"=D{r}-$D$5", "" if k == 0 else f"=E{r}-$E$5",
                f'=AVERAGEIFS({rng(t1)},{rng("C")},"No")', f'=AVERAGEIFS({rng(t2)},{rng("C")},"No")']
        for c, val in enumerate(vals, 1):
            cell = s.cell(r, c, val)
            cell.font = ARIAL
            if c in (4, 5, 8, 9):
                cell.number_format = "0.0%"
            if c in (6, 7):
                cell.number_format = "+0.0%;-0.0%;0.0%"

    # Expert agreement row (computed in Python from first-pass labels; written as a value)
    n = len(gold)
    a1 = sum(g["a1"] == g["b1"] for g in gold.values()) / n
    a2 = sum(g["a2"] == g["b2"] for g in gold.values()) / n
    er = 5 + len(versions)
    for c, val in enumerate(["Two experts, before reconciling", f"First-pass labels, all {n} excerpts", n, a1, a2], 1):
        cell = s.cell(er, c, val)
        cell.font, cell.fill = Font(name="Arial", size=10, italic=True), GREY
        if c in (4, 5):
            cell.number_format = "0.0%"
    notes = ["Notes",
             "Accuracy figures are formulas over the 'By excerpt' sheet.",
             "Tier 2 counts as correct only when Tier 1 is also correct.",
             "Disputed = excerpts where the agreed label matched neither expert's first answer.",
             "The expert row is calculated by the script from the label file, not by a formula.",
             "Single run per version: gaps under roughly 10 points are within chance at this sample size."]
    for i, t in enumerate(notes):
        s.cell(er + 2 + i, 1, t).font = BOLD if i == 0 else ARIAL
    for c, w in zip("ABCDEFGHI", [30, 40, 10, 11, 11, 13, 13, 13, 13]):
        s.column_dimensions[c].width = w
    s.row_dimensions[4].height = 32

    # ---- Wrong in every version
    w = wb.create_sheet("Wrong in every version")
    header(w, ["Excerpt", "Heading", f"Model's answers (all {len(versions)} versions)", "Agreed label",
               "Expert A first answer", "Expert B first answer"])
    r = 2
    for i in ids:
        g = gold[i]
        agreed = (g["g1"], g["g2"])
        answers = [res[v][i] for v in versions]
        if any(a == agreed for a in answers):
            continue
        uniq = list(dict.fromkeys(answers))
        vals = [int(i), g["header"],
                "; ".join(f"{a[0]} | {a[1]} ({answers.count(a)} of {len(versions)})" for a in uniq),
                " | ".join(agreed), f"{g['a1']} | {g['a2']}", f"{g['b1']} | {g['b2']}"]
        for c, val in enumerate(vals, 1):
            cell = w.cell(r, c, val)
            cell.font, cell.alignment = ARIAL, WRAP
        r += 1
    for c, x in zip("ABCDEF", [8, 36, 50, 44, 44, 44]):
        w.column_dimensions[c].width = x
    w.freeze_panes = "A2"

    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    wb.save(args.out)
    print(f"Wrote {args.out} ({r - 2} excerpts wrong in every version)")


if __name__ == "__main__":
    main()
