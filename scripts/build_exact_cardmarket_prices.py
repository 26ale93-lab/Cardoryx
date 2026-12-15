#!/usr/bin/env python3
"""Build a small, strictly matched Cardmarket price index. No HTML scraping."""
import argparse
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import tempfile

from build_play_index import URLS, get

EEVEE_ID = 909374
EXPANSION_ID = 6767
METACARD_ID = 468476
CATEGORY_ID = 51
METRICS = ("trend", "avg", "avg1", "avg7", "avg30", "low")
OUTPUT = Path(__file__).resolve().parents[1] / "data/cardmarket_exact_prices.json"


def one_by_id(rows):
    matches = [row for row in rows if row.get("idProduct") == EEVEE_ID]
    if len(matches) != 1:
        raise ValueError(f"Expected exactly one row for Cardmarket product {EEVEE_ID}")
    return matches[0]


def build(catalog, guide):
    product = one_by_id(catalog["products"])
    if (product.get("idExpansion"), product.get("idMetacard"), product.get("idCategory")) != (
        EXPANSION_ID, METACARD_ID, CATEGORY_ID
    ):
        raise ValueError("Unexpected identity for the Eevee Cosmos Holo product")

    row = one_by_id(guide["priceGuides"])
    if row.get("idCategory") != CATEGORY_ID:
        raise ValueError("Unexpected price category")
    raw_time = guide["createdAt"]
    source_time = datetime.fromisoformat(raw_time.replace("Z", "+00:00"))
    if source_time.tzinfo is None:
        raise ValueError("Price guide timestamp requires a timezone")
    prices = {}
    for key in METRICS:
        val = row.get(key)
        if isinstance(val, (float, int)) and not isinstance(val, bool) and math.isfinite(val) and val > 0:
            prices[key] = val
    # This dedicated variant uses the standard fields of its own product row,
    # never the generic holo fields and never the normal Holo's product.
    if not any(k in prices for k in ("trend", "avg7", "avg30", "low")):
        raise ValueError("Cardmarket did not publish an exact usable price")
    return {"schema": 1, "byProduct": {str(EEVEE_ID): {
        "productId": EEVEE_ID,
        "verified": source_time.date().isoformat(),
        "guideAt": source_time.astimezone(timezone.utc).isoformat(timespec="seconds"),
        **prices
    }}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path)
    parser.add_argument("--guide", type=Path)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    catalog = json.loads(args.catalog.read_text()) if args.catalog else get(URLS["singles"])
    guide = json.loads(args.guide.read_text()) if args.guide else get(URLS["prices"])
    result = build(catalog, guide)
    output = args.output
    if output.exists():
        previous = json.loads(output.read_text())["byProduct"][str(EEVEE_ID)]["guideAt"]
        if result["byProduct"][str(EEVEE_ID)]["guideAt"] < previous:
            raise ValueError("Refusing to overwrite the index with an older price guide")
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=output.parent, delete=False) as tmp:
        tmp.write(json.dumps(result, indent=2) + "\n")
    Path(tmp.name).replace(output)
    print(json.dumps(result["byProduct"]))


if __name__ == "__main__":
    main()
