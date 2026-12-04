# Data (not committed)

Put the two input files here. `.gitignore` keeps everything in this folder except this README out of the repo, since the files contain expert labels and model outputs.

## `expert_labels.tsv`

Tab-separated, one row per excerpt, with a header row. Columns in order:

| # | Column | Example |
|---|---|---|
| 0 | Excerpt ID | `7` |
| 1 | Heading | `### 10.100.080 Notice of tenant rights.` |
| 2 | Excerpt text | full text, may contain newlines if quoted |
| 3 | Expert A Tier 1 | `Core housing` |
| 4 | Expert A Tier 2 | `Occupants and Tenants [Core]` |
| 5 | Notes | free text |
| 6 | Expert B Tier 1 | `Core housing` |
| 7 | Expert B Tier 2 | `Occupants and Tenants [Core]` |
| 8 | AGREE Tier 1 | `Core housing` |
| 9 | AGREE Tier 2 | `Occupants and Tenants [Core]` |

Tags in square brackets (`[Core]`, `[Adjacent]`, `[Not]`) are stripped when loading. Both `Housing-adjacent` and `Adjacent Housing` are accepted.

## `ablation_results.tsv`

The per-excerpt table produced by the ablation page's **Copy results as a table** button. The scripts read rows of the form:

```
Version <TAB> Run <TAB> Excerpt <TAB> Model Tier 1 | Tier 2 <TAB> ...
```

The summary block at the top of the copied text is ignored.
