#!/usr/bin/env python3
"""Verify the generator and the actual Cardoryx exact-price valuation path."""
import json
from pathlib import Path
import subprocess
import unittest

from build_exact_cardmarket_prices import build

ROOT = Path(__file__).resolve().parents[1]
PID = 909374


class OfficialIndexTests(unittest.TestCase):
    def setUp(self):
        self.catalog = {"products": [
            {"idProduct": 111, "idCategory": 51, "idExpansion": 6767, "idMetacard": 468476},
            {"idProduct": PID, "idCategory": 51, "idExpansion": 6767, "idMetacard": 468476},
        ]}
        self.guide = {"createdAt": "2026-12-15T02:42:20+0100", "priceGuides": [
            {"idProduct": 111, "idCategory": 51, "trend": 77},
            {"idProduct": PID, "idCategory": 51, "trend": 1.26, "trend-holo": 88, "avg7": 1.58},
        ]}

    def test_exact_row_and_timestamp(self):
        row = build(self.catalog, self.guide)["byProduct"][str(PID)]
        self.assertEqual(row["trend"], 1.26)
        self.assertEqual(row["verified"], "2026-12-15")
        self.assertEqual(row["guideAt"], "2026-12-15T01:42:20+00:00")
        self.assertNotIn("trend-holo", row)

    def test_absence_or_duplicate_stops_update(self):
        for other in ([], self.guide["priceGuides"] * 2):
            with self.subTest(other=other), self.assertRaises(ValueError):
                build(self.catalog, {**self.guide, "priceGuides": other})

    def test_wrong_identity_stops_update(self):
        self.catalog["products"][1]["idExpansion"] = 6768
        with self.assertRaises(ValueError):
            build(self.catalog, self.guide)

    def test_ignores_holo_fields_and_invalid_numbers(self):
        self.guide["priceGuides"][1].update(trend=0, avg7=True, low="0.10")
        with self.assertRaises(ValueError):
            build(self.catalog, self.guide)

    def test_historical_date_not_build_time(self):
        self.guide["createdAt"] = "2026-12-15T00:01:00+0100"
        self.assertEqual(build(self.catalog, self.guide)["byProduct"][str(PID)]["verified"], "2026-12-15")


class RuntimeTests(unittest.TestCase):
    def test_production_valuation(self):
        html = (ROOT / "index.html").read_text()
        runtime = html[html.index("const CARDORYX_EXACT_PRICE_URL="):
                       html.index("\nfunction verifiedStampPrice(")]
        identity = html[html.index("function is30thEevee116CosmosEligible("):
                        html.index("\nfunction isMee30CelebrationEnergy(")]
        value = html[html.index("function cardPriceInfo("):
                     html.index("\n}", html.index("function cardPriceInfo(")) + 2]
        data = json.loads((ROOT / "data/cardmarket_exact_prices.json").read_text())
        js = r"""
const assert=require('node:assert/strict');
const canonicalStamp=v=>v,canonicalVariant=v=>v,normalizedPlaySeries=()=>'';
const normText=v=>v.toLowerCase();
const verifiedStampPrice=(...args)=>verified30thEevee116CosmosCardmarketPrice(...args);
const verified30thAnniversaryCardmarketPrice=(c,v)=>v==='Holo'?{value:0.91,productId:111}:null;
""" + runtime + identity + value + "\nconst index=" + json.dumps(data) + ";" + r"""
const c={id:'30th-116',set:{id:'30th'},localId:'116',name:'Eevee',
  variant:'Cosmos Holo',stamp:'30° Anniversario'};
assert.equal(cardPriceInfo(c).exact,true);
assert.equal(cardPriceInfo({...c,variant:'Holo'}).value,0.91);
assert.equal(cardPriceInfo({...c,id:'30th-115'}).value,null);
assert.equal(cardPriceInfo({...c,stamp:'Pokémon Day'}).value,null);
assert.equal(verified30thEevee116CosmosCardmarketPrice({...c,set:{id:'30th-c'}},c.variant,c.stamp),null);
const future={productId:909374,verified:'2026-12-16',guideAt:'2026-12-16T03:01:00Z',trend:3.33};
const fixture=row=>({schema:1,byProduct:{909374:row}});
assert.ok(exactEeveeCosmosGuidePrice(index));
assert.equal(exactEeveeCosmosGuidePrice(fixture({...future,productId:123})),null);
assert.equal(exactEeveeCosmosGuidePrice(fixture({...future,trend:'4'})),null);
assert.equal(exactEeveeCosmosGuidePrice(fixture({...future,guideAt:'2026-11-21T05:00:00Z'})),null);
cardoryxEeveeCosmosPrice=exactEeveeCosmosGuidePrice(fixture(future));
assert.equal(cardPriceInfo(c).value,3.33);
assert.equal(cardPriceInfo(c).updated,'2026-12-16');
assert.equal(cardPriceInfo({...c,variant:'Holo'}).value,0.91);
"""
        subprocess.run(["node", "-e", js], check=True)


if __name__ == "__main__":
    unittest.main()
