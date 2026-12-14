import sys, unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from stellar_pulse.horizon import AccountSnapshot
from stellar_pulse.scoring import analyse
from stellar_pulse.strkey import is_valid_account_id

DEMO = "GBGYPUEAKHQVIHHVHEKYGNA76LDNS2DWE2LGUXUTPQVUEQXY57ZD5ZWO"
NOW = datetime(2026, 12, 14, tzinfo=timezone.utc)

def snap(xlm="100", subentries=1, trustlines=(), txs=(), signers=1, home=None, age_days=400):
    balances = [{"asset_type": "native", "balance": xlm}] + list(trustlines)
    earliest = {"created_at": (NOW - timedelta(days=age_days)).isoformat().replace("+00:00", "Z")}
    return AccountSnapshot(
        account={"id": DEMO, "balances": balances, "subentry_count": subentries,
                 "signers": [{"key": DEMO}] * signers, "home_domain": home, "data": {}},
        transactions=list(txs), payments=[], earliest_transaction=earliest)

def tx(days_ago, ok=True):
    return {"created_at": (NOW - timedelta(days=days_ago)).isoformat().replace("+00:00", "Z"),
            "successful": ok}

class StrKey(unittest.TestCase):
    def test_valid(self): self.assertTrue(is_valid_account_id(DEMO))
    def test_bad_checksum(self): self.assertFalse(is_valid_account_id(DEMO[:-1] + "A"))
    def test_garbage(self):
        for bad in ["", "hello", DEMO.lower(), "S" + DEMO[1:]]:
            self.assertFalse(is_valid_account_id(bad))

class Scoring(unittest.TestCase):
    def test_healthy_scores_high(self):
        tl = [{"asset_type": "credit_alphanum4", "asset_code": "USDC",
               "asset_issuer": DEMO, "balance": "50"}]
        r = analyse(snap(xlm="500", trustlines=tl, txs=[tx(d) for d in range(10)],
                         signers=2, home="example.org"), "testnet", now=NOW)
        self.assertGreater(r.score, 75)
        self.assertIn(r.grade, "AB")

    def test_at_reserve_is_critical(self):
        r = analyse(snap(xlm="1.5", subentries=1), "testnet", now=NOW)  # reserve = 1.5
        self.assertEqual(r.components[0].score, 0)
        self.assertEqual(r.recommendations[0]["severity"], "critical")

    def test_empty_trustline_flagged(self):
        tl = [{"asset_type": "credit_alphanum4", "asset_code": "JUNK",
               "asset_issuer": DEMO, "balance": "0"}]
        r = analyse(snap(trustlines=tl), "testnet", now=NOW)
        self.assertTrue(any("empty trustline" in x["action"].lower()
                            for x in r.recommendations))

    def test_dormant_flagged(self):
        r = analyse(snap(txs=[tx(300)]), "testnet", now=NOW)
        self.assertTrue(any("dormant" in x["action"].lower() for x in r.recommendations))

    def test_failed_txs_lower_reliability(self):
        good = analyse(snap(txs=[tx(1)] * 10), "testnet", now=NOW)
        bad = analyse(snap(txs=[tx(1, ok=False)] * 10), "testnet", now=NOW)
        self.assertLess(bad.score, good.score)

    def test_json_shape(self):
        d = analyse(snap(), "testnet", now=NOW).to_dict()
        for key in ["account_id", "score", "grade", "components", "facts", "recommendations"]:
            self.assertIn(key, d)
        self.assertEqual(sum(c["maximum"] for c in d["components"]), 100)

if __name__ == "__main__":
    unittest.main()
