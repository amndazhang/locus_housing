# LOCUS Housing

Tools for finding and classifying housing-related local laws in [LOCUS-v1](https://huggingface.co/datasets/LocalLaws/LOCUS-v1), a corpus of U.S. city and county code sections. The project builds a housing taxonomy, collects expert labels, benchmarks LLM labelling against them, and tests which parts of the labelling codebook matter.

Each law section is labelled on two levels:

- **Tier 1:** Core Housing, Housing-Adjacent or Not Housing
- **Tier 2:** a subcategory within that tier, such as Occupants and Tenants, Land Use & Zoning or Business

## Repository layout

```
download.py              Pull all substantive sections from LOCUS-v1 into a local Parquet file
inductive_taxonomy.py    Draft a housing taxonomy from LLM-extracted micro-topics
labeling/
  export_sample.py       Draw a labelling sample (random + rare housing topics)
  keywords.py            Keyword rules (v0 and revised v1) for finding housing sections
  label_with_llm.py      Label the sample with an LLM via OpenRouter
  combine_labels.py      Join each labeller's sheet (and the LLM labels) into one CSV
  merge_labels.py        Agreement (Fleiss' kappa), disagreements and keyword precision
ablation_page/
  template.html          Codebook ablation page: prompts, codebook text, in-browser scoring
  build_page.py          Fill the template with labelled excerpts -> index.html
analysis/
  common.py              Shared loaders and label lists for the ablation analysis
  agreement.py           Two-expert agreement (percent agreement, Cohen's kappa)
  results_workbook.py    Excel workbook of ablation accuracy by codebook version
  confusion_matrices.py  Tier 1 and Tier 2 confusion matrices
data/                    Local inputs (not committed; see data/README.md)
```

## Setup

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

Scripts that call an LLM use [OpenRouter](https://openrouter.ai). Set your key before running them:

```bash
export OPENROUTER_API_KEY="sk-or-..."
```

`inductive_taxonomy.py` also accepts `JEV_API_KEY`.

## Pipeline

The steps below run roughly in project order. Each script's docstring has its full options.

### 1. Download the corpus

```bash
python download.py
```

Queries LOCUS-v1 on Hugging Face with DuckDB and writes every substantive section (`is_substantive = TRUE`) with its metadata to `locus_substantive.parquet`. This takes a while and the file is large; keep it out of git.

### 2. Draft the taxonomy

```bash
python inductive_taxonomy.py
```

1. Samples 300 sections per LOCUS topic from `locus_substantive.parquet`.
2. Asks `gpt-4o-mini` to tag each section with 1–3 concrete regulatory sub-topics, and saves the tags to `raw_extracted_micro_topics.csv`. If that file exists, the script reuses it to save API credits.
3. Gives the 250 most frequent tags to `gpt-4o`, which groups them into Core Housing, Housing-Adjacent and Not Housing categories with a rationale for each, and writes `extracted_locus_taxonomy.md`.

The output is a starting draft; the taxonomy in the codebook was revised by hand from it.

### 3. Draw a labelling sample

```bash
cd labeling
python export_sample.py                     # reads straight from Hugging Face
python export_sample.py ../locus_substantive.parquet   # or from the local file
```

Writes `labeling_sample.csv`: about 120 random sections spread across LOCUS topics, plus up to 8 sections for each rare housing topic the random draw would miss (rent control, eviction, tenant protection, short-term rentals, ADUs, inclusionary housing, occupancy limits, mobile homes, rental registration, encampments). The `sample_source` column records which rule picked each row. The seed is fixed, so reruns give the same sample.

### 4. Label

**Human labellers** fill in a copy of the sample in an Excel sheet named `Labels`, following the codebook.

**LLM labels:**

```bash
python label_with_llm.py --limit 10        # try a few rows first
python label_with_llm.py                   # all rows (default model openai/gpt-4o-mini)
python label_with_llm.py --model openai/gpt-4o
```

Writes `llm_labels.csv` with a Tier 1 label, a short topic, a confidence rating and a one-sentence reason per row. Rows already in the output are skipped, so an interrupted run can be restarted. Long sections are trimmed to the opening plus the passage around the first residential term.

### 5. Combine and score the labels

```bash
python combine_labels.py arshad=arshad.xlsx amanda=amanda.xlsx sam=sam.xlsx --llm llm_labels.csv
python merge_labels.py --merged combined_labels.csv --label-cols arshad amanda sam
python merge_labels.py --merged combined_labels.csv --label-cols arshad amanda sam llm --out results_with_llm
```

`combine_labels.py` joins each sheet's `item` and `label` columns onto the sample. `merge_labels.py` then writes to `results/`:

| File | Contents |
|---|---|
| `merged.csv` | Each labeller's label, the majority label and the matching keywords per row |
| `disagreements.csv` | Rows where labellers differ, for the edge-case log |
| `keyword_precision.csv` | For each keyword: labelled hits, share that are Core, share that are Core or Adjacent, and a keep / tighten / drop recommendation |
| `report.md` | Fleiss' kappa (three-way, housing vs not, Core vs rest), pairwise agreement, label distribution, common disagreements, keyword precision and a recall check on random rows |

Run it with the LLM column included to see how the model agrees with the human labellers.

For Round 2 sheets keyed by `row_id`, use `--key round2/round2_key.csv --sheets ...` instead of `--merged`.

### 6. Keyword rules

`labeling/keywords.py` defines the keyword filters for pulling candidate housing sections out of LOCUS. Each keyword is a regex with optional `requires` (must also appear) and `excludes` (drop if inside this phrase) patterns.

- **v0** is the Round 1 style list.
- **v1** replaces the bare `permit*` stem, which mostly matched "shall be permitted" and parade, sign or liquor permits, with phrases naming housing-related permits (building, occupancy, rental, residential) and a "permitted residential use" rule for zoning tables.

```bash
python keywords.py     # prints which keywords fire on a few test sentences
```

### 7. Codebook ablation

Tests which parts of the codebook help a model reproduce the experts' agreed (AGREE) labels, by removing one part at a time.

| Version | What is removed |
|---|---|
| Full codebook | Nothing (baseline) |
| No Tier 1 definitions | The three Tier 1 definitions |
| No Examples column | The Examples column in the Tier 2 table |
| No decision instructions | The instructions under both tables |
| Labels only | Definitions, examples and instructions |

```bash
python analysis/agreement.py data/expert_labels.tsv
python ablation_page/build_page.py data/expert_labels.tsv --out ablation_page/index.html
```

Open `ablation_page/index.html`, paste each batch prompt into a new chat with the model (memory off, same model throughout), and paste the replies back. The page scores them in the browser. Then copy the results table to `data/ablation_results.tsv` and run:

```bash
python analysis/results_workbook.py data/expert_labels.tsv data/ablation_results.tsv --out outputs/Locus_ablation_results.xlsx
python analysis/confusion_matrices.py data/expert_labels.tsv data/ablation_results.tsv --out-dir outputs
```

Tier 2 counts as correct only when Tier 1 is also correct. Input formats are in `data/README.md`.

**Round 1 findings** (49 excerpts, one run per version): Tier 1 accuracy was 84–88% across versions and Tier 2 65–76%, against first-pass expert agreement of 78% and 54%. Removing the Examples column gave the lowest Tier 2 scores; removing the Tier 1 definitions or the decision instructions made no measurable difference. Ten excerpts were wrong in every version, pointing to codebook ambiguity rather than prompt wording.

## Notes and limitations

- **Two label formats.** `combine_labels.py` and `merge_labels.py --merged` expect sheets keyed by `item` with a `label` column; `merge_labels.py --key/--sheets` expects `row_id` and `category`. Use the one that matches your sheets.
- **`label_with_llm.py` has its own prompt.** Its Core / Adjacent / Not definitions are an earlier version and it labels Tier 1 only. Update `RULES` to the current codebook before comparing it with human labels.
- **The ablation page holds the Round 1 codebook.** To test a revised codebook, update the `T1`, `T2`, `INSTR1` and `INSTR2` constants in `ablation_page/template.html` and the label lists in `analysis/common.py`.
- **The v0 keyword list is a reconstruction**, not the exact Round 1 list (see the note in `keywords.py`).
- **Small samples.** Round 1 used 49–50 excerpts; each is worth about 2 percentage points, so gaps under roughly 10 points are within chance. No Round 1 excerpt was labelled Residential Development Standards.
- **Keep the test set separate.** If codebook examples are drawn from scored excerpts, leave those excerpts out of scoring.
