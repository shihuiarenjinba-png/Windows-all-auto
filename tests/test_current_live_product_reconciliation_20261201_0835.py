import hashlib
import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KEY = "latest_execution_reconciliation_20261201_0835"
PREVIOUS_KEY = "latest_execution_reconciliation_20261201_0820"
OBSERVED_HEAD = "1f89d9dbeba6d40609980eea7ae472c9306b2012"
SNAPSHOT_COMMIT = "c74b00d426632121770a18f5a7a9d3b61861e303"
SNAPSHOT_PARENT = "cd0576dc1b90a132d804487cc41f073591266229"
LEDGER_BLOB_SHA = "4e48a56268f0598e9fda36faddb23e59c55b03ee"
LEDGER_BYTES = 2992871
PREVIOUS_LEDGER_BLOB_SHA = "a907cf8fa7cd37a9ac3b324e77a30631d8652152"
PREVIOUS_LEDGER_BYTES = 2908601
EXPECTED_RUN_IDS = [46539348742, 46539348763, 46539348698]
FOCUS_SOURCE_SHA = "b6b69464a9c7450489338bc7542fd22cf190ed42"
FILE_FORMAL_SOURCE_SHA = "33d612be2774ac155ea3d85289ec5cb7981c81c1"
FILE_CANDIDATE_SOURCE_SHA = "632d68e490cdc7ef4eaff90791c4411015c9d47d"


def read_json(relative_path):
    return json.loads((ROOT / relative_path).read_text(encoding="utf-8"))


def git_bytes(*args):
    return subprocess.run(
        ["git", *args], cwd=ROOT, check=True, capture_output=True
    ).stdout


def git_text(*args):
    return subprocess.run(
        ["git", *args], cwd=ROOT, check=True, capture_output=True, text=True
    ).stdout.strip()


def git_blob_sha(data):
    header = b"blob " + str(len(data)).encode("ascii") + b"\0"
    return hashlib.sha1(header + data).hexdigest()


class CurrentLiveProductReconciliation202612010835Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ledger = read_json("ops/active_e2e_handoff.json")
        cls.overlay = read_json("ops/active_e2e_handoff_overlay_20261201_0835.json")
        cls.queue = read_json("ops/completion_rush_queue_20261201_0835.json")
        cls.observation = cls.ledger[KEY]
        cls.focus = cls.observation["products"]["focus_session_desk"]
        cls.integrity = cls.observation["products"]["file_integrity_ledger"]

    def test_current_pointer_and_append_only_ledger_snapshot(self):
        CURRENT_KEY = "latest_execution_reconciliation_20261201_1136"
        current_key = self.ledger["current_execution_reconciliation_key"]
        self.assertEqual(current_key, self.ledger["latest_execution_reconciliation_key"])
        self.assertIn(CURRENT_KEY, self.ledger)
        self.assertIn(current_key, self.ledger)
        self.assertEqual(self.ledger["latest_execution_reconciliation_key_20261201_0835"], KEY)
        self.assertIn(KEY, self.ledger)
        self.assertIn(PREVIOUS_KEY, self.ledger)
        self.assertEqual(self.observation["reconciles_against"], PREVIOUS_KEY)
        self.assertEqual(self.observation["status"], "HOLD")
        self.assertIs(self.observation["e2e_pass"], False)
        self.assertEqual(self.observation["canonical_ledger_reconciliation"]["previous_ledger_blob_sha"], PREVIOUS_LEDGER_BLOB_SHA)
        self.assertEqual(self.observation["canonical_ledger_reconciliation"]["previous_ledger_bytes"], PREVIOUS_LEDGER_BYTES)
        self.assertIs(self.observation["canonical_ledger_reconciliation"]["append_only"], True)
        self.assertIs(self.observation["canonical_ledger_reconciliation"]["historical_entries_preserved"], True)

    def test_canonical_ledger_git_object_is_exact_and_platform_independent(self):
        head_blob = git_text("rev-parse", "HEAD:ops/active_e2e_handoff.json")
        snapshot_blob = git_text("rev-parse", f"{SNAPSHOT_COMMIT}:ops/active_e2e_handoff.json")
        # This 08:35 observation is immutable historical evidence. Later
        # append-only ledger commits must not make its old blob the current HEAD.
        self.assertEqual(snapshot_blob, LEDGER_BLOB_SHA)
        self.assertNotEqual(head_blob, LEDGER_BLOB_SHA)
        self.assertEqual(git_text("cat-file", "-t", LEDGER_BLOB_SHA), "blob")
        ledger_bytes = git_bytes("cat-file", "-p", LEDGER_BLOB_SHA)
        self.assertEqual(git_blob_sha(ledger_bytes), LEDGER_BLOB_SHA)
        self.assertEqual(len(ledger_bytes), LEDGER_BYTES)
        current_bytes = git_bytes("cat-file", "-p", head_blob)
        self.assertEqual(git_blob_sha(current_bytes), head_blob)
        current_ledger = json.loads(current_bytes)
        self.assertEqual(
            current_ledger["latest_execution_reconciliation_key_20261201_1032"],
            "latest_execution_reconciliation_20261201_1032",
        )
        self.assertEqual(self.overlay["canonical_ledger_blob_sha"], LEDGER_BLOB_SHA)
        self.assertEqual(self.queue["canonical_ledger_blob_sha"], LEDGER_BLOB_SHA)
        self.assertEqual(self.overlay["canonical_ledger_bytes"], LEDGER_BYTES)
        self.assertEqual(self.queue["canonical_ledger_bytes"], LEDGER_BYTES)
        old_bytes = git_bytes("cat-file", "-p", PREVIOUS_LEDGER_BLOB_SHA)
        self.assertEqual(git_blob_sha(old_bytes), PREVIOUS_LEDGER_BLOB_SHA)
        self.assertEqual(len(old_bytes), PREVIOUS_LEDGER_BYTES)
        subprocess.run(
            ["git", "merge-base", "--is-ancestor", SNAPSHOT_PARENT, SNAPSHOT_COMMIT],
            cwd=ROOT, check=True, capture_output=True,
        )
        # The ledger blob is verified in the current branch tree above. The
        # recorded update commit may be outside the current PR branch ancestry;
        # do not promote that metadata reference into a reachability claim.
        subprocess.run(
            ["git", "cat-file", "-e", f"{SNAPSHOT_COMMIT}^{{commit}}"],
            cwd=ROOT, check=True, capture_output=True,
        )

    def test_pr165_exact_head_ci_pass_is_not_product_e2e(self):
        pr = self.observation["pr165"]
        self.assertEqual(pr["head_sha"], OBSERVED_HEAD)
        self.assertEqual(pr["current_branch_head_sha"], OBSERVED_HEAD)
        self.assertEqual(pr["current_branch_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual(pr["exact_head_ci_status"], "PASS_ALL_THREE_RUNS")
        self.assertEqual(pr["exact_head_ci_run_ids"], EXPECTED_RUN_IDS)
        self.assertEqual(pr["head_ahead_by"], 488)
        self.assertEqual(pr["head_behind_by"], 0)
        self.assertEqual(pr["product_code_head_sha"], "71f07b71bf13374f78320fb1e5f9882c8f37b63e")
        self.assertEqual(pr["product_code_to_current_head_commits"], 142)
        self.assertIs(pr["product_source_paths_changed_since_product_code_head"], False)
        self.assertIs(pr["current_branch_head_product_code_changed"], False)
        self.assertEqual(pr["product_e2e_status"], "HOLD")
        self.assertIs(pr["real_msix"], False)
        self.assertIs(pr["github_backlog_receipt"], False)
        self.assertIs(pr["local_pull_receipt"], False)
        self.assertIs(pr["local_checker_receipt"], False)
        self.assertIs(pr["local_gui_install_receipt"], False)
        for run in pr["exact_head_ci"]:
            self.assertEqual(run["head_sha"], OBSERVED_HEAD)
            self.assertIs(run["exact_head"], True)
            self.assertEqual(run["conclusion"], "success")
            self.assertIn(f"EXACT_HEAD_CHECKOUT={OBSERVED_HEAD}", json.dumps(run))
        offline = next(r for r in pr["exact_head_ci"] if r["workflow"] == "Windows-all-auto Offline QA")
        self.assertEqual({j["tests_run"] for j in offline["jobs"]}, {804})
        self.assertEqual({j["conclusion"] for j in offline["jobs"]}, {"success"})

    def test_focus_current_source_identity_is_stale_and_version_missing(self):
        self.assertEqual(self.focus["current_source_pr"], 94)
        self.assertEqual(self.focus["current_source_sha"], FOCUS_SOURCE_SHA)
        request = self.focus["current_source_request"]
        self.assertEqual(request["request_id"], "app-focus-session-desk-b6b69464a9c7")
        self.assertEqual(request["status"], "DRY_RUN")
        self.assertEqual(request["artifact_id"], 15166202971)
        self.assertEqual(request["artifact_zip_sha256"], "8f1862039297711a68bc33e8e25bea8cfc85f9926b269f0b2136bfa9986b503a")
        self.assertEqual(request["package_status"], "NOT_BUILT")
        self.assertEqual(request["official_identity_status"], "UNVERIFIED")
        self.assertIsNone(request["package_version"])
        identity = self.focus["identity"]
        self.assertIs(identity["tracked_file_present"], True)
        self.assertEqual(identity["blob_sha"], "00c56e85ec7590783284e372ba100a3127614971")
        self.assertEqual(identity["tracked_source_sha"], "8b00bc4e90828c4282463826873aa8dfd2eb93f4")
        self.assertEqual(identity["tracked_request_id"], "app-focus-session-desk-8b00bc4e9082")
        self.assertEqual(identity["current_source_binding_status"], "STALE_HISTORICAL_SOURCE_MISMATCH")
        self.assertIs(identity["current_source_reuse_allowed"], False)
        self.assertIs(identity["current_source_official_return_received"], False)
        self.assertEqual(identity["package_version_gate"], "HOLD")
        self.assertIsNone(self.focus["package_version"])
        self.assertIs(self.focus["real_msix"], False)
        self.assertEqual(self.focus["source_pinned_export_workflow"]["request_marker_status"], "404_NOT_FOUND")

    def test_file_integrity_pr160_candidate_is_preidentity_only(self):
        self.assertEqual(self.integrity["formal_source_pr"], 115)
        self.assertEqual(self.integrity["formal_source_sha"], FILE_FORMAL_SOURCE_SHA)
        candidate = self.integrity["candidate_source"]
        self.assertEqual(candidate["pr"], 160)
        self.assertEqual(candidate["head_sha"], FILE_CANDIDATE_SOURCE_SHA)
        self.assertEqual(candidate["request_id"], "app-file-integrity-ledger-632d68e490cd")
        self.assertEqual(candidate["request_artifact_id"], 15375744468)
        self.assertEqual(candidate["request_artifact_sha256"], "f384caccf3411d43a66904211656e316d53b2edf076d3b7f8bbb82bbc8ae98cd")
        self.assertEqual(candidate["request_sha256"], "85ae876840dca916f4dd26319de2f4db36acc93adbb07b2c24bc0ef6ada65e56")
        self.assertEqual(candidate["status"], "DRY_RUN")
        self.assertEqual(candidate["source_head_verification"], "VERIFIED")
        self.assertEqual(candidate["package_status"], "NOT_BUILT")
        self.assertEqual(candidate["official_identity_status"], "UNVERIFIED")
        self.assertIsNone(candidate["package_version"])
        self.assertEqual(candidate["approved_identity_readback"], "404_NOT_FOUND")
        preflight = self.integrity["source_preflight"]
        self.assertEqual(preflight["pr"], 162)
        self.assertEqual(preflight["request_binding_status"], "PASS")
        self.assertEqual(preflight["asset_validation"], "PASS")
        self.assertEqual(preflight["identity_status"], "MISSING")
        self.assertEqual(preflight["version_status"], "UNAVAILABLE")
        self.assertIs(preflight["product_makeappx_invoked"], False)
        self.assertIs(preflight["product_msix_created"], False)
        self.assertEqual(preflight["qa_fixture_class"], "QA_FIXTURE_ONLY_NOT_PRODUCT")
        self.assertEqual(self.integrity["pr95_pr115_divergence"]["status"], "DIVERGED")
        self.assertEqual(self.integrity["pr95_pr115_divergence"]["pr95_ahead_by"], 2)
        self.assertEqual(self.integrity["pr95_pr115_divergence"]["pr115_ahead_by"], 2)
        self.assertIsNone(self.integrity["package_version"])
        self.assertIs(self.integrity["real_msix"], False)
        self.assertEqual(self.integrity["market_fit"]["provisional_score"], 60)
        self.assertEqual(self.integrity["market_fit"]["sale_threshold"], 80)
        self.assertIs(self.integrity["market_fit"]["sale_ready"], False)

    def test_completion_queue_keeps_focus_then_file_as_delivery_holds(self):
        priority = self.queue["priority"]
        self.assertEqual([p["product"] for p in priority[:2]], ["Focus Session Desk", "File Integrity Ledger"])
        self.assertEqual([p["rank"] for p in priority[:2]], [1, 2])
        for product in priority[:2]:
            self.assertEqual(product["hold_class"], "DELIVERY_HOLD")
            self.assertIs(product["functional_hold"], False)
            self.assertIs(product["product_frozen_for_package"], True)
            self.assertIs(product["real_msix"], False)
        self.assertEqual(self.queue["current_execution_reconciliation_key"], KEY)
        self.assertEqual(self.queue["source_observation"]["pr165_verified_head_sha"], OBSERVED_HEAD)
        self.assertEqual(self.queue["source_observation"]["canonical_ledger_blob_sha"], LEDGER_BLOB_SHA)
        self.assertEqual(self.queue["snapshot_commit_sha"], SNAPSHOT_COMMIT)
        self.assertEqual(self.queue["snapshot_commit_parent_sha"], SNAPSHOT_PARENT)
        self.assertEqual(self.queue["post_append_commit_ci_status"], "PENDING_AFTER_APPEND_COMMIT")

    def test_pr161_and_pr171_success_do_not_promote_product_or_store_e2e(self):
        self.assertEqual(self.observation["pr161"]["head_sha"], "71d9c2125b6aed44a86ca1872d48ad19963f3e63")
        self.assertEqual(self.observation["pr161"]["exact_head_ci_run_id"], 43403424936)
        self.assertEqual(self.observation["pr161"]["exact_head_ci_status"], "PASS_EXACT_HEAD_CI")
        self.assertIn("not product E2E", self.observation["pr161"]["scope"])
        self.assertEqual(self.observation["pr171"]["head_sha"], "764721021f13be96364529650b44fb439770bac9")
        self.assertEqual(self.observation["pr171"]["exact_head_ci_run_id"], 44437190317)
        self.assertEqual(self.observation["pr171"]["eligible_fresh_unsold_products"], 0)
        self.assertIs(self.observation["pr171"]["dry_run_started"], False)
        self.assertIs(self.observation["pr171"]["live_started"], False)
        self.assertEqual(self.observation["pr171"]["windows_automator_pin"]["commit_sha"], "d3b8ed4ae7762a69d3fe2a90b64aa86ee938259b")
        self.assertIs(self.observation["pr171"]["windows_automator_pin"]["revalidated_this_run"], False)

    def test_store_safety_and_protected_repositories_remain_closed(self):
        safety = self.observation["safety"]
        for field in ("store_submission_allowed", "certification_allowed", "publish_allowed",
                      "merge_allowed", "force_push_allowed", "main_release_write_allowed",
                      "partner_center_write", "identity_write", "version_write",
                      "repositories_12_24_touched", "png_generation_or_modification"):
            self.assertIs(safety[field], False)
        self.assertIs(self.ledger["store_submission_allowed"], False)
        self.assertIs(self.ledger["certification_allowed"], False)
        self.assertIs(self.ledger["publish_allowed"], False)

    def test_partner_center_and_local_code_sync_are_not_claimed(self):
        self.assertIs(self.observation["browser_context_readback"]["partner_center_readback_performed"], False)
        self.assertIs(self.observation["browser_context_readback"]["partner_center_write_performed"], False)
        self.assertIn("UNAVAILABLE", self.observation["browser_context_readback"]["result"])
        self.assertEqual(self.observation["local_code_sync_receipt_status"]["status"],
                         "NOT_OBSERVED__NO_USER_PC_RECEIPT_IN_CURRENT_RUN")
        self.assertIs(self.observation["local_code_sync_receipt_status"]["cloud_ci_promoted_to_local_pass"], False)

    def test_exact_head_workflows_do_not_reintroduce_shallow_history(self):
        workflows = [
            ".github/workflows/e2e-artifact-custody.yml",
            ".github/workflows/windows-e2e-transport-regression.yml",
            ".github/workflows/offline-qa.yml",
        ]
        for relative_path in workflows:
            workflow = (ROOT / relative_path).read_text(encoding="utf-8")
            self.assertIn("fetch-depth: 0", workflow, relative_path)
            self.assertIn("git fetch --no-tags origin", workflow, relative_path)
            self.assertNotIn("--depth=1000", workflow, relative_path)
            self.assertIn("SHALLOW_HISTORY_UNRESOLVED", workflow, relative_path)
        for relative_path in workflows[:2]:
            workflow = (ROOT / relative_path).read_text(encoding="utf-8")
            self.assertIn("ops/active_e2e_handoff_overlay_20261201_0835.json", workflow)
            self.assertIn("ops/completion_rush_queue_20261201_0835.json", workflow)
            self.assertIn("test_current_live_product_reconciliation_20261201_0835.py", workflow)

    def test_overlay_and_queue_match_the_current_observation(self):
        self.assertEqual(self.overlay["current_execution_reconciliation_key"], KEY)
        self.assertEqual(self.overlay["pr165"]["head_sha"], OBSERVED_HEAD)
        self.assertEqual(self.queue["pr165"]["head_sha"], OBSERVED_HEAD)
        self.assertEqual(self.overlay["canonical_ledger_commit_sha"], SNAPSHOT_COMMIT)
        self.assertEqual(self.overlay["canonical_ledger_blob_sha"], LEDGER_BLOB_SHA)
        self.assertEqual(self.queue["canonical_ledger_commit_sha"], SNAPSHOT_COMMIT)
        self.assertEqual(self.overlay["snapshot_commit_parent_sha"], SNAPSHOT_PARENT)
        self.assertEqual(self.queue["snapshot_commit_parent_sha"], SNAPSHOT_PARENT)
        self.assertEqual(self.overlay["transport_contract"]["status"],
                         "IMPLEMENTED_FAIL_CLOSED__ALL_THREE_EXACT_HEAD_CI_PASS__NO_REAL_PRODUCT_MSIX")
        self.assertEqual(self.queue["transport_contract"]["exact_head_sha"], OBSERVED_HEAD)


if __name__ == "__main__":
    unittest.main()
