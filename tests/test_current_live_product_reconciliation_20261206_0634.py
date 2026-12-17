import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OPS = ROOT / "ops"
STAMP = "20261206_0634"
KEY = "latest_execution_reconciliation_20261206_0634"
OBSERVED_PR165_HEAD = "aa78f9f0966753bf84cc8e6e5b2a87b9c14bedd5"
LEDGER_BLOB_SHA = "3234405170082cf88d0d5700c8d6cecb2c46cb48"
PREVIOUS_OVERLAY_BLOB_SHA = "7683676385ca6b44e54a681a3304653a6324482d"
PREVIOUS_QUEUE_BLOB_SHA = "507f35225c1fabe20a677e3c2233b9db171beda6"
OVERLAY_BLOB_SHA = "82d3f0f547c566538c51973f4cc47704690c046b"
QUEUE_BLOB_SHA = "ce3dbd24bb0b06f470cc5f6caa2eb9f716b3ea4b"


def git_blob_sha(path):
    raw = path.read_bytes().replace(bytes((13, 10)), bytes((10,)))
    return hashlib.sha1(b"blob " + str(len(raw)).encode("ascii") + bytes((0,)) + raw).hexdigest()


class CurrentLiveProductReconciliation0634Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.overlay = json.loads((OPS / f"active_e2e_handoff_overlay_{STAMP}.json").read_text(encoding="utf-8"))
        cls.queue = json.loads((OPS / f"completion_rush_queue_{STAMP}.json").read_text(encoding="utf-8"))

    def test_append_only_chain_pins_canonical_and_previous_evidence(self):
        self.assertEqual(git_blob_sha(OPS / "active_e2e_handoff.json"), LEDGER_BLOB_SHA)
        self.assertEqual(git_blob_sha(OPS / "active_e2e_handoff_overlay_20261205_1834.json"), PREVIOUS_OVERLAY_BLOB_SHA)
        self.assertEqual(git_blob_sha(OPS / "completion_rush_queue_20261205_1834.json"), PREVIOUS_QUEUE_BLOB_SHA)
        self.assertEqual(git_blob_sha(OPS / f"active_e2e_handoff_overlay_{STAMP}.json"), OVERLAY_BLOB_SHA)
        self.assertEqual(git_blob_sha(OPS / f"completion_rush_queue_{STAMP}.json"), QUEUE_BLOB_SHA)
        self.assertEqual(self.overlay["canonical_ledger_parent"]["blob_sha"], LEDGER_BLOB_SHA)
        self.assertIs(self.overlay["canonical_ledger_parent"]["mutation_performed"], False)
        self.assertEqual(self.overlay["current_execution_reconciliation_key"], KEY)
        self.assertEqual(self.queue["current_execution_reconciliation_key"], KEY)
        self.assertEqual(self.overlay["status"], "HOLD")
        self.assertIs(self.overlay["e2e_pass"], False)
        self.assertEqual(self.queue["status"], "HOLD")

    def test_pr165_latest_observed_head_has_three_successful_zero_artifact_runs(self):
        pr = self.overlay["pr165"]
        self.assertEqual(pr["head_sha"], OBSERVED_PR165_HEAD)
        self.assertEqual(pr["compare_from_previous_observation"], {
            "status": "ahead", "ahead_by": 3, "behind_by": 0, "total_commits": 3
        })
        self.assertEqual(pr["current_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual([x["run_id"] for x in pr["exact_head_ci"]], [47505201220, 47505201246, 47505201215])
        self.assertTrue(all(x["head_sha"] == OBSERVED_PR165_HEAD and x["conclusion"] == "success" for x in pr["exact_head_ci"]))
        self.assertTrue(all(x["artifact_count"] == 0 for x in pr["exact_head_ci"]))
        for field in ("real_product_msix_received", "github_backlog_receipt", "local_pull_receipt",
                      "local_checker_receipt", "local_gui_install_receipt", "local_windows_execution_receipt",
                      "signature_verified"):
            self.assertIs(pr[field], False)
        self.assertIs(pr["product_e2e_pass"], False)

    def test_pr161_pr171_are_only_historical_contract_evidence(self):
        p161, p171 = self.overlay["pr161"], self.overlay["pr171"]
        self.assertEqual(p161["head_sha"], "71d9c2125b6aed44a86ca1872d48ad19963f3e63")
        self.assertEqual(p161["run_id"], 42712757936)
        self.assertEqual(p161["conclusion"], "success")
        self.assertEqual(p171["head_sha"], "764721021f13be96364529650b44fb439770bac9")
        self.assertEqual(p171["run_id"], 44437197470)
        self.assertEqual(p171["conclusion"], "success")
        self.assertEqual(p171["eligible_fresh_unsold_products"], 0)
        self.assertIs(p171["store_upload_dry_run_started"], False)

    def test_focus_file_identity_version_and_asset_ownership_remain_held(self):
        focus, file = self.overlay["products"]["focus_session_desk"], self.overlay["products"]["file_integrity_ledger"]
        self.assertEqual((focus["source_pr"], focus["source_sha"], focus["request_id"]),
                         (163, "dd052a8bf91cb468a885f0d3109bdf86c08715b2", "app-focus-session-desk-dd052a8bf91c"))
        self.assertEqual(focus["current_source_identity"], "NOT_COLLECTED__APPROVED_IDENTITY_FILE_ABSENT")
        self.assertIsNone(focus["package_version"])
        self.assertIs(focus["real_msix"], False)
        self.assertEqual(focus["assets_owner"], "00")
        self.assertEqual(file["source_freeze_owner"], "00")
        self.assertEqual(file["source_freeze_status"], "PENDING_OWNER_00_LINEAGE_MATRIX_AND_SINGLE_SOURCE_REQUEST_TUPLE")
        self.assertEqual(file["current_source_identity"], "404_NOT_FOUND_ON_REVIEWED_CANDIDATE")
        self.assertIsNone(file["package_version"])
        self.assertIs(file["real_msix"], False)
        self.assertEqual(file["assets_owner"], "00")

    def test_version_transport_and_store_gates_fail_closed(self):
        version = self.overlay["authoritative_version_discovery"]
        self.assertIsNone(version["focus"])
        self.assertIsNone(version["file_integrity"])
        self.assertIs(version["version_inferred"], False)
        self.assertIs(version["version_guessed"], False)
        transport = self.overlay["transport"]
        self.assertEqual(transport["first_unconnected_segment_after_real_msix"], "LOCAL_MSIX_TO_PRIVATE_GITHUB_BACKLOG")
        self.assertIs(transport["private_destination_configured"], False)
        self.assertIs(transport["verified_self_hosted_runner"], False)
        store = self.overlay["store_upload_test"]
        self.assertEqual(store["eligible_fresh_unsold_products"], 0)
        self.assertEqual((store["total"], store["dry_run_done"], store["draft_saved"], store["hold"], store["unknown"], store["error"]),
                         (2, 0, 0, 2, 0, 0))
        self.assertIs(store["store_submission_allowed"], False)
        for key in ("store_submission_allowed", "certification_allowed", "publish_allowed",
                    "merge_performed", "force_push_performed", "partner_center_write_performed",
                    "private_backlog_remote_write_performed"):
            self.assertIs(self.overlay["safety"][key], False)


if __name__ == "__main__":
    unittest.main()
