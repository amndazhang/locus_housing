"""Shared loaders and label lists for the Locus housing ablation scripts."""
import csv
import re

csv.field_size_limit(10**9)

VERSIONS = [
    "Full codebook",
    "No Tier 1 definitions",
    "No Examples column",
    "No decision instructions",
    "Labels only",
]

TIER1 = ["Core Housing", "Housing-Adjacent", "Not Housing"]
TIER1_FROM_KEY = {"core housing": "Core Housing", "housing-adjacent": "Housing-Adjacent",
                  "adjacent housing": "Housing-Adjacent", "not housing": "Not Housing"}

TIER2 = [
    "Occupants and Tenants",
    "Residential Building Code & Habitability",
    "Residential Development Standards",
    "Land Use & Zoning",
    "Environment & Landscaping",
    "Property Maintenance & Nuisance",
    "Public Right-of-Way",
    "Business",
    "Parks and Public Spaces",
    "Utilities & Environmental Health",
    "Government Administration, Public Safety & Enforcement",
]

# Excerpts whose agreed label matched neither expert's first answer
DISPUTED = {"19", "24", "34", "45"}


def strip_tag(label):
    """'Business [Not]' -> 'Business'."""
    return re.sub(r"\s*\[[^\]]*\]", "", label).strip()


def tier1(label):
    return TIER1_FROM_KEY.get(label.strip().lower(), label.strip())


def load_labels(path):
    """Read the expert label file (tab-separated).

    Columns: id, header, content, AMANDA tier-1, AMANDA tier-2, notes,
    ARSHAD tier-1, ARSHAD tier-2, AGREE tier-1, AGREE tier-2.
    Returns {id: dict}.
    """
    rows = list(csv.reader(open(path, encoding="utf-8"), delimiter="\t"))
    out = {}
    for r in rows[1:]:
        if not r or not r[0].strip().isdigit():
            continue
        out[r[0]] = {
            "id": r[0],
            "header": re.sub(r"^#+\s*", "", r[1]).strip(),
            "content": r[2].strip(),
            "a1": tier1(r[3]), "a2": strip_tag(r[4]), "notes": r[5],
            "b1": tier1(r[6]), "b2": strip_tag(r[7]),
            "g1": tier1(r[8]), "g2": strip_tag(r[9]),
        }
    return out


def load_results(path):
    """Read the per-excerpt results copied out of the ablation page.

    Expected tab-separated rows: Version, Run, Excerpt, 'Tier 1 | Tier 2', ...
    Returns {(version, run): {excerpt_id: (tier1, tier2)}}.
    """
    out = {}
    for line in open(path, encoding="utf-8").read().splitlines():
        p = line.split("\t")
        if len(p) >= 4 and p[2].strip().isdigit() and " | " in p[3]:
            t1, t2 = p[3].split(" | ", 1)
            out.setdefault((p[0], p[1]), {})[p[2]] = (tier1(t1), t2.strip())
    return out
