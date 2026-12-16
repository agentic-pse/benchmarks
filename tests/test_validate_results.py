import csv
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest

from scripts.validate_results import LEADERBOARDS, validate_leaderboards


class ValidateResultsTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.csv_path = self.directory / "results.csv"
        self.json_path = self.directory / "nested" / "export.json"
        self.json_path.parent.mkdir()
        shutil.copyfile(LEADERBOARDS / "schema.json", self.directory / "schema.json")
        self.row = {
            "run_id": "example-run",
            "suite": "example-suite",
            "plugin_commit": "a" * 40,
            "plugin_tree_sha256": "b" * 64,
            "model": "example-model",
            "effort": "medium",
            "arm": "baseline",
            "tasks_total": 4,
            "tasks_passed": 3,
            "pass_rate": 0.75,
            "wilson_low": 0.301,
            "wilson_high": 0.954,
            "false_success_rate": 0.25,
            "median_wall_seconds": 12.5,
            "cost_usd": 0.04,
            "published_at": "2026-01-01T00:00:00Z",
        }
        self.write_csv(empty=True)

    def write_csv(self, empty=False):
        with self.csv_path.open("w", encoding="utf-8", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=list(self.row))
            writer.writeheader()
            if not empty:
                writer.writerow(self.row)

    def write_json(self, data):
        self.json_path.write_text(json.dumps(data), encoding="utf-8")

    def assert_invalid_in_both_formats(self, message):
        self.write_json([self.row])
        with self.assertRaisesRegex(ValueError, message):
            validate_leaderboards(self.directory)
        self.json_path.unlink()
        self.write_csv()
        with self.assertRaisesRegex(ValueError, message):
            validate_leaderboards(self.directory)

    def test_empty_results(self):
        self.write_json([])
        validate_leaderboards(self.directory)

    def test_populated_results(self):
        self.write_csv()
        for data in (self.row, [self.row]):
            with self.subTest(data_type=type(data)):
                self.write_json(data)
                validate_leaderboards(self.directory)

    def test_unknown_column_and_field(self):
        self.row["extra"] = "example"
        self.assert_invalid_in_both_formats("unknown field|CSV header")

    def test_missing_field(self):
        del self.row["suite"]
        self.assert_invalid_in_both_formats("missing required field|CSV header")

    def test_out_of_range_rates(self):
        for field in ("pass_rate", "wilson_low", "wilson_high", "false_success_rate"):
            with self.subTest(field=field):
                original = self.row[field]
                self.write_csv(empty=True)
                self.row[field] = 1.01
                self.assert_invalid_in_both_formats("outside its allowed range")
                self.row[field] = original

    def test_long_free_text(self):
        self.row["model"] = "a" * 121
        self.assert_invalid_in_both_formats("invalid or sensitive string")

    def test_path_repo_and_token_leaks(self):
        for value in ("/" + "home/example/work", "C:" + "\\Users\\example",
                      "agentic-pse" + "/internal-example", "ghp_example", "example-model\n"):
            with self.subTest(value=value):
                self.write_csv(empty=True)
                self.row["model"] = value
                self.assert_invalid_in_both_formats("invalid or sensitive string")

    def test_unapproved_suite_name_rejected(self):
        for suite in ("internal-private-suite", "idaes_bad", "idaes-Upper"):
            with self.subTest(suite=suite):
                self.write_csv(empty=True)
                self.row["suite"] = suite
                self.assert_invalid_in_both_formats("invalid or sensitive string")

    def test_idaes_suite_names_accepted(self):
        for suite in ("idaes", "idaes-convergence", "idaes-watertap-ro"):
            with self.subTest(suite=suite):
                self.row["suite"] = suite
                self.write_csv()
                self.write_json([self.row])
                validate_leaderboards(self.directory)

    def test_contradictory_metrics_rejected(self):
        self.row["tasks_passed"] = 4
        self.row["pass_rate"] = 0.5
        self.row["wilson_low"] = 0.5
        self.row["wilson_high"] = 0.5
        self.assert_invalid_in_both_formats("pass_rate does not match")

    def test_wilson_bounds_and_false_success_sum_rejected(self):
        self.row["wilson_low"] = 0.74
        self.row["wilson_high"] = 0.76
        self.assert_invalid_in_both_formats("95% Wilson score bounds")
        self.write_csv(empty=True)
        self.row["wilson_low"] = 0.301
        self.row["wilson_high"] = 0.954
        self.row["false_success_rate"] = 0.5
        self.assert_invalid_in_both_formats("cannot exceed tasks_total")
        self.write_csv(empty=True)
        self.row["false_success_rate"] = 0.125
        self.assert_invalid_in_both_formats("integer count divided by tasks_total")

    def test_non_finite_numbers(self):
        self.row["cost_usd"] = float("inf")
        self.assert_invalid_in_both_formats("finite")
