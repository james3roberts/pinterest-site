"""Conservative same-category near-duplicate matching for research topics."""
from __future__ import annotations

import re

# Words that describe shopping intent or editorial framing rather than the
# product idea itself. Removing these lets "best backpack" match "backpacks".
GENERIC_WORDS = {
    "a", "an", "and", "are", "best", "buy", "buying", "cheap", "compare",
    "comparison", "deal", "deals", "for", "guide", "ideas", "in", "of",
    "on", "option", "options", "review", "reviews", "the", "to", "top",
    "under", "vs", "what", "which", "with", "worth",
}

def _tokens(value: str) -> set[str]:
    words = re.findall(r"[a-z0-9]+", str(value or "").casefold())
    normalized = set()
    for word in words:
        if word in GENERIC_WORDS or len(word) < 2:
            continue
        # Small deterministic plural normalization; intentionally not a
        # general stemmer, to avoid collapsing unrelated words.
        if word.endswith("ies") and len(word) > 4:
            word = word[:-3] + "y"
        elif word.endswith("s") and not word.endswith(("ss", "us")) and len(word) > 3:
            word = word[:-1]
        normalized.add(word)
    return normalized


def topic_similarity(left: str, right: str) -> float:
    """Return token Jaccard similarity after removing editorial filler."""
    a, b = _tokens(left), _tokens(right)
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def find_duplicate_opportunity(
    title: str,
    opportunities: list[dict],
    threshold: float = 0.72,
) -> dict | None:
    """Find the strongest same-category candidate, requiring shared product words.

    The caller must already scope candidates to the same niche. A shared
    meaningful token is mandatory; generic buying-guide phrasing alone cannot
    merge records. A threshold above 0.7 favors precision over recall.
    """
    incoming = _tokens(title)
    if not incoming:
        return None
    best = None
    best_score = threshold
    for opportunity in opportunities:
        existing_title = str(opportunity.get("opportunity_title") or "")
        existing = _tokens(existing_title)
        shared = incoming & existing
        if not shared:
            continue
        score = len(shared) / len(incoming | existing)
        if score >= best_score:
            best = opportunity
            best_score = score
    return best
