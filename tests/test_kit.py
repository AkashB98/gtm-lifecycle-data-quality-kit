import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from gtm_lifecycle_dq.detect import clean_events, find_defects
from gtm_lifecycle_dq.generator import INJECTORS, generate_clean, generate_dirty
from gtm_lifecycle_dq.metrics import compute_metrics, impact_table
from gtm_lifecycle_dq.model import DEFECT_CLASSES, Event


class TestGenerator(unittest.TestCase):
    def test_deterministic(self):
        self.assertEqual(generate_clean(), generate_clean())

    def test_clean_has_no_findings(self):
        self.assertEqual(find_defects(generate_clean()), [])

    def test_clean_is_stage_events_only_in_order(self):
        evs = generate_clean()
        self.assertTrue(all(e.kind == "stage" for e in evs))
        by_acct = {}
        for e in evs:
            by_acct.setdefault(e.account_id, []).append(e.day)
        for days in by_acct.values():
            self.assertEqual(days, sorted(days))


class TestPerClass(unittest.TestCase):
    def test_exact_recovery_and_restoration(self):
        clean = generate_clean()
        truth = compute_metrics(clean)
        for cls, injector in INJECTORS.items():
            with self.subTest(cls=cls):
                dirty, planted = injector(clean)
                found = [f for f in find_defects(dirty) if f["defect_class"] == cls]
                self.assertEqual(len(found), len(planted))
                self.assertEqual(compute_metrics(clean_events(dirty)), truth)

    def test_distortion_directions(self):
        rows = {r["defect_class"]: r for r in impact_table()}
        self.assertLess(rows["stage-regression"]["conversion_distortion_pp"], 0)
        self.assertLess(rows["stage-regression"]["mean_cycle_distortion_days"], 0)
        self.assertGreater(rows["stage-skip"]["conversion_distortion_pp"], 0)
        self.assertLess(rows["stage-skip"]["mean_cycle_distortion_days"], 0)
        self.assertLess(rows["orphan-touch"]["conversion_distortion_pp"], 0)
        self.assertGreater(rows["orphan-touch"]["mean_cycle_distortion_days"], 0)
        self.assertLess(rows["timestamp-disorder"]["conversion_distortion_pp"], 0)
        self.assertGreater(rows["timestamp-disorder"]["mean_cycle_distortion_days"], 0)


class TestCombined(unittest.TestCase):
    def test_combined_recovery_and_restoration(self):
        clean = generate_clean()
        dirty, planted = generate_dirty()
        self.assertEqual(len(find_defects(dirty)), len(planted))
        self.assertEqual(compute_metrics(clean_events(dirty)), compute_metrics(clean))


class TestScopeAndMetrics(unittest.TestCase):
    def test_exactly_four_classes(self):
        self.assertEqual(DEFECT_CLASSES, ["stage-regression", "stage-skip",
                                          "orphan-touch", "timestamp-disorder"])

    def test_hand_fixture(self):
        fixture = [
            Event(0, "A", "stage", "Lead", 0), Event(1, "A", "stage", "MQL", 5),
            Event(2, "A", "stage", "SQL", 10), Event(3, "A", "stage", "Opportunity", 15),
            Event(4, "A", "stage", "Closed-Won", 20),
            Event(5, "B", "stage", "Lead", 0), Event(6, "B", "stage", "MQL", 3),
        ]
        m = compute_metrics(fixture)
        self.assertEqual(m["accounts"], 2)
        self.assertEqual(m["converted"], 1)
        self.assertEqual(m["mean_cycle_days"], 20.0)

    def test_no_network_or_secrets_in_source(self):
        root = Path(__file__).parent.parent
        banned = ["socket", "urllib", "requests", "http.client", "api_key", "password"]
        for py in root.rglob("*.py"):
            if "tests" in py.parts:
                continue
            text = py.read_text().lower()
            for word in banned:
                self.assertNotIn(word, text, f"{word} found in {py.name}")


if __name__ == "__main__":
    unittest.main()
