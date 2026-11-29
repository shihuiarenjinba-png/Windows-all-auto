from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "strategy_market_3d_installed_msix_qa", ROOT / "scripts" / "strategy_market_3d_installed_msix_qa.py")
DRIVER = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(DRIVER)


class StrategyMarket3dQaDriverTests(unittest.TestCase):
    def test_week_reader_requires_one_visible_game_state(self):
        self.assertEqual(DRIVER._week(["会社の資金", "営業週 14"]), 14)
        with self.assertRaisesRegex(RuntimeError, "one visible game week"):
            DRIVER._week(["営業週 1", "営業週 2"])

    def test_profile_binds_exact_fixed_package_but_keeps_derivative_diagnostic(self):
        profile = json.loads((ROOT / "uploader/config/runtime_qa_profiles/strategy-market-3d.json")
                             .read_text(encoding="utf-8"))
        qa = profile["installed_package_qa"]
        self.assertEqual(qa["required_receipt_schema"], DRIVER.SCHEMA)
        self.assertEqual(profile["package"]["sha256"],
                         "60abbb110ec56716013b67834e4de2f23f035006cc99556e419c9d46475d4d4a")
        self.assertFalse(qa["derivative_qa_may_satisfy_fixed_candidate_runtime_gate"])
        self.assertIn("post_restore_continuation", qa["required_checks"])
        self.assertIn("visual_dpi_and_screenshot", qa["required_interactive_checks"])

    def test_shared_sign_install_harness_accepts_product_receipt_schema_parameter(self):
        harness = (ROOT / "scripts/test_sign_msix_copy.ps1").read_text(encoding="utf-8")
        self.assertIn("$FunctionalQaSchema = 'dca-installed-msix-gui-qa/1'", harness)
        self.assertIn("$functional.schema_version -ne $FunctionalQaSchema", harness)


if __name__ == "__main__":
    unittest.main()
