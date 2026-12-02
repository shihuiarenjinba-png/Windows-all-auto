import hashlib
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
STAMP = "20261202_1144"
OVERLAY = ROOT / "ops" / f"active_e2e_handoff_overlay_{STAMP}.json"
QUEUE = ROOT / "ops" / f"completion_rush_queue_{STAMP}.json"
LEDGER = ROOT / "ops" / "active_e2e_handoff.json"
CANONICAL_BLOB_SHA = "3234405170082cf88d0d5700c8d6cecb2c46cb48"
TESTED_HEAD = "0b01d2313ac20bf48b1bfe48db53d5b9d4e4e191"
TESTED_RUNS = [46797189066, 46797189122, 46797189092]
SIGNAL_SOURCE = "1a349faa41663c417c40710140a4d50c79b62b78"
SIGNAL_REQUEST = "game-signal-sprint-1a349faa41663c417c40710140a4d50c79b62b78"

def git_blob_sha(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw).hexdigest()

class CurrentExactHeadTransportReconciliation1144Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.overlay = json.loads(OVERLAY.read_text(encoding="utf-8"))
        cls.queue = json.loads(QUEUE.read_text(encoding="utf-8"))
        cls.ledger_bytes = LEDGER.read_bytes()
        cls.ledger = json.loads(cls.ledger_bytes.decode("utf-8-sig"))

    def test_canonical_ledger_is_unchanged_and_historical_signal_tuple_preserved(self):
        normalized = self.ledger_bytes.replace(b"\r\n", b"\n")
        self.assertEqual(git_blob_sha(normalized), CANONICAL_BLOB_SHA)
        self.assertFalse(self.overlay["canonical_ledger_parent"]["mutation_performed"])
        self.assertEqual(self.ledger["active_product_pointer_status"], "HISTORICAL_RECORD_ONLY__NO_ACTIVE_REQUEST_POINTER__USE_PRIORITY_QUEUE")
        self.assertIsNone(self.ledger["current_active_product"])
        self.assertTrue(self.ledger["active_product_is_historical"])
        self.assertEqual(self.ledger["current_signal_sprint_live_20261125"]["current_candidate_source_sha"], SIGNAL_SOURCE)
        self.assertEqual(self.ledger["current_signal_sprint_live_20261125"]["current_request_id"], SIGNAL_REQUEST)

    def test_pr249_last_tested_exact_head_has_all_three_successful_runs(self):
        pr = self.overlay["pr249"]
        self.assertEqual(pr["number"], 249)
        self.assertEqual(pr["head_tested_sha"], TESTED_HEAD)
        self.assertEqual(pr["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual([x["run_id"] for x in pr["exact_head_ci"]], TESTED_RUNS)
        self.assertTrue(all(x["head_sha"] == TESTED_HEAD and x["conclusion"] == "success" for x in pr["exact_head_ci"]))
        self.assertTrue(all(j["conclusion"] == "success" for j in pr["exact_head_ci"][2]["jobs"]))
        self.assertFalse(pr["product_e2e_pass"])
        self.assertFalse(pr["real_msix_transfer_performed"])

    def test_latest_append_head_is_not_misrepresented_as_tested(self):
        successor = self.overlay["successor"]
        self.assertEqual(successor["last_tested_head_sha"], TESTED_HEAD)
        self.assertEqual(successor["last_tested_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual(successor["head_before_snapshot"], "56bf5a94f82d5aceda67e6fc2949d46920817768")
        self.assertEqual(successor["current_head_ci_status"], "PENDING_AFTER_1144_SNAPSHOT_APPEND")
        self.assertEqual(self.overlay["snapshot_commit_ci_status"], "PENDING_AFTER_APPEND")

    def test_pr161_pr171_exact_heads_remain_offline_only(self):
        self.assertEqual(self.overlay["pr161"]["run_id"], 42712757936)
        self.assertEqual(self.overlay["pr161"]["exact_head_ci_status"], "SUCCESS_EXACT_COMMIT_SHA")
        self.assertEqual(self.overlay["pr171"]["run_id"], 44437197470)
        self.assertEqual(self.overlay["pr171"]["exact_head_ci_status"], "SUCCESS_EXACT_COMMIT_SHA")
        self.assertFalse(self.overlay["pr171"]["store_upload_dry_run_started"])

    def test_real_private_backlog_adapter_is_integrated_but_not_executed(self):
        self.assertTrue((ROOT / "scripts" / "private_msix_backlog_ingress.py").is_file())
        self.assertTrue((ROOT / "scripts" / "private_msix_backlog_pull.py").is_file())
        self.assertIn("private-backlog-custody.json", (ROOT / "all_auto" / "handoff_bridge.py").read_text(encoding="utf-8"))
        self.assertIn("local_private_backlog_refs", (ROOT / "scripts" / "local_checker_queue.py").read_text(encoding="utf-8"))
        p = self.overlay["private_backlog_transport"]
        self.assertFalse(p["approved_private_destination_identified"])
        self.assertFalse(p["destination_configured_or_verified"])
        self.assertFalse(p["real_local_msix_received"])
        self.assertFalse(p["remote_write_performed"])
        self.assertFalse(p["private_backlog_receipt"])
        self.assertTrue(p["dry_run_default"])
        self.assertTrue(p["apply_windows_only"])

    def test_fake_pr248_transport_is_not_duplicated(self):
        self.assertFalse((ROOT / "scripts" / "private_msix_ingress.py").exists())
        self.assertFalse((ROOT / "tests" / "test_private_msix_ingress_contract.py").exists())

    def test_factory_origin_route_remains_blocked_by_empty_read_only_token(self):
        f = self.overlay["factory_origin_route"]
        self.assertEqual(f["intake_run_id"], 46570735438)
        self.assertEqual(f["intake_job_id"], 142380954976)
        self.assertEqual(f["blocker"], "FACTORY_READ_TOKEN_EMPTY")
        self.assertEqual(f["processed_artifacts"], [])
        self.assertTrue(f["secrets_read_or_created"] is False)

    def test_focus_file_are_still_delivery_hold(self):
        self.assertEqual(self.overlay["products"]["focus"]["approved_identity_readback"], "404_NOT_FOUND")
        self.assertIsNone(self.overlay["products"]["focus"]["package_version"])
        self.assertEqual(self.overlay["products"]["file_integrity"]["approved_identity_readback"], "404_NOT_FOUND")
        self.assertIsNone(self.overlay["products"]["file_integrity"]["package_version"])
        self.assertEqual(self.overlay["products"]["file_integrity"]["source_freeze_owner"], "00")

    def test_signal_sprint_current_tuple_matches_frozen_source(self):
        s = self.overlay["signal_sprint_current"]
        self.assertEqual(s["source_sha"], SIGNAL_SOURCE)
        self.assertEqual(s["request_id"], SIGNAL_REQUEST)
        self.assertTrue(s["branch_head_matches_source"])
        self.assertFalse(s["identity_return_applied"])
        self.assertFalse(s["physical_windows_uia_pass"])
        self.assertIsNone(s["package_version"])
        self.assertFalse(s["real_msixvc"])
        self.assertFalse(s["product_acceptance"])

    def test_workflows_include_exact_head_snapshot_and_private_transport_tests(self):
        for name in ("e2e-artifact-custody.yml", "windows-e2e-transport-regression.yml"):
            text = (ROOT / ".github" / "workflows" / name).read_text(encoding="utf-8")
            self.assertIn("scripts/private_msix_backlog_ingress.py", text)
            self.assertIn("scripts/private_msix_backlog_pull.py", text)
            self.assertIn("test_private_msix_backlog_ingress.py", text)
            self.assertIn("test_private_msix_backlog_pull.py", text)
            self.assertIn(f"test_current_live_product_reconciliation_{STAMP}.py", text)

    def test_store_write_and_product_e2e_claims_remain_false(self):
        for key in ("store_submission_allowed", "certification_allowed", "publish_allowed"):
            self.assertFalse(self.overlay["safety"][key])
            self.assertFalse(self.queue["policy"][key])
        self.assertFalse(self.overlay["safety"]["partner_center_write_performed"])
        self.assertFalse(self.overlay["safety"]["store_write_performed"])
        self.assertFalse(self.overlay["safety"]["merge_performed"])
        self.assertFalse(self.overlay["safety"]["main_write_performed"])
        self.assertFalse(self.overlay["safety"]["release_write_performed"])
        self.assertFalse(self.overlay["safety"]["force_push_performed"])
        self.assertFalse(self.overlay["pr249"]["product_e2e_pass"])

if __name__ == "__main__":
    unittest.main()
