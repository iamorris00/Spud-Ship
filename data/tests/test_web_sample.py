"""Two tests for the data layer (stdlib unittest; no network).

Run: uv run python -I -m unittest discover -s data/tests
"""
import json
import math
import sys
import unittest
from pathlib import Path

DATA = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(DATA))

import build_web_sample as bws  # noqa: E402

LOGS = DATA / "samples" / "web" / "forge-16a78-32" / "logs.json"
KGS = DATA / "samples" / "kgs" / "1032645681.las"


class TestLogsJsonContract(unittest.TestCase):
    def test_logs_json_shape(self):
        self.assertLess(LOGS.stat().st_size, 2 * 1024 * 1024)
        d = json.loads(LOGS.read_text(encoding="utf-8"))
        self.assertEqual(set(d), {"well", "depth", "null_value", "curves"})
        self.assertEqual(set(d["well"]), {"id", "name", "source_url", "licence", "attribution"})
        self.assertTrue(all(isinstance(v, str) and v for v in d["well"].values()))
        self.assertEqual(set(d["depth"]) - {"description"}, {"reference", "type", "unit", "values"})
        self.assertIn(d["depth"]["reference"], {"KB", "RT", "GL", "MSL", "unknown"})
        self.assertIn(d["depth"]["type"], {"MD", "TVD"})
        self.assertEqual(d["depth"]["unit"], "m")
        self.assertEqual(d["null_value"], -999.25)
        depth = d["depth"]["values"]
        self.assertTrue(0 < len(depth) <= 4000)
        self.assertTrue(all(isinstance(x, (int, float)) for x in depth))
        self.assertTrue(all(b > a for a, b in zip(depth, depth[1:])), "depth must increase")
        self.assertGreater(len(d["curves"]), 0)
        for c in d["curves"]:
            self.assertEqual(set(c), {"mnemonic", "unit", "description", "values"})
            self.assertEqual(len(c["values"]), len(depth), c["mnemonic"])
            self.assertTrue(all(v is None or isinstance(v, (int, float)) for v in c["values"]))


class TestNullsBecomeNull(unittest.TestCase):
    def test_nulls_never_survive_as_numbers(self):
        # unit level: every null form becomes None, real values are kept
        got = bws.clean_values([1.5, -999.25, float("nan"), float("inf"), -9999.0, 0.0, -999.2500001], null_value=-9999.0)
        self.assertEqual(got, [1.5, None, None, None, None, 0.0, None])

        # real KGS file: CD is -999.25 from 3400 to 4230.5 ft, GR from 4700.5 to 4720 ft
        raw = KGS.read_text(encoding="latin-1").splitlines()
        rows = [ln.split() for ln in raw[next(i for i, ln in enumerate(raw) if ln.startswith("~A")) + 1:] if ln.strip()]
        expected = {name: sum(float(r[col]) == -999.25 for r in rows) for name, col in (("GR", 1), ("CD", 3))}
        self.assertGreater(expected["GR"], 0)
        self.assertGreater(expected["CD"], 0)
        well = {"id": "t", "name": "t", "source_url": "t", "licence": "t", "attribution": "t"}
        curves = [{"mnemonic": m, "unit": "", "las_unit": u, "description": ""} for m, u in (("GR", ""), ("CD", "PU"))]
        doc = bws.build(KGS, well, curves, max_samples=10**6)
        self.assertEqual(len(doc["depth"]["values"]), len(rows))
        for c in doc["curves"]:
            self.assertEqual(sum(v is None for v in c["values"]), expected[c["mnemonic"]], c["mnemonic"])
        self.assertEqual(doc["depth"]["reference"], "unknown")  # KGS header gives no LMF/DMF

        # committed web sample: no sentinel or non-finite number anywhere
        d = json.loads(LOGS.read_text(encoding="utf-8"))
        for c in d["curves"]:
            for v in c["values"]:
                if v is not None:
                    self.assertTrue(math.isfinite(v) and abs(v + 999.25) > 1e-6, c["mnemonic"])


class TestDepthMustIncrease(unittest.TestCase):
    def test_builder_rejects_non_monotonic_depth(self):
        import tempfile
        raw = KGS.read_text(encoding="latin-1").splitlines()
        a = next(i for i, ln in enumerate(raw) if ln.startswith("~A"))
        raw[a + 1], raw[a + 2] = raw[a + 2], raw[a + 1]  # swap the first two depth rows
        well = {"id": "t", "name": "t", "source_url": "t", "licence": "t", "attribution": "t"}
        curves = [{"mnemonic": "CD", "unit": "", "las_unit": "PU", "description": ""}]
        with tempfile.TemporaryDirectory() as tmp:
            las = Path(tmp) / "swapped.las"
            las.write_text("\n".join(raw) + "\n", encoding="latin-1")
            with self.assertRaisesRegex(ValueError, "not strictly increasing"):
                bws.build(las, well, curves, max_samples=10**6)


if __name__ == "__main__":
    unittest.main()
