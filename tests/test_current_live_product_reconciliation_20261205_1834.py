import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OPS = ROOT / "ops"
STAMP = "20261205_1834"
KEY = "latest_execution_reconciliation_20261205_1834"
HEAD = "d8623bbf6264036857e949c24adb547331419398"
LEDGER_BLOB_SHA = "3234405170082cf88d0d5700c8d6cecb2c46cb48"
PREVIOUS_OVERLAY_BLOB_SHA = "dc9511deb0c9d79db72feb70d49f0b4209f96699"
PREVIOUS_QUEUE_BLOB_SHA = "c96a0bf68ff7b145f977350c7f4411d9fd701b7c"


def git_blob_sha(path):
    raw = path.read_bytes().replace(bytes((13, 10)), bytes((10,)))
    return hashlib.sha1(b"blob " + str(len(raw)).encode("ascii") + bytes((0,)) + raw).hexdigest()


class CurrentLiveProductReconciliation1834Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.overlay = json.loads((OPS / f"active_e2e_handoff_overlay_{STAMP}.json").read_text(encoding="utf-8"))
        cls.queue = json.loads((OPS / f"completion_rush_queue_{STAMP}.json").read_text(encoding="utf-8"))

    def test_append_only_chain_and_canonical_ledger_are_pinned(self):
        self.assertEqual(git_blob_sha(OPS / "active_e2e_handoff.json"), LEDGER_BLOB_SHA)
        self.assertEqual(git_blob_sha(OPS / "active_e2e_handoff_overlay_20261202_1937.json"), PREVIOUS_OVERLAY_BLOB_SHA)
        self.assertEqual(git_blob_sha(OPS / "completion_rush_queue_20261202_1937.json"), PREVIOUS_QUEUE_BLOB_SHA)
        self.assertEqual(self.overlay["canonical_ledger_parent"]["blob_sha"], LEDGER_BLOB_SHA)
        self.assertEqual(self.overlay["previous_overlay"]["blob_sha"], PREVIOUS_OVERLAY_BLOB_SHA)
        self.assertEqual(self.overlay["previous_queue"]["blob_sha"], PREVIOUS_QUEUE_BLOB_SHA)
        self.assertIs(self.overlay["canonical_ledger_parent"]["mutation_performed"], False)
        self.assertEqual(self.overlay["current_execution_reconciliation_key"], KEY)
        self.assertEqual(self.queue["current_execution_reconciliation_key"], KEY)
        self.assertEqual(self.overlay["status"], "HOLD")
        self.assertIs(self.overlay["e2e_pass"], False)
        self.assertEqual(self.queue["status"], "HOLD")

    def test_pr165_current_head_and_three_exact_head_ci_runs(self):
        pr = self.overlay["pr165"]
        self.assertEqual(pr["head_sha"], HEAD)
        self.assertEqual(pr["previous_observed_head_sha"], "0a3f664123bc468ca35f059d1caf4021cf154599")
        self.assertEqual(pr["previous_observed_head_compare"], {"status":"ahead","ahead_by":9,"behind_by":0,"total_commits":9})
        self.assertEqual(pr["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual([x["run_id"] for x in pr["exact_head_ci"]], [46866388108,46866388409,46866388146])
        self.assertTrue(all(x["head_sha"] == HEAD and x["conclusion"] == "success" for x in pr["exact_head_ci"]))
        self.assertTrue(all(x["artifact_count"] == 0 for x in pr["exact_head_ci"]))
        for field in ("real_product_msix_received","github_backlog_receipt","local_pull_receipt","local_checker_receipt","local_gui_install_receipt","local_windows_execution_receipt","signature_verified"):
            self.assertIs(pr[field], False)
        self.assertIs(pr["product_e2e_pass"], False)

    def test_pr161_and_pr171_exact_heads_are_not_product_e2e(self):
        p161, p171 = self.overlay["pr161"], self.overlay["pr171"]
        self.assertEqual(p161["head_sha"], "71d9c2125b6aed44a86ca1872d48ad19963f3e63")
        self.assertEqual(p161["run_id"], 42712757936)
        self.assertEqual(p161["run_head_sha"], p161["head_sha"])
        self.assertEqual(p161["conclusion"], "success")
        self.assertEqual(p171["head_sha"], "764721021f13be96364529650b44fb439770bac9")
        self.assertEqual(p171["run_id"], 44437197470)
        self.assertEqual(p171["run_head_sha"], p171["head_sha"])
        self.assertEqual(p171["conclusion"], "success")
        self.assertEqual(p171["eligible_fresh_unsold_products"], 0)
        self.assertIs(p171["store_upload_dry_run_started"], False)

    def test_focus_and_file_integrity_delivery_holds_are_not_promoted(self):
        focus, file = self.overlay["products"]["focus_session_desk"], self.overlay["products"]["file_integrity_ledger"]
        self.assertEqual(focus["source_pr"], 163)
        self.assertEqual(focus["source_sha"], "dd052a8bf91cb468a885f0d3109bdf86c08715b2")
        self.assertEqual(focus["request_id"], "app-focus-session-desk-dd052a8bf91c")
        self.assertIsNone(focus["package_version"])
        self.assertIs(focus["real_msix"], False)
        self.assertEqual(file["state"], "DELIVERY_HOLD")
        self.assertEqual(file["source_freeze_owner"], "00")
        self.assertIsNone(file["package_version"])
        self.assertIs(file["real_msix"], False)
        self.assertEqual(file["evidence_freshness"], "CARRIED_FORWARD_NOT_REVALIDATED_THIS_RUN")

    def test_version_transport_and_store_gates_remain_fail_closed(self):
        version = self.overlay["authoritative_version_discovery"]
        self.assertIsNone(version["focus"])
        self.assertIsNone(version["file_integrity"])
        self.assertIs(version["version_inferred"], False)
        self.assertIs(version["version_guessed"], False)
        self.assertEqual(self.overlay["transport"]["first_unconnected_segment_after_real_msix"], "LOCAL_MSIX_TO_PRIVATE_GITHUB_BACKLOG")
        self.assertIs(self.overlay["transport"]["private_destination_configured"], False)
        self.assertIs(self.overlay["transport"]["verified_self_hosted_runner"], False)
        store = self.overlay["store_upload_test"]
        self.assertEqual(store["eligible_fresh_unsold_products"], 0)
        self.assertIs(store["store_submission_allowed"], False)
        for key in ("store_submission_allowed","certification_allowed","publish_allowed","merge_performed","force_push_performed","partner_center_write_performed","private_backlog_remote_write_performed"):
            self.assertIs(self.overlay["safety"][key], False)


if __name__ == "__main__":
    unittest.main()
