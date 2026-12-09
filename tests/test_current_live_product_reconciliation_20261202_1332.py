import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OPS = ROOT / "ops"
STAMP = "20261202_1332"
OVERLAY_PATH = OPS / f"active_e2e_handoff_overlay_{STAMP}.json"
QUEUE_PATH = OPS / f"completion_rush_queue_{STAMP}.json"
LEDGER_PATH = OPS / "active_e2e_handoff.json"
FACTORY_LEDGER_PATH = OPS / "factory_handoff_ledger.json"
WORKFLOWS = [ROOT / ".github/workflows/e2e-artifact-custody.yml", ROOT / ".github/workflows/windows-e2e-transport-regression.yml"]
HEAD = "bf8ccc778ab16298876012f5a58e158ffffc6510"
PARENT = "96aa1c5bc2604ed919a30315d67e4c305c1325e3"
LEDGER_BLOB_SHA = "3234405170082cf88d0d5700c8d6cecb2c46cb48"
PR165_RUNS = [46804400190, 46804400194, 46804400221]
PR249_HEAD = "6e4b01ef8e036fc9d4ce3f92f0e7d97707c55f51"


class CurrentPrivateBacklogSuccessorReconciliationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.overlay = json.loads(OVERLAY_PATH.read_text(encoding="utf-8"))
        cls.queue = json.loads(QUEUE_PATH.read_text(encoding="utf-8"))
        cls.ledger = json.loads(LEDGER_PATH.read_text(encoding="utf-8"))
        cls.factory_ledger = json.loads(FACTORY_LEDGER_PATH.read_text(encoding="utf-8"))
        cls.workflow_text = [p.read_text(encoding="utf-8") for p in WORKFLOWS]

    def test_canonical_ledger_is_unchanged_and_signal_historical_tuple_is_not_current(self):
        raw = LEDGER_PATH.read_bytes().replace(bytes((13, 10)), bytes((10,)))
        blob_sha = hashlib.sha1(b"blob " + str(len(raw)).encode("ascii") + bytes((0,)) + raw).hexdigest()
        self.assertEqual(blob_sha, LEDGER_BLOB_SHA)
        self.assertEqual(self.overlay["canonical_ledger_parent"]["blob_sha"], blob_sha)
        self.assertIs(self.overlay["canonical_ledger_parent"]["mutation_performed"], False)
        self.assertIsNone(self.ledger["current_active_product"])
        self.assertIs(self.ledger["active_product_is_historical"], True)
        self.assertEqual(self.ledger["active_product"]["source_sha"], "c058cbf7fe38e02d929c67d047d717ff74bd522e")
        signal = self.overlay["current_lane_pointers"]["signal_sprint"]
        self.assertEqual(signal["source_sha"], "1a349faa41663c417c40710140a4d50c79b62b78")
        self.assertEqual(signal["request_id"], "game-signal-sprint-1a349faa41663c417c40710140a4d50c79b62b78")
        self.assertNotEqual(signal["source_sha"], self.ledger["active_product"]["source_sha"])
        self.assertIs(signal["source_write_performed"], False)

    def test_pr165_exact_head_ci_does_not_promote_product_e2e(self):
        pr = self.overlay["pr165"]
        self.assertEqual(pr["head_sha"], HEAD)
        self.assertEqual(pr["parent_sha"], PARENT)
        self.assertEqual(pr["branch_ref_compare"], {"status": "identical", "ahead_by": 0, "behind_by": 0})
        self.assertEqual((pr["compare_to_base"]["ahead_by"], pr["compare_to_base"]["behind_by"]), (588, 0))
        self.assertEqual(pr["exact_head_ci_run_ids"], PR165_RUNS)
        self.assertTrue(all(r["head_sha"] == HEAD and r["conclusion"] == "success" and r["artifact_count"] == 0 for r in pr["exact_head_ci"]))
        self.assertEqual(pr["offline_qa"]["tests_run_per_os"], 1021)
        self.assertIs(pr["product_e2e_pass"], False)
        self.assertIs(pr["real_product_msix_received"], False)
        self.assertIs(pr["github_backlog_receipt"], False)
        self.assertIs(pr["local_checker_receipt_observed"], False)
        self.assertEqual(self.overlay["status"], "HOLD")
        self.assertIs(self.overlay["e2e_pass"], False)

    def test_pr161_and_pr171_refs_are_pinned_but_not_product_e2e(self):
        p161 = self.overlay["pr161"]
        self.assertEqual(p161["head_sha"], "71d9c2125b6aed44a86ca1872d48ad19963f3e63")
        self.assertEqual(p161["run_head_sha"], p161["head_sha"])
        self.assertEqual(p161["run_id"], 42712757936)
        self.assertEqual(p161["test_run_job"], "windows-latest")
        p171 = self.overlay["pr171"]
        self.assertEqual(p171["head_sha"], "764721021f13be96364529650b44fb439770bac9")
        self.assertEqual(p171["push_head_sha"], p171["head_sha"])
        self.assertEqual(p171["pull_request_head_sha"], p171["head_sha"])
        self.assertEqual((p171["push_run_id"], p171["pull_request_run_id"]), (44437190317, 44437197470))
        self.assertEqual(p171["test_run_job"], "ubuntu-latest")
        self.assertIs(p171["store_upload_dry_run_started"], False)

    def test_pr249_divergence_is_recorded_and_stale_snapshots_are_omitted(self):
        source = self.overlay["pr249"]
        self.assertEqual(source["head_sha"], PR249_HEAD)
        self.assertEqual(source["compare_to_current_pr165"]["status"], "diverged")
        self.assertEqual((source["compare_to_current_pr165"]["ahead_by"], source["compare_to_current_pr165"]["behind_by"]), (22, 1))
        self.assertEqual(source["exact_head_ci_run_ids"], [46797481501, 46797482342, 46797481520])
        self.assertEqual(source["exact_head_ci_artifact_count"], 0)
        successor = self.overlay["successor"]
        self.assertEqual(successor["base_sha"], HEAD)
        self.assertEqual(successor["integration_source_head_sha"], PR249_HEAD)
        self.assertIn("scripts/private_msix_backlog_ingress.py", successor["selected_paths"])
        self.assertIn("scripts/private_msix_backlog_pull.py", successor["selected_paths"])
        self.assertTrue(any("1135" in p for p in successor["omitted_stale_pr249_paths"]))
        self.assertTrue(any("1144" in p for p in successor["omitted_stale_pr249_paths"]))

    def test_focus_and_file_identity_version_and_source_gates_stay_closed(self):
        focus = self.overlay["products"]["focus_session_desk"]
        self.assertEqual(focus["candidate_source_sha"], "dd052a8bf91cb468a885f0d3109bdf86c08715b2")
        self.assertEqual(focus["candidate_request_id"], "app-focus-session-desk-dd052a8bf91c")
        self.assertEqual(focus["candidate_identity_file_readback"], "404_NOT_FOUND")
        self.assertIsNone(focus["candidate_package_version"])
        self.assertIs(focus["historical_identity"]["reusable_for_current_source"], False)
        product = self.overlay["products"]["file_integrity_ledger"]
        self.assertEqual(product["selected_source_pr"], 160)
        self.assertEqual(product["selected_source_sha"], "632d68e490cdc7ef4eaff90791c4411015c9d47d")
        self.assertEqual(product["selected_request_id"], "app-file-integrity-ledger-632d68e490cd")
        self.assertEqual(product["source_freeze_status"], "FROZEN_BY_OWNER_00__PR160_SELECTED")
        self.assertEqual(product["qa_successor_pr"], 164)
        self.assertEqual(product["qa_successor_scope"], "TEST_WORKFLOW_ONLY__NOT_PRODUCT_SOURCE")
        self.assertEqual(product["candidate_identity_file_readback"], "404_NOT_FOUND")
        self.assertIsNone(product["package_version"])
        self.assertIs(product["real_msix"], False)
        self.assertIs(self.overlay["authoritative_version_discovery"]["version_guessed"], False)
        self.assertIs(self.overlay["authoritative_version_discovery"]["version_inferred"], False)

    def test_private_backlog_adapter_is_code_only_until_destination_and_real_package_exist(self):
        transport = self.overlay["transport_contract"]
        adapter = transport["private_backlog_adapter"]
        self.assertIs(transport["local_to_github_artifact_upload_implemented"], True)
        self.assertIs(adapter["private_destination_configured"], False)
        self.assertIs(adapter["apply_executed"], False)
        self.assertIs(adapter["github_actions_secrets_used"], False)
        self.assertIs(adapter["dry_run_default"], True)
        self.assertIs(adapter["apply_windows_only"], True)
        self.assertIs(adapter["create_only"], True)
        self.assertIs(adapter["overwrite_allowed"], False)
        for field in ("real_product_msix_received", "github_backlog_receipt", "local_pull_receipt_observed", "local_checker_receipt_observed", "local_gui_install_receipt_observed", "product_e2e_pass"):
            self.assertIs(transport[field], False)

    def test_factory_handoff_ledger_remains_empty(self):
        self.assertEqual(self.factory_ledger["processed_artifacts"], [])

    def test_workflows_keep_current_1236_history_and_run_1332_and_private_tests(self):
        for workflow in self.workflow_text:
            for token in ("test_private_msix_backlog_ingress.py", "test_private_msix_backlog_pull.py", "test_current_live_product_reconciliation_20261202_1236.py", "test_current_live_product_reconciliation_20261202_1332.py"):
                self.assertIn(token, workflow)
            self.assertNotIn("test_current_live_product_reconciliation_20261202_1135.py", workflow)
            self.assertNotIn("test_current_live_product_reconciliation_20261202_1144.py", workflow)

    def test_store_local_sync_and_forbidden_actions_remain_held(self):
        self.assertEqual(self.overlay["local_code_sync"]["status"], "HOLD__NO_LOCAL_WINDOWS_EXECUTION_RECEIPT")
        self.assertIs(self.overlay["local_code_sync"]["user_pc_receipt"], False)
        store = self.overlay["store_upload_test"]
        self.assertEqual(store["eligible_fresh_unsold_products"], 0)
        self.assertEqual((store["dry_run_done"], store["draft_saved"], store["hold"], store["unknown"], store["error"]), (0, 0, 2, 0, 0))
        self.assertIs(store["store_upload_dry_run_started"], False)
        for field in ("store_submission_allowed", "certification_allowed", "publish_allowed"):
            self.assertIs(self.overlay["safety"][field], False)
            self.assertIs(self.queue["policy"][field], False)
        for field in ("merge_performed", "main_write_performed", "release_write_performed", "force_push_performed", "partner_center_write_performed", "store_write_performed", "twelve_repo_touched", "twentyfour_repo_touched", "png_generation_or_modification"):
            self.assertIs(self.overlay["safety"][field], False)

    def test_queue_tracks_current_head_and_keeps_e2e_hold(self):
        self.assertEqual(self.queue["source_observation"]["pr165_head_sha"], HEAD)
        self.assertEqual(self.queue["source_observation"]["pr165_exact_head_ci_run_ids"], PR165_RUNS)
        self.assertEqual(self.queue["source_observation"]["pr165_exact_head_ci_artifact_count"], 0)
        self.assertEqual(self.queue["successor"]["base_sha"], HEAD)
        self.assertEqual(self.queue["status"], "HOLD")
        self.assertIs(self.queue["e2e_pass"], False)


if __name__ == "__main__":
    unittest.main()
