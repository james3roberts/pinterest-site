"""Free query-discovery sources for JRC Market Hunter.

Google Trends captures current spikes. Google autocomplete can expose longer,
product-oriented query formulations, but suggestions are NOT search-volume data
or proof of purchase intent. Keep this source labelled accordingly.
"""
from __future__ import annotations

import json
import urllib.parse
import urllib.request


# A deliberately broad seed set. These are discovery prompts, not findings.
SEED_QUERIES = (
    "best walking shoes",
    "best dog beds",
    "best kitchen appliances",
    "best skincare products",
    "best winter gloves",
    "best cordless tools",
    "best home organization products",
    "best gaming accessories",
    "best travel luggage",
    "best gifts for women",
    "best gifts for men",
    "best garden tools",
)


def parse_google_suggest(payload: object, seed: str) -> list[str]:
    """Extract unique suggestion strings from Google's Firefox-style JSON."""
    if not isinstance(payload, list) or len(payload) < 2 or not isinstance(payload[1], list):
        return []
    suggestions = []
    seen = {seed.casefold()}
    for value in payload[1]:
        if not isinstance(value, str):
            continue
        title = " ".join(value.split()).strip()
        key = title.casefold()
        if title and key not in seen:
            seen.add(key)
            suggestions.append(title)
    return suggestions


def collect_google_suggestions(seeds: tuple[str, ...] = SEED_QUERIES) -> list[dict]:
    """Collect autocomplete expansions; failures are isolated per seed."""
    results: list[dict] = []
    for seed in seeds:
        params = urllib.parse.urlencode({
            "client": "firefox",
            "q": seed,
            "hl": "en",
            "gl": "us",
        })
        endpoint = "https://suggestqueries.google.com/complete/search?" + params
        request = urllib.request.Request(
            endpoint,
            headers={"User-Agent": "Mozilla/5.0 (compatible; JRC-Market-Hunter/0.1)"},
        )
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                payload = json.loads(response.read().decode("utf-8"))
            for suggestion in parse_google_suggest(payload, seed):
                results.append({
                    "title": suggestion,
                    "url": "https://www.google.com/search?" + urllib.parse.urlencode({"q": suggestion}),
                    "summary": (
                        f'Google autocomplete suggestion expanded from seed "{seed}". '
                        "This is a query-discovery clue, not search volume or proof of buying."
                    ),
                    "source": "Google Autocomplete Suggestions",
                    "metadata": {
                        "discovery_type": "autocomplete_expansion",
                        "seed_query": seed,
                        "evidence_limit": "suggestion_only_no_volume_or_purchase_confirmation",
                    },
                })
        except Exception:
            # One unavailable seed must not cancel the whole market scan.
            continue
    return results
