"""
Label LOCUS chunks as Core housing / Housing-adjacent / Not housing with an LLM.

Input:  labeling_sample.csv   (from export_sample.py; needs item, header, content)
Output: llm_labels.csv        (item, llm_label, category, confidence, reason)

Uses OpenRouter, like inductive_taxonomy.py. Set your key first:
    export OPENROUTER_API_KEY="sk-or-..."
Run:
    python3 label_with_llm.py                      # all rows
    python3 label_with_llm.py --limit 10           # try 10 rows first
    python3 label_with_llm.py --model openai/gpt-4o

Rows already in llm_labels.csv are skipped, so a crashed run can be restarted.
"""

import argparse
import asyncio
import json
import os

import pandas as pd
from openai import AsyncOpenAI

LABELS = ["Core housing", "Housing-adjacent", "Not housing"]
MAX_CHARS = 6000  # long chunks: first part + passages around residential words

RULES = """You are labeling sections of US local law (city and county codes).
Give each section exactly one label:

Core housing: the section's main purpose is to govern residential property or the
people who live in, own, or manage it. This covers where housing can exist
(residential zoning, density, lot size, ADUs), who can occupy it and on what terms
(leases, rent, eviction, occupancy limits, fair housing), owners' and landlords'
duties (rental registration, inspections, condo conversion), and the physical
standards homes must meet (housing and property maintenance codes, habitability,
mobile home park standards). Short-term rentals of dwellings and affordable housing
programs are Core.

Housing-adjacent: the main purpose is another policy area (parking, noise,
nuisance, utilities, floodplain, general building code, taxation), but the section
contains provisions that apply specifically to residential property or residents.
Only those residential-specific provisions make it Adjacent.

Not housing: everything else, including rules that apply to all property or all
people with nothing specific to homes or residents (business licensing, traffic,
government operations, general penalties, parks).

Notes:
- Judge the text itself, not the chapter title.
- A word like "permit", "rent" or "evict" does not make a section housing by itself
  (e.g. "parade permit", "evict a utility from the right-of-way").
- If a section mixes several topics, label it by its most housing-related part
  and say so in the reason.

Reply with JSON only:
{"label": "<Core housing | Housing-adjacent | Not housing>",
 "category": "<short topic, e.g. Occupants and tenants, Zoning and land use, The building, Short-term rentals, Business licensing, Transportation>",
 "confidence": "<high | medium | low>",
 "reason": "<one sentence>"}"""

RES_WORDS = ("dwelling", "residen", "housing", "tenant", "landlord", "apartment",
             "rental", "evict", "occupan", "mobile home", "manufactured home")


def trim(text: str) -> str:
    """Keep the start of long chunks plus a window around the first residential
    word further in, so a housing section buried in the middle isn't lost."""
    text = " ".join(str(text or "").split())
    if len(text) <= MAX_CHARS:
        return text
    head = text[: MAX_CHARS // 2]
    low = text.lower()
    hits = [i for w in RES_WORDS if (i := low.find(w, MAX_CHARS // 2)) != -1]
    if not hits:
        return head + " [...truncated]"
    i = min(hits)
    return head + " [...] " + text[max(0, i - 1000): i + 1500] + " [...truncated]"


async def label_one(client, sem, model, row) -> dict:
    async with sem:
        for attempt in range(3):
            try:
                r = await client.chat.completions.create(
                    model=model,
                    temperature=0.0,
                    response_format={"type": "json_object"},
                    messages=[
                        {"role": "system", "content": RULES},
                        {"role": "user", "content": f"Header: {row['header']}\n\nText: {trim(row['content'])}"},
                    ],
                )
                out = json.loads(r.choices[0].message.content)
                if out.get("label") not in LABELS:
                    raise ValueError(f"bad label {out.get('label')!r}")
                return {"item": row["item"], "llm_label": out["label"],
                        "category": out.get("category", ""),
                        "confidence": out.get("confidence", ""),
                        "reason": out.get("reason", "")}
            except Exception as e:
                if attempt == 2:
                    print(f"  item {row['item']}: failed ({type(e).__name__}: {e})")
                    return {"item": row["item"], "llm_label": "ERROR", "category": "",
                            "confidence": "", "reason": str(e)[:200]}
                await asyncio.sleep(2 * (attempt + 1))


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default="labeling_sample.csv")
    ap.add_argument("--output", default="llm_labels.csv")
    ap.add_argument("--model", default="openai/gpt-4o-mini")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--concurrency", type=int, default=10)
    a = ap.parse_args()

    key = os.getenv("OPENROUTER_API_KEY") or os.getenv("JEV_API_KEY")
    if not key:
        raise SystemExit("Set OPENROUTER_API_KEY first (export OPENROUTER_API_KEY=...)")
    client = AsyncOpenAI(base_url="https://openrouter.ai/api/v1", api_key=key,
                         default_headers={"X-Title": "LOCUS Housing Labeling"})

    df = pd.read_csv(a.input)
    done = pd.read_csv(a.output) if os.path.exists(a.output) else pd.DataFrame(columns=["item"])
    done = done[done.get("llm_label", pd.Series(dtype=str)) != "ERROR"] if len(done) else done
    todo = df[~df["item"].isin(done["item"])]
    if a.limit:
        todo = todo.head(a.limit)
    print(f"Labeling {len(todo)} rows with {a.model} ({len(done)} already done)...")

    sem = asyncio.Semaphore(a.concurrency)
    results = await asyncio.gather(*(label_one(client, sem, a.model, r) for _, r in todo.iterrows()))

    out = pd.concat([done, pd.DataFrame(results)], ignore_index=True).sort_values("item")
    out.to_csv(a.output, index=False)
    print(f"Wrote {a.output}")
    print(out["llm_label"].value_counts().to_string())


if __name__ == "__main__":
    asyncio.run(main())
