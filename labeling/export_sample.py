"""
Export a labeling sample from LOCUS-v1 to labeling_sample.csv.

  * 120 random substantive chunks, spread across LOCUS topics
  * up to 8 chunks for each rare housing topic the random sample misses
    (rent control, eviction, short-term rentals, ADUs, ...)

Usage:  python3 export_sample.py            (reads straight from Hugging Face)
        python3 export_sample.py local.parquet
"""

import sys

import duckdb

SRC = sys.argv[1] if len(sys.argv) > 1 else "hf://datasets/LocalLaws/LOCUS-v1/**/*.parquet"
RANDOM_N = 120
PER_RARE = 8
RARE = {
    "rent control": r"rent (control|stabiliz)|rent increase",
    "eviction": r"\bevict",
    "tenant protection": r"tenant protection|just cause|relocation (assistance|payment)",
    "short-term rental": r"short[- ]term rental|vacation rental",
    "ADU": r"accessory dwelling",
    "inclusionary": r"inclusionary|affordable housing",
    "occupancy limit": r"maximum occupancy|occupancy limit|unrelated (persons|individuals)",
    "mobile home": r"mobile home|manufactured home",
    "rental registration": r"rental (registration|inspection|licen)",
    "homeless encampment": r"encampment|camping",
}
COLS = "header, content, topic, function, state, city, county"

con = duckdb.connect()
print("Reading LOCUS (a few minutes the first time)...")
con.execute(f"CREATE TABLE subs AS SELECT {COLS} FROM read_parquet('{SRC}') WHERE is_substantive")
print(f"{con.execute('SELECT count(*) FROM subs').fetchone()[0]:,} substantive chunks")

con.execute("SELECT setseed(0.42)")
n_topics = con.execute("SELECT count(DISTINCT coalesce(topic,'')) FROM subs").fetchone()[0]
parts = [con.execute(f"""
    SELECT {COLS}, 'random' AS sample_source FROM (
      SELECT *, row_number() OVER (PARTITION BY topic ORDER BY random()) AS r FROM subs) t
    WHERE r <= {max(1, RANDOM_N // n_topics)}
""").df()]

for name, pat in RARE.items():
    df = con.execute(f"""
        SELECT {COLS}, ? AS sample_source FROM subs
        WHERE regexp_matches(coalesce(header,'') || ' ' || coalesce(content,''), ?, 'i')
        ORDER BY random() LIMIT {PER_RARE}
    """, [f"keyword: {name}", pat]).df()
    print(f"  {name:20s} {len(df)} rows")
    parts.append(df)

import pandas as pd

out = pd.concat(parts, ignore_index=True).drop_duplicates(["header", "content"])
out = out.sample(frac=1, random_state=7).reset_index(drop=True)
out.insert(0, "item", range(1, len(out) + 1))
out.to_csv("labeling_sample.csv", index=False)
print(f"Wrote {len(out)} rows to labeling_sample.csv")
