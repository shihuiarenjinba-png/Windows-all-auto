"""Current exact-head reconciliation for the 2026-11-29 19:50 JST Windows E2E run."""
import hashlib
import json
import subprocess
import unittest

EXPECTED_LEDGER_BYTES = 2521601
EXPECTED_LEDGER_BLOB = "18f23050b11ffff667110162dcee21a7d53b0694"
KEY = "latest_execution_reconciliation_20261129_1950"
PR165_HEAD = "e98928b9e4fcbb2caea9d22d6a0eac669636259a"
PR227_CODE_HEAD = "ebda8b0bb9e23b69d3723d798955896e859d346c"
PR227_RUNS = [46253360899, 46253360949, 46253360948]


class CurrentWindowsE2EReconciliationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = subprocess.run(["git", "show", "HEAD:ops/active_e2e_handoff.json"], check=True, stdout=subprocess.PIPE).stdout
        cls.ledger = json.loads(cls.raw.decode("utf-8"))
        cls.obs = cls.ledger[KEY]
        with open("ops/active_e2e_handoff_overlay_20261129_1950.json", encoding="utf-8") as stream:
            cls.overlay = json.load(stream)
        with open("ops/completion_rush_queue_20261129_1950.json", encoding="utf-8") as stream:
            cls.queue = json.load(stream)

    def test_canonical_ledger_append_only_pointer_and_blob(self):
        actual = hashlib.sha1(b"blob " + str(len(self.raw)).encode("ascii") + bytes([0]) + self.raw).hexdigest()
        self.assertEqual(len(self.raw), EXPECTED_LEDGER_BYTES)
        self.assertEqual(actual, EXPECTED_LEDGER_BLOB)
        self.assertEqual(self.ledger["updated_at_utc"], "2026-11-29T10:55:07Z")
        self.assertEqual(self.ledger["latest_execution_reconciliation_key"], KEY)
        self.assertEqual(self.ledger["latest_execution_reconciliation_key_20261129_1950"], KEY)
        self.assertIn("latest_execution_reconciliation_20261129_1554", self.ledger)
        self.assertEqual(self.ledger["e2e_status"], "HOLD")
        self.assertFalse(self.ledger["e2e_pass"])
        self.assertTrue(self.obs["canonical_ledger_reconciliation"]["historical_entries_preserved"])
        self.assertEqual(self.obs["canonical_ledger_reconciliation"]["previous_ledger_blob_sha"], "8356db3183a3b649821e1e0ec088d11b7514efa6")
        self.assertEqual(self.obs["canonical_ledger_reconciliation"]["previous_ledger_commit_sha"], "858d82504b4704d4a5bf5532d3352c22afe1ddec")

    def test_pr165_and_pr227_exact_head_ci(self):
        p = self.obs["pr165"]
        self.assertEqual(p["head_sha"], PR165_HEAD)
        self.assertEqual(p["head_ahead_by"], 416)
        self.assertEqual(p["head_behind_by"], 0)
        self.assertEqual(p["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual([x["run_id"] for x in p["exact_head_ci"]], [46236562485, 46236562500, 46236562487])
        self.assertFalse(p["product_source_paths_changed_since_product_code_head"])
        self.assertEqual(p["product_e2e_status"], "HOLD")
        for field in ("real_msix", "github_backlog_receipt", "local_pull_receipt", "local_checker_receipt", "local_gui_install_receipt"):
            self.assertFalse(p[field])
        r = self.obs["pr227"]
        self.assertEqual(r["verified_code_head_sha"], PR227_CODE_HEAD)
        self.assertEqual(r["parent_head_sha"], PR165_HEAD)
        self.assertEqual(r["compare_to_parent"]["ahead_by"], 1)
        self.assertEqual(r["compare_to_parent"]["behind_by"], 0)
        self.assertEqual([x["run_id"] for x in r["exact_head_ci"]], PR227_RUNS)
        self.assertTrue(all(x["exact_head_checkout"] and x["conclusion"] == "success" for x in r["exact_head_ci"]))
        self.assertFalse(r["product_package_received"])
        self.assertFalse(r["product_e2e_pass"])

    def test_stale_sibling_branches_not_blindly_integrated(self):
        d = self.obs["stale_sibling_branch_comparisons"]
        self.assertEqual((d["pr223"]["ahead_by"],d["pr223"]["behind_by"]),(8,43))
        self.assertEqual((d["pr225"]["ahead_by"],d["pr225"]["behind_by"]),(13,43))
        self.assertEqual((d["pr226"]["ahead_by"],d["pr226"]["behind_by"]),(22,43))
        self.assertIn("SELECTIVE_FILE_RECONCILIATION",d["restack_method"])

    def test_focus_current_source_and_missing_exe_bytes(self):
        f=self.obs["products"]["focus_session_desk"]
        self.assertEqual(f["current_source_sha"],"b6b69464a9c7450489338bc7542fd22cf190ed42")
        self.assertEqual(f["historical_canonical_pointer_source_sha"],"fb6293839bc7b0bbff0a6d1d3c04e2f8f5942e79")
        self.assertEqual(f["tracked_identity_source_sha"],"8b00bc4e90828c4282463826873aa8dfd2eb93f4")
        self.assertFalse(f["current_source_official_identity_return_received"])
        self.assertIsNone(f["authoritative_four_part_package_version"])
        self.assertFalse(f["gui_artifact"]["exe_bytes_present"])
        self.assertEqual(f["store_assets_owner"],"00")
        self.assertFalse(f["real_msix"])
        self.assertEqual(f["market_fit_score"],47)
        self.assertFalse(f["sale_ready"])

    def test_file_pr115_current_and_pr154_preidentity_qa_only(self):
        f=self.obs["products"]["file_integrity_ledger"]
        self.assertEqual(f["current_source_sha"],"33d612be2774ac155ea3d85289ec5cb7981c81c1")
        self.assertEqual(f["current_source_identity_readback"],"404_NOT_FOUND")
        self.assertFalse(f["current_source_approved_identity_present"])
        self.assertIsNone(f["authoritative_four_part_package_version"])
        self.assertEqual(f["pr95_pr115_compare"],"DIVERGED_2_AHEAD_2_BEHIND")
        q=f["qa_only_branch"]
        self.assertEqual(q["request_id"],"app-file-integrity-ledger-0e347a9028ea")
        self.assertEqual(q["source_sha"],"0e347a9028ea9d760030be5670358de295fe1f83")
        self.assertEqual(q["request_artifact_id"],15302390543)
        self.assertEqual(q["gui_artifact_id"],15302112083)
        self.assertEqual(q["qa_exe_bytes"],11493518)
        self.assertEqual(q["qa_exe_sha256"],"1203412081df89d10564f049e214c03ff1d12d3417042f00b67c93f561e1d787")
        self.assertEqual(q["package_status"],"NOT_BUILT")
        self.assertIsNone(q["package_version"])
        self.assertFalse(q["eligible_for_real_msix_transport"])
        self.assertEqual(f["market_fit_score"],60)
        self.assertFalse(f["sale_ready"])

    def test_prism_signal_and_no_secret_identity_boundaries(self):
        p=self.obs["products"]["prism_route_3d"]
        self.assertEqual(p["current_source_sha"],"b03ce7b16c3f75c04fe20fdda224c45849eeba0d")
        self.assertEqual(p["historical_identity_source_sha"],"15fdcb52e46e35e6de8e87c55af99719c21e09b9")
        self.assertFalse(p["old_identity_cas_reuse_allowed"])
        self.assertEqual(p["current_source_identity_rebind"],"HOLD")
        s=self.obs["products"]["signal_sprint"]
        self.assertEqual(s["current_source_sha"],"1a349faa41663c417c40710140a4d50c79b62b78")
        self.assertEqual(s["historical_canonical_active_product_source_sha"],"c058cbf7fe38e02d929c67d047d717ff74bd522e")
        self.assertEqual(s["packaging_family"],"GDK_GAME")
        self.assertFalse(s["msixvc"])
        intake=self.obs["no_secret_identity_intake"]
        self.assertEqual(intake["status"],"NOT_IMPLEMENTED")
        self.assertTrue(intake["cloud_workflow_uses_github_secret"])
        self.assertFalse(intake["secret_created_or_read"])

    def test_transport_contract_is_synthetic_only(self):
        t=self.obs["transport_contract"]
        self.assertEqual(t["status"],"PASS_FAIL_CLOSED_CONSUMER_CONTRACT__SYNTHETIC_FIXTURES_ONLY")
        self.assertTrue(t["queue_artifact_run_head_and_archive_digest_verification"])
        self.assertTrue(t["cross_origin_authorization_proxy_authorization_cookie_stripping"])
        self.assertTrue(t["local_pull_create_only_idempotent_custody_receipt"])
        self.assertTrue(t["checker_requires_matching_local_custody_receipt"])
        self.assertFalse(t["product_package_received"])
        self.assertFalse(t["signature_verified"])
        self.assertFalse(t["product_e2e_pass"])

    def test_local_code_sync_and_store_authority_remain_closed(self):
        local=self.obs["local_code_sync_receipt_status"]
        self.assertEqual(local["status"],"NOT_OBSERVED__NO_USER_PC_RECEIPT_IN_CURRENT_RUN")
        self.assertFalse(local["cloud_ci_promoted_to_local_pass"])
        store=self.obs["store_upload_test_eligibility"]
        self.assertEqual(store["eligible_fresh_unsold_products"],0)
        self.assertFalse(store["dry_run_started"])
        self.assertFalse(store["live_started"])
        self.assertEqual(store["hold"],2)
        for field in ("store_submission_allowed","certification_allowed","publish_allowed","merge_allowed","force_push_allowed"):
            self.assertFalse(self.ledger[field])
        for field in ("partner_center_write","identity_write","version_write","repositories_12_24_touched","png_generation_or_modification","product_source_changed"):
            self.assertFalse(self.obs["safety"][field])

    def test_overlay_queue_and_canonical_snapshot_agree(self):
        self.assertEqual(self.overlay["canonical_ledger_reconciliation"]["new_ledger_blob_sha"],EXPECTED_LEDGER_BLOB)
        self.assertEqual(self.queue["source_observation"]["canonical_ledger_blob_sha"],EXPECTED_LEDGER_BLOB)
        self.assertFalse(self.queue["new_product_generation_allowed"])
        self.assertEqual(self.queue["priority"][0]["product"],"Focus Session Desk")
        self.assertEqual(self.queue["priority"][1]["product"],"File Integrity Ledger")
        self.assertFalse(self.queue["guardrails"]["store_submission_allowed"])
        self.assertFalse(self.queue["guardrails"]["certification_allowed"])
        self.assertFalse(self.queue["guardrails"]["publish_allowed"])


if __name__ == "__main__":
    unittest.main()
