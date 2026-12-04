import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from oil_exports import POINT, haskett, read_examples, render_exports


class ExportsTests(unittest.TestCase):
    def setUp(self):
        common = dict(month="2026-09", source="keystone", point=POINT, trade="export", direction="south")
        self.heavy = dict(common, product="domestic heavy", throughput=96.57)
        self.light = dict(common, product="domestic light", throughput=0)
        self.total = dict(common, product="total", throughput=None, available=97.62)

    def test_same_month_components_and_unit_conversion(self):
        rows = [self.heavy, self.light, self.total, dict(self.light, month="2025-09", throughput=100)]
        self.assertEqual(haskett(rows, "2026-09"), 96570)
        self.assertIsNone(haskett(rows, "2025-09"))
        self.assertEqual(haskett([dict(self.heavy, throughput=0), self.light], "2026-09"), 0)

    def test_missing_ambiguous_or_conflicting_data_stays_missing(self):
        for change in (dict(throughput=None), dict(direction="north"), dict(trade="domestic"),
                       dict(point="Elsewhere"), dict(source="other"), dict(throughput=-2)):
            self.assertIsNone(haskett([self.heavy, dict(self.light, **change)], "2026-09"))
        for extra in (self.light, dict(self.total, throughput=3), dict(self.light, product="other")):
            self.assertIsNone(haskett([self.heavy, self.light, extra], "2026-09"))

    def test_added_year_and_incomplete_shares(self):
        with tempfile.TemporaryDirectory() as tmp:
            stage = Path(tmp)
            data = json.loads((ROOT / "web/export-examples.json").read_text())
            data["shares"].append(dict(data["shares"][-1], year=2080))
            path = stage / "export-examples.json"
            path.write_text(json.dumps(data))
            self.assertEqual(read_examples(stage)["shares"][-1]["year"], 2080)
            data["shares"][-1]["rail"] += 1
            path.write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError, "add to 100"):
                read_examples(stage)

    def test_worked_comparison_is_present_without_script(self):
        output = render_exports(ROOT / "web")
        data = read_examples(ROOT / "web")
        self.assertEqual(output["barrels"].count('href="#drum-'), 100 * len(data["shares"]))
        self.assertIn("92,018 barrels per day", output["months"])
        self.assertIn("sep-2019", output["months"])
        self.assertIn("2019-09", output["months"])
