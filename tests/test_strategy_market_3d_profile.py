from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from all_auto.runtime_qa import build_runtime_qa_report
from all_auto.store_workflow import _load_job
from uploader.live_gates import package_save_only_hold_reason


ROOT = Path(__file__).resolve().parents[1]
CONFIG_ROOT = ROOT / "uploader" / "config"
QA_ROOT = CONFIG_ROOT / "runtime_qa_profiles"


class StrategyMarket3DProfileTests(unittest.TestCase):
    def test_game_profile_is_bound_to_fixed_package_and_distinct_game_ui_route(self):
        config, config_path = _load_job("strategy-market-3d", CONFIG_ROOT)
        profile = json.loads((QA_ROOT / "strategy-market-3d.json").read_text(encoding="utf-8"))
        ui_map = json.loads((CONFIG_ROOT / "store_ui_maps" / "msix_pwa_game.v1.json").read_text(encoding="utf-8"))
        self.assertEqual(config["product_id"], "9NF8K3SGQZMK")
        self.assertEqual(config["submission_id"], "1152921505702535862")
        self.assertEqual(profile["package"]["sha256"], config["expected_sha256"])
        self.assertEqual(profile["package"]["application_id"], "App")
        self.assertEqual(ui_map["submission_route"], "msix_pwa_game")
        self.assertEqual(ui_map["sections"].keys(), {
            "properties", "store_listings", "pricing_availability", "age_ratings", "packages", "submission_options"
        })
        self.assertTrue(all(section.get("verified") is False for section in ui_map["sections"].values()))
        self.assertFalse(ui_map["write_policy"]["packages_save_automated"])
        self.assertFalse(ui_map["write_policy"]["certification_allowed"])
        self.assertEqual(config_path.name, "strategy-market-3d.job.json")

    def test_game_runtime_plan_lists_required_electron_scenarios_without_claiming_pass(self):
        report = build_runtime_qa_report(
            product="strategy-market-3d", config_root=CONFIG_ROOT,
            profile_root=QA_ROOT, package=None,
        )
        self.assertEqual(report["runtime_kind"], "windows_desktop_electron_game")
        self.assertEqual(report["status"], "RUNTIME_QA_HOLD_PACKAGE_NOT_VERIFIED")
        self.assertFalse(report["qa_pass"])
        self.assertFalse(report["installed_package_qa"]["derivative_qa_satisfies_fixed_package_gate"])
        self.assertEqual(report["installed_package_qa"]["status"], "NOT_RUN")
        ids = {item["id"] for item in report["checks"]}
        server_ids = {item["id"] for item in report["installed_package_qa"]["required_checks"]}
        interactive_ids = set(report["installed_package_qa"]["windows_10_11_interactive"].get("required_checks", []))
        self.assertEqual(ids, server_ids | interactive_ids)
        self.assertTrue(all(item["status"] == "NOT_RUN" for item in report["checks"]))
        self.assertFalse(report["store_write_performed"])
        self.assertFalse(report["certification_executed"])
        self.assertFalse(report["publish_executed"])

    def test_save_only_resume_holds_without_product_specific_owner_approvals(self):
        config, _ = _load_job("strategy-market-3d", CONFIG_ROOT)
        self.assertEqual(package_save_only_hold_reason(config, None), "PACKAGES_SAVE_OWNER_APPROVAL_REQUIRED")

    def test_product_key_only_run_entrypoints_are_registered_and_read_only_held(self):
        for product in ("data-contract-auditor", "strategy-market-3d"):
            with self.subTest(product=product), tempfile.TemporaryDirectory() as temporary:
                env = os.environ.copy()
                env["PYTHONPATH"] = str(ROOT)
                env["PYTHONDONTWRITEBYTECODE"] = "1"
                env.pop("PARTNER_CENTER_CDP_URL", None)
                result = subprocess.run(
                    [sys.executable, "-m", "all_auto", "store", "run", "--product", product],
                    cwd=temporary, env=env, capture_output=True, text=True, timeout=60,
                )
                self.assertEqual(result.returncode, 1, result.stderr + result.stdout)
                payload = json.loads(result.stdout.strip().splitlines()[-1])
                self.assertEqual(payload["product"], product)
                self.assertIn(payload["execution_status"], {"PLAN_ONLY", "NO_APPROVED_ACTIONS"})
                self.assertFalse(payload["partner_center_writes"])
                self.assertTrue(payload["pending_sections"])


if __name__ == "__main__":
    unittest.main()
