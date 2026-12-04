# Locus Housing Codebook Ablation

Tools for testing which parts of the Locus housing codebook help a language model reproduce expert labels on U.S. municipal code excerpts.

Each excerpt gets two labels:

- **Tier 1:** Core Housing, Housing-Adjacent or Not Housing
- **Tier 2:** a subcategory within that tier (11 in round 1)

The ablation removes one part of the codebook at a time and measures how accuracy against the experts' agreed (AGREE) labels changes.

| Version | What is removed |
|---|---|
| Full codebook | Nothing (baseline) |
| No Tier 1 definitions | The three Tier 1 definitions |
| No Examples column | The Examples column in the Tier 2 table |
| No decision instructions | The instructions under both tables |
| Labels only | Definitions, examples and instructions |

## Repository layout

```
ablation_page/
  template.html        Page template: prompts, codebook text and in-browser scoring
  build_page.py        Fills the template with the excerpts -> index.html
analysis/
  common.py            Shared loaders and label lists
  agreement.py         Expert inter-annotator agreement (percent agreement, Cohen's kappa)
  results_workbook.py  Excel workbook with formula-driven accuracy per version
  confusion_matrices.py  Tier 1 and Tier 2 confusion matrices
data/                  Inputs (not committed; see data/README.md)
```

## Setup

```bash
pip install -r requirements.txt
```

Put `expert_labels.tsv` (and later `ablation_results.tsv`) in `data/`. Formats are described in `data/README.md`.

## Workflow

### 1. Check expert agreement

```bash
python analysis/agreement.py data/expert_labels.tsv
```

Prints first-pass agreement and Cohen's kappa for both tiers, the label distribution, and the excerpts whose agreed label matched neither expert.

### 2. Build the ablation page

```bash
python ablation_page/build_page.py data/expert_labels.tsv --out ablation_page/index.html
```

Options: `--exclude 50` (comma-separated IDs to leave out; default excludes the truncated excerpt 50) and `--batch-chars 65000` (maximum characters of excerpt text per batch).

Open `index.html` in a browser. For each codebook version:

1. Copy each batch prompt into a **new** chat with the model (memory and custom instructions off, same model throughout).
2. Paste the model's reply (`ID | Primary Category | Subcategory` lines) back into the page.
3. When finished, click **Copy results as a table** and save the text as `data/ablation_results.tsv`.

Scores are kept in the browser's local storage only, so copy them out before clearing it.

### 3. Build the results workbook

```bash
python analysis/results_workbook.py data/expert_labels.tsv data/ablation_results.tsv \
    --out outputs/Locus_ablation_results.xlsx --run 1
```

Sheets:

- **Summary:** Tier 1 and Tier 2 accuracy per version, change from the full codebook, accuracy excluding disputed excerpts, and first-pass expert agreement for comparison.
- **By excerpt:** each excerpt's agreed label beside every version's answer, with misses shaded. Accuracy cells are formulas, so editing an agreed label updates the summary.
- **Wrong in every version:** excerpts no version labelled correctly.

Open the file in Excel or LibreOffice to calculate the formulas.

### 4. Draw confusion matrices

```bash
python analysis/confusion_matrices.py data/expert_labels.tsv data/ablation_results.tsv --out-dir outputs
```

## Scoring rules

- Tier 2 counts as correct only when Tier 1 is also correct.
- Labels are matched case-insensitively, ignoring bracketed tags and punctuation.
- "Disputed" excerpts (19, 24, 34, 45 in round 1) are those whose agreed label matched neither expert's first answer; accuracy is reported with and without them.

## Limitations

- Round 1 used 49 excerpts and one run per version. Each excerpt is worth about 2 percentage points, so gaps under roughly 10 points are within chance.
- No round 1 excerpt has Residential Development Standards as its agreed label, so that subcategory is untested.
- The prompt text in `ablation_page/template.html` is the round 1 codebook. Update the `T1`, `T2`, `INSTR1` and `INSTR2` constants (and the version list) before testing a revised codebook.
- If codebook examples are drawn from the scored excerpts, exclude those excerpts from scoring.
