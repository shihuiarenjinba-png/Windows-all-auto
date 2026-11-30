"""Current PR165 exact-head and APP delivery-hold reconciliation."""
import hashlib
import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXPECTED_LEDGER_BLOB = "2c8a9863b927f534694e28601903c6ea87cfb253"
EXPECTED_LEDGER_BYTES = 2592872
PR165_HEAD = "c49f406cc6d837045432d9c8eeeaf9e6ffb92c29"
PR237_OBSERVED_HEAD = "72e66c5f985adb70c918b85de73c5bc5f487f32a"


class CurrentLiveProductReconciliation1921Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = subprocess.run(
            ["git", "show", "HEAD:ops/active_e2e_handoff.json"],
            check=True, stdout=subprocess.PIPE
        ).stdout
        cls.ledger = json.loads(cls.raw.decode("utf-8"))
        cls.overlay = json.loads(
            (ROOT / "ops/active_e2e_handoff_overlay_20261130_1921.json").read_text(encoding="utf-8")
        )
        cls.queue = json.loads(
            (ROOT / "ops/completion_rush_queue_20261130_1921.json").read_text(encoding="utf-8")
        )

    def test_canonical_ledger_is_preserved_and_prior_observation_retained(self):
        digest = hashlib.sha1(
            b"blob " + str(len(self.raw)).encode("ascii") + bytes([0]) + self.raw
        ).hexdigest()
        self.assertEqual(len(self.raw), EXPECTED_LEDGER_BYTES)
        self.assertEqual(digest, EXPECTED_LEDGER_BLOB)
        self.assertEqual(
            self.ledger["latest_execution_reconciliation_key"],
            "latest_execution_reconciliation_20261130_1332",
        )
        self.assertEqual(self.ledger["updated_at_utc"], "2026-11-30T04:32:09Z")
        self.assertEqual(self.ledger["e2e_status"], "HOLD")
        self.assertFalse(self.ledger["e2e_pass"])
        self.assertEqual(
            self.overlay["canonical_ledger_reconciliation"]["canonical_ledger_blob_sha"],
            EXPECTED_LEDGER_BLOB,
        )
        self.assertFalse(self.overlay["canonical_ledger_reconciliation"]["canonical_ledger_rewritten"])

    def test_pr165_current_head_exact_ci_is_green_without_product_e2e_promotion(self):
        p = self.overlay["pr165"]
        self.assertEqual(p["head_sha"], PR165_HEAD)
        self.assertEqual((p["head_ahead_by"], p["head_behind_by"]), (432, 0))
        self.assertEqual(p["delta_from_latest_canonical_snapshot"], {
            "ahead_by": 4, "behind_by": 0, "product_source_paths_changed": False
        })
        self.assertEqual(p["product_code_to_current_head_commits"], 86)
        self.assertFalse(p["product_source_paths_changed_since_product_code_head"])
        self.assertEqual(p["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual([x["run_id"] for x in p["exact_head_ci"]],
                         [46356970725, 46356970733, 46356970710])
        self.assertTrue(all(
            x["head_sha"] == PR165_HEAD and x["conclusion"] == "success" and x["exact_head"]
            for x in p["exact_head_ci"]
        ))
        self.assertEqual(p["exact_head_artifact_count"], 0)
        self.assertEqual(p["product_e2e_status"], "HOLD")
        for field in ("real_msix", "github_backlog_receipt", "local_pull_receipt",
                      "local_checker_receipt", "local_gui_install_receipt"):
            self.assertFalse(p[field])

    def test_pr237_exact_head_ci_and_local_code_sync_regression(self):
        p = self.overlay["pr237"]
        self.assertEqual(p["observed_head_before_snapshot_commit"], PR237_OBSERVED_HEAD)
        self.assertEqual(p["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual([x["run_id"] for x in p["exact_head_ci"]],
                         [46400075835, 46400075720, 46400075733])
        self.assertTrue(all(
            x["head_sha"] == PR237_OBSERVED_HEAD and x["conclusion"] == "success" and x["exact_head"]
            for x in p["exact_head_ci"]
        ))
        self.assertEqual(p["exact_head_artifact_count"], 0)
        self.assertEqual(
            p["local_code_sync_fix"],
            "ALL_PINNED_REMOTE_REFS_PREFLIGHTED_BEFORE_ANY_WORKTREE_MUTATION",
        )
        self.assertEqual(p["remote_drift_regression"], "PASS_ON_WINDOWS_AND_UBUNTU")
        self.assertFalse(p["product_e2e"])

    def test_focus_and_file_integrity_remain_delivery_holds(self):
        focus = self.overlay["products"]["focus_session_desk"]
        self.assertEqual(focus["current_source_sha"], "b6b69464a9c7450489338bc7542fd22cf190ed42")
        self.assertEqual(focus["approved_identity"]["blob_sha"], "00c56e85ec7590783284e372ba100a3127614971")
        self.assertEqual(
            focus["approved_identity"]["tracked_source_sha"],
            "8b00bc4e90828c4282463826873aa8dfd2eb93f4",
        )
        self.assertEqual(
            focus["approved_identity"]["current_source_binding_status"],
            "STALE_HISTORICAL_SOURCE_MISMATCH",
        )
        self.assertIsNone(focus["current_source_request"]["package_version"])
        self.assertEqual(focus["current_source_request"]["status"], "DRY_RUN")
        self.assertEqual(focus["current_source_request"]["package_status"], "NOT_BUILT")
        self.assertEqual(focus["store_assets"]["owner"], "00")
        self.assertFalse(focus["store_assets"]["bytes_modified_by_36"])

        file_lane = self.overlay["products"]["file_integrity_ledger"]
        self.assertEqual(file_lane["current_source_sha"], "33d612be2774ac155ea3d85289ec5cb7981c81c1")
        self.assertEqual(file_lane["approved_identity"]["readback"], "404_NOT_FOUND")
        self.assertIsNone(file_lane["current_source_request"]["package_version"])
        self.assertEqual(file_lane["current_source_request"]["status"], "DRY_RUN")
        self.assertEqual(file_lane["pr95_pr115_divergence"]["status"], "DIVERGED")
        self.assertEqual(
            (file_lane["pr95_pr115_divergence"]["pr95_ahead_by"],
             file_lane["pr95_pr115_divergence"]["pr115_ahead_by"]),
            (2, 2),
        )
        self.assertFalse(file_lane["pr95_pr115_divergence"]["integration_performed"])
        self.assertEqual(file_lane["store_assets"]["owner"], "00")

    def test_pr161_and_pr171_are_not_mislabeled_as_exact_head_ci(self):
        p161 = self.overlay["pr161"]
        self.assertEqual(p161["head_sha"], "71d9c2125b6aed44a86ca1872d48ad19963f3e63")
        self.assertEqual(p161["comparison_to_pr165"]["behind_by"], 435)
        self.assertFalse(p161["exact_head_checkout_marker_observed"])
        self.assertIn("pull/161/merge", p161["checkout_ref"])

        p171 = self.overlay["pr171"]
        self.assertEqual(p171["head_sha"], "764721021f13be96364529650b44fb439770bac9")
        self.assertEqual(p171["comparison_to_pr165"], {
            "status": "diverged", "ahead_by": 75, "behind_by": 435
        })
        self.assertFalse(p171["exact_head_checkout_marker_observed"])
        self.assertTrue(p171["store_upload_bridge_present"])
        self.assertEqual(p171["eligible_fresh_unsold_products"], 0)
        self.assertFalse(p171["dry_run_started"])
        self.assertFalse(p171["live_started"])

    def test_local_code_sync_and_store_gates_remain_fail_closed(self):
        sync = self.overlay["local_code_sync"]
        self.assertEqual(sync["status"], "CI_FIXTURE_PASS_ONLY")
        self.assertEqual(sync["test_result"], "PASS_ON_WINDOWS_AND_UBUNTU")
        self.assertEqual(sync["physical_local_code_sync_receipt"], "NOT_OBSERVED")
        self.assertFalse(sync["local_code_sync_pass"])
        self.assertFalse(sync["external_repositories_fetched_or_modified"])

        self.assertEqual(
            self.overlay["local_code_sync_receipt_status"]["status"],
            "NOT_OBSERVED__NO_USER_PC_RECEIPT_IN_LIBRARY_OR_CURRENT_CHAT",
        )
        store = self.overlay["store_upload_test"]
        self.assertEqual(store["eligible_fresh_unsold_products"], 0)
        self.assertFalse(store["dry_run_started"])
        self.assertFalse(store["live_started"])
        self.assertEqual((store["draft_saved"], store["hold"], store["unknown"], store["error"]),
                         (0, 2, 0, 0))

    def test_overlay_queue_and_all_safety_gates_are_consistent(self):
        self.assertEqual(self.overlay["status"], "HOLD")
        self.assertFalse(self.overlay["e2e_pass"])
        self.assertEqual(self.queue["status"], "HOLD")
        self.assertEqual(
            [x["product"] for x in self.queue["priority"]],
            ["Focus Session Desk", "File Integrity Ledger"],
        )
        self.assertEqual(self.queue["source_observation"]["pr165_current_head_sha"], PR165_HEAD)
        for field in ("store_submission_allowed", "certification_allowed", "publish_allowed",
                      "merge_allowed", "force_push_allowed"):
            self.assertFalse(self.overlay["safety"][field])
            self.assertFalse(self.queue["safety"][field])
        for field in ("partner_center_write", "identity_write", "version_write",
                      "png_generation_or_modification", "product_source_changed",
                      "repositories_12_24_touched"):
            self.assertFalse(self.overlay["safety"][field])


if __name__ == "__main__":
    unittest.main()
