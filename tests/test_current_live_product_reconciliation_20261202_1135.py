import hashlib
import json
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
STAMP = "20261202_1135"
OVERLAY_PATH = ROOT / "ops" / f"active_e2e_handoff_overlay_{STAMP}.json"
QUEUE_PATH = ROOT / "ops" / f"completion_rush_queue_{STAMP}.json"
CANONICAL_LEDGER = ROOT / "ops" / "active_e2e_handoff.json"
CANONICAL_BLOB_SHA = "3234405170082cf88d0d5700c8d6cecb2c46cb48"
PR165_HEAD = "96aa1c5bc2604ed919a30315d67e4c305c1325e3"
PR165_RUNS = [46789420218, 46789420238, 46789420534]
SIGNAL_SOURCE = "1a349faa41663c417c40710140a4d50c79b62b78"
SIGNAL_REQUEST = "game-signal-sprint-1a349faa41663c417c40710140a4d50c79b62b78"


def git_blob_sha(raw):
    return hashlib.sha1(
        b"blob " + str(len(raw)).encode("ascii") + b"\\0" + raw
    ).hexdigest()


class CurrentLiveProductAndTransportReconciliation1135Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.overlay = json.loads(OVERLAY_PATH.read_text(encoding="utf-8"))
        cls.queue = json.loads(QUEUE_PATH.read_text(encoding="utf-8"))
        cls.ledger_bytes = CANONICAL_LEDGER.read_bytes()
        cls.ledger = json.loads(cls.ledger_bytes.decode("utf-8-sig"))

    def test_canonical_ledger_is_unchanged_and_historical_pointer_is_preserved(self):
        normalized = self.ledger_bytes.replace(b"\\r\\n", b"\\n")
        self.assertEqual(git_blob_sha(normalized), CANONICAL_BLOB_SHA)
        self.assertEqual(self.overlay["canonical_ledger_parent"]["blob_sha"], CANONICAL_BLOB_SHA)
        self.assertFalse(self.overlay["canonical_ledger_parent"]["mutation_performed"])
        self.assertEqual(
            self.ledger["active_product_pointer_status"],
            "HISTORICAL_RECORD_ONLY__NO_ACTIVE_REQUEST_POINTER__USE_PRIORITY_QUEUE",
        )
        self.assertIsNone(self.ledger["current_active_product"])
        self.assertTrue(self.ledger["active_product_is_historical"])
        self.assertTrue(self.overlay["canonical_pointer_reconciliation"]["historical_active_product_preserved"])

    def test_pr165_exact_head_and_all_three_ci_runs_are_reconciled(self):
        pr = self.overlay["pr165"]
        self.assertEqual(pr["head_sha"], PR165_HEAD)
        self.assertEqual(pr["exact_head_ci_run_ids"], PR165_RUNS)
        self.assertEqual(pr["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertTrue(all(run["conclusion"] == "success" and run["head_sha"] == PR165_HEAD for run in pr["exact_head_ci"]))
        self.assertFalse(pr["product_e2e_pass"])
        self.assertFalse(pr["real_product_msix_received"])
        self.assertFalse(pr["github_backlog_receipt"])

    def test_pr161_and_pr171_current_exact_heads_remain_offline_only(self):
        self.assertEqual(self.overlay["pr161"]["head_sha"], "71d9c2125b6aed44a86ca1872d48ad19963f3e63")
        self.assertEqual(self.overlay["pr161"]["run_id"], 42712757936)
        self.assertEqual(self.overlay["pr161"]["exact_head_ci_status"], "SUCCESS_EXACT_COMMIT_SHA")
        self.assertEqual(self.overlay["pr171"]["head_sha"], "764721021f13be96364529650b44fb439770bac9")
        self.assertEqual(self.overlay["pr171"]["run_id"], 44437197470)
        self.assertFalse(self.overlay["pr171"]["store_upload_dry_run_started"])

    def test_private_backlog_adapter_is_present_but_no_live_destination_or_upload(self):
        ingress = ROOT / "scripts" / "private_msix_backlog_ingress.py"
        pull = ROOT / "scripts" / "private_msix_backlog_pull.py"
        self.assertTrue(ingress.is_file())
        self.assertTrue(pull.is_file())
        self.assertIn("private-backlog-custody.json", (ROOT / "all_auto" / "handoff_bridge.py").read_text(encoding="utf-8"))
        self.assertIn("local_private_backlog_refs", (ROOT / "scripts" / "local_checker_queue.py").read_text(encoding="utf-8"))
        private = self.overlay["private_backlog_transport"]
        self.assertFalse(private["approved_private_destination_identified"])
        self.assertFalse(private["destination_configured_or_verified"])
        self.assertFalse(private["real_local_msix_received"])
        self.assertFalse(private["remote_write_performed"])
        self.assertFalse(private["private_backlog_receipt"])
        self.assertTrue(private["dry_run_default"])
        self.assertTrue(private["apply_windows_only"])

    def test_pr248_fake_transport_is_not_duplicated(self):
        self.assertFalse((ROOT / "scripts" / "private_msix_ingress.py").exists())
        self.assertFalse((ROOT / "tests" / "test_private_msix_ingress_contract.py").exists())
        self.assertIn("optional", (ROOT / "docs" / "PRIVATE_MSIX_BACKLOG_INGRESS.md").read_text(encoding="utf-8").lower())

    def test_factory_origin_route_blocker_is_exact_and_not_hidden(self):
        factory = self.overlay["factory_origin_route"]
        self.assertTrue(factory["existing_route_implemented"])
        self.assertEqual(factory["intake_run_id"], 46570735438)
        self.assertEqual(factory["intake_job_id"], 142380954976)
        self.assertEqual(factory["blocker"], "FACTORY_READ_TOKEN_EMPTY")
        self.assertEqual(factory["processed_artifacts"], [])
        self.assertTrue(factory["no_secret_read_or_created"])
        self.assertEqual(factory["producer_bundle_gap"]["owner_00_producer_contract_pr"], 144)

    def test_focus_and_file_integrity_remain_delivery_hold(self):
        focus = self.overlay["products"]["focus_session_desk"]
        file_lane = self.overlay["products"]["file_integrity_ledger"]
        self.assertEqual(focus["source_sha"], "dd052a8bf91cb468a885f0d3109bdf86c08715b2")
        self.assertEqual(focus["approved_identity_readback"], "404_NOT_FOUND")
        self.assertIsNone(focus["authoritative_four_part_version"])
        self.assertFalse(focus["real_msix"])
        self.assertEqual(file_lane["candidate_source_sha"], "632d68e490cdc7ef4eaff90791c4411015c9d47d")
        self.assertEqual(file_lane["current_source_approved_identity_readback"], "404_NOT_FOUND")
        self.assertIsNone(file_lane["authoritative_four_part_version"])
        self.assertFalse(file_lane["real_msix"])
        self.assertEqual(file_lane["source_freeze_owner"], "00")

    def test_signal_sprint_current_live_tuple_matches_frozen_source(self):
        signal = self.overlay["signal_sprint_current"]
        self.assertEqual(signal["source_branch"], "codex/signal-sprint-frozen-source-ref-20261124")
        self.assertEqual(signal["source_sha"], SIGNAL_SOURCE)
        self.assertEqual(signal["source_branch_head_sha"], SIGNAL_SOURCE)
        self.assertTrue(signal["source_branch_head_matches_pinned_source"])
        self.assertEqual(signal["request_id"], SIGNAL_REQUEST)
        self.assertEqual(signal["registration_type"], "GDK_GAME")
        self.assertFalse(signal["identity_return_applied"])
        self.assertFalse(signal["physical_windows_uia_pass"])
        self.assertIsNone(signal["package_version"])
        self.assertFalse(signal["real_msixvc"])
        live = self.ledger["current_signal_sprint_live_20261125"]
        self.assertEqual(live["current_candidate_source_sha"], SIGNAL_SOURCE)
        self.assertEqual(live["current_request_id"], SIGNAL_REQUEST)

    def test_workflows_run_both_private_transport_tests_and_snapshot_regressions(self):
        for name in ("e2e-artifact-custody.yml", "windows-e2e-transport-regression.yml"):
            workflow = (ROOT / ".github" / "workflows" / name).read_text(encoding="utf-8")
            self.assertIn("scripts/private_msix_backlog_ingress.py", workflow)
            self.assertIn("scripts/private_msix_backlog_pull.py", workflow)
            self.assertIn("test_private_msix_backlog_ingress.py", workflow)
            self.assertIn("test_private_msix_backlog_pull.py", workflow)
            self.assertIn(f"test_current_live_product_reconciliation_{STAMP}.py", workflow)

    def test_all_store_and_write_permissions_remain_false(self):
        for key in ("store_submission_allowed", "certification_allowed", "publish_allowed"):
            self.assertFalse(self.overlay["safety"][key])
            self.assertFalse(self.queue["policy"][key])
        self.assertFalse(self.overlay["safety"]["partner_center_write_performed"])
        self.assertFalse(self.overlay["safety"]["store_write_performed"])
        self.assertFalse(self.overlay["safety"]["merge_performed"])
        self.assertFalse(self.overlay["safety"]["main_write_performed"])
        self.assertFalse(self.overlay["safety"]["release_write_performed"])
        self.assertFalse(self.overlay["safety"]["force_push_performed"])
        self.assertFalse(self.overlay["safety"]["secrets_read"])


if __name__ == "__main__":
    unittest.main()
