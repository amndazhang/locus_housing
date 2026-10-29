"""
Keyword definitions for pulling candidate housing ordinances out of LOCUS.

Each keyword has:
  name      short id used in sheets and reports
  pattern   regex searched in header + content (case-insensitive)
  requires  optional regex that must ALSO appear in the same chunk
  excludes  optional regex; if it matches, the hit is dropped
  version   "v0" = the Round 1 style keyword, "v1" = the revised one

PLACEHOLDER: the v0 list below is rebuilt from the taxonomy, not the exact
list used in Round 1. Replace KEYWORDS_V0 with the real Round 1 list so
precision numbers line up with the labels.

The main change in v1 is `permit*`. A bare `permit*` stem matches
"permitted", "permits", "permitting", which in legal text is mostly the
modal "shall be permitted" or business/parade/sign/alcohol permits.
v1 splits it into phrases that name a housing-related permit, plus a
"permitted residential use" phrase for zoning tables.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

FLAGS = re.IGNORECASE

# Words that tie a chunk to residential life. Used as a co-occurrence check.
RESIDENTIAL_CONTEXT = (
    r"\b(dwelling|residen(ce|ces|tial)|housing|tenan(t|ts|cy)|landlord|"
    r"apartment|rental unit|home ?owner|single[- ]family|multi[- ]?family|"
    r"duplex|accessory dwelling|mobile home|manufactured home)\b"
)

@dataclass(frozen=True)
class Keyword:
    name: str
    pattern: str
    version: str
    requires: str | None = None
    excludes: str | None = None
    note: str = ""
    _rx: re.Pattern = field(init=False, repr=False, compare=False)
    _req: re.Pattern | None = field(init=False, repr=False, compare=False)
    _exc: re.Pattern | None = field(init=False, repr=False, compare=False)

    def __post_init__(self):
        object.__setattr__(self, "_rx", re.compile(self.pattern, FLAGS))
        object.__setattr__(self, "_req", re.compile(self.requires, FLAGS) if self.requires else None)
        object.__setattr__(self, "_exc", re.compile(self.excludes, FLAGS) if self.excludes else None)

    def matches(self, text: str) -> bool:
        if not text or not self._rx.search(text):
            return False
        if self._req is not None and not self._req.search(text):
            return False
        if self._exc is not None and self._exc.search(text):
            # Drop only when every keyword hit sits inside an excluded phrase.
            keep = [m for m in self._rx.finditer(text)
                    if not any(e.start() <= m.start() < e.end() for e in self._exc.finditer(text))]
            return bool(keep)
        return True


# ---------------------------------------------------------------- v0 (Round 1 style)
KEYWORDS_V0: list[Keyword] = [
    Keyword("permit*", r"\bpermit\w*", "v0", note="bare stem; very noisy"),
    Keyword("dwelling", r"\bdwellings?\b", "v0"),
    Keyword("residential", r"\bresidential\b", "v0"),
    Keyword("housing", r"\bhousing\b", "v0"),
    Keyword("tenant", r"\btenan(t|ts|cy)\b", "v0"),
    Keyword("landlord", r"\blandlords?\b", "v0"),
    Keyword("rent*", r"\brent(al|als|ed|er|ers|s)?\b", "v0"),
    Keyword("eviction", r"\bevict(ion|ions|ed)?\b", "v0"),
    Keyword("zoning", r"\bzon(ing|ed|e|es)\b", "v0"),
    Keyword("setback", r"\bset[- ]?backs?\b", "v0"),
    Keyword("lot area", r"\blot (area|size|width)\b", "v0"),
    Keyword("subdivision", r"\bsubdivisions?\b", "v0"),
    Keyword("building code", r"\bbuilding codes?\b", "v0"),
    Keyword("occupancy", r"\boccupan(cy|cies|t|ts)\b", "v0"),
    Keyword("unsafe building", r"\b(unsafe|dangerous) (buildings?|structures?)\b", "v0"),
    Keyword("mobile home", r"\b(mobile|manufactured) homes?\b", "v0"),
]

# ---------------------------------------------------------------- v1 (revised)
_PERMIT_PHRASES = [
    Keyword("permit:building", r"\bbuilding permits?\b", "v1",
            note="building permit; adjacent unless residential context"),
    Keyword("permit:residential", r"\b(residential|dwelling|housing|home)\W+(\w+\W+){0,2}permits?\b", "v1",
            note="permit named with a housing noun within 3 words"),
    Keyword("permit:occupancy", r"\b(certificates? of occupancy|occupancy permits?)\b", "v1"),
    Keyword("permit:rental", r"\b(rental|short[- ]term rental|rental housing|rental unit)\W+(\w+\W+){0,2}(permits?|licen[cs]es?|registration)\b", "v1"),
    Keyword("permit:demolition", r"\bdemolition permits?\b", "v1", requires=RESIDENTIAL_CONTEXT),
    Keyword("permit:conditional-use", r"\b(conditional|special) use permits?\b", "v1", requires=RESIDENTIAL_CONTEXT),
    Keyword("permitted residential use", r"\bpermitted (principal |accessory )?(residential )?uses?\b", "v1",
            requires=RESIDENTIAL_CONTEXT, note="zoning use tables; replaces the modal 'permitted'"),
]

KEYWORDS_V1: list[Keyword] = _PERMIT_PHRASES + [
    # Unchanged from v0 until Round 2 precision says otherwise.
    *(k.__class__(k.name, k.pattern, "v1", k.requires, k.excludes, k.note)
      for k in KEYWORDS_V0 if k.name != "permit*"),
]


def match_keywords(text: str, keywords: list[Keyword]) -> list[str]:
    """Return the names of every keyword that hits this text."""
    return [k.name for k in keywords if k.matches(text)]


def chunk_text(header: str | None, content: str | None) -> str:
    return f"{header or ''}\n{content or ''}"


if __name__ == "__main__":
    tests = [
        "No building permit shall be issued for any dwelling unless...",
        "Accessory uses shall be permitted in all districts.",
        "A parade permit shall be obtained from the chief of police.",
        "Permitted uses in the R-1 single-family residential district are:",
        "Short-term rental permits shall be renewed annually.",
        "No certificate of occupancy shall issue until...",
        "A liquor permit holder shall not sell to minors.",
    ]
    for t in tests:
        print(f"{t[:60]:60s} v0={match_keywords(t, KEYWORDS_V0)}  v1={match_keywords(t, KEYWORDS_V1)}")
