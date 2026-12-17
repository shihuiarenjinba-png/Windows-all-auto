import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OPS = ROOT / "ops"
STAMP = "20261207_0840"
KEY = "latest_execution_reconciliation_20261207_0840"
OVERLAY_BLOB_SHA = "e2e11df6a57f22906cf114d3afa025abdfc08baa"
QUEUE_BLOB_SHA = "a60ad83ed1381c64a628bc8c16477f99773a8c2b"
CANONICAL_LEDGER_BLOB_SHA = "3234405170082cf88d0d5700c8d6cecb2c46cb48"
PR165_HEAD = "8d601ac0665021bf85fa3fb0b4eaa7da951c1da8"


def git_blob_sha(path):
    raw = path.read_bytes().replace(bytes((13, 10)), bytes((10,)))
    return hashlib.sha1(b"blob " + str(len(raw)).encode("ascii") + bytes((0,)) + raw).hexdigest()


class CurrentLiveProductReconciliation0840Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.overlay = json.loads((OPS / f"active_e2e_handoff_overlay_{STAMP}.json").read_text(encoding="utf-8"))
        cls.queue = json.loads((OPS / f"completion_rush_queue_{STAMP}.json").read_text(encoding="utf-8"))

    def test_append_only_chain_and_canonical_ledger_are_pinned(self):
        self.assertEqual(git_blob_sha(OPS / f"active_e2e_handoff_overlay_{STAMP}.json"), OVERLAY_BLOB_SHA)
        self.assertEqual(git_blob_sha(OPS / f"completion_rush_queue_{STAMP}.json"), QUEUE_BLOB_SHA)
        self.assertEqual(self.overlay["canonical_ledger_parent"]["blob_sha"], CANONICAL_LEDGER_BLOB_SHA)
        self.assertIs(self.overlay["canonical_ledger_parent"]["mutation_performed"], False)
        self.assertEqual(self.overlay["current_execution_reconciliation_key"], KEY)
        self.assertEqual(self.queue["current_execution_reconciliation_key"], KEY)
        self.assertEqual(self.overlay["status"], "HOLD")
        self.assertIs(self.overlay["e2e_pass"], False)
        self.assertEqual(self.queue["status"], "HOLD")

    def test_current_pr165_exact_head_ci_is_successful_but_emits_no_artifacts(self):
        pr = self.overlay["pr165"]
        self.assertEqual(pr["head_sha"], PR165_HEAD)
        self.assertEqual(pr["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual([x["run_id"] for x in pr["exact_head_ci"]], [47572159054, 47572159029, 47572159015])
        self.assertTrue(all(x["head_sha"] == PR165_HEAD and x["conclusion"] == "success" for x in pr["exact_head_ci"]))
        self.assertTrue(all(x["artifact_count"] == 0 for x in pr["exact_head_ci"]))
        for field in ("real_product_msix_received", "github_backlog_receipt", "local_pull_receipt",
                      "local_checker_receipt", "local_gui_install_receipt", "local_windows_execution_receipt",
                      "signature_verified"):
            self.assertIs(pr[field], False)
        self.assertIs(pr["product_e2e_pass"], False)

    def test_pr161_and_pr171_remain_contract_only(self):
        p161, p171 = self.overlay["pr161"], self.overlay["pr171"]
        self.assertEqual(p161["head_sha"], "71d9c2125b6aed44a86ca1872d48ad19963f3e63")
        self.assertEqual(p171["head_sha"], "764721021f13be96364529650b44fb439770bac9")
        self.assertEqual(p171["eligible_fresh_unsold_products"], 0)
        self.assertIs(p171["store_upload_dry_run_started"], False)

    def test_product_blockers_are_not_inferred_or_reassigned(self):
        focus = self.overlay["products"]["focus_session_desk"]
        file = self.overlay["products"]["file_integrity_ledger"]
        self.assertEqual(focus["evidence_freshness"], "CARRIED_FORWARD_FROM_20261206_0634_NOT_REVALIDATED_THIS_RUN")
        self.assertEqual(focus["source_sha"], "dd052a8bf91cb468a885f0d3109bdf86c08715b2")
        self.assertIsNone(focus["authoritative_four_part_version"])
        self.assertIs(focus["real_msix"], False)
        self.assertEqual(focus["assets_owner"], "00")
        self.assertEqual(file["evidence_freshness"], "CARRIED_FORWARD_FROM_20261206_0634_NOT_REVALIDATED_THIS_RUN")
        self.assertEqual(file["source_request_freeze_owner"], "00")
        self.assertIsNone(file["authoritative_four_part_version"])
        self.assertIs(file["real_msix"], False)
        self.assertEqual(file["assets_owner"], "00")

    def test_transport_and_store_gates_fail_closed(self):
        transport = self.overlay["transport"]
        self.assertEqual(transport["first_unconnected_segment_after_real_msix"], "LOCAL_MSIX_TO_PRIVATE_GITHUB_BACKLOG")
        self.assertIs(transport["approved_private_destination"], False)
        self.assertIs(transport["verified_self_hosted_runner"], False)
        store = self.overlay["store_upload_test"]
        self.assertEqual((store["total"], store["dry_run_done"], store["draft_saved"], store["hold"], store["unknown"], store["error"]),
                         (2, 0, 0, 2, 0, 0))
        for key in ("store_submission_allowed", "certification_allowed", "publish_allowed"):
            self.assertIs(store[key], False)
        self.assertIs(self.overlay["safety"]["merge_performed"], False)
        self.assertIs(self.overlay["safety"]["force_push_performed"], False)


if __name__ == "__main__":
    unittest.main()
