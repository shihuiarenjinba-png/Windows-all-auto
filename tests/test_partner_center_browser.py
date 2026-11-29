from __future__ import annotations

import tempfile
import unittest
import zipfile
from pathlib import Path

from uploader.core import UploadError, verify_file
from uploader.receipts import new_execution_receipt
from uploader.partner_center_browser import (
    FILE_INPUT, PACKAGES_COMPLETE, PACKAGE_NAME_SELECTOR, WARNING_SELECTOR,
    PartnerCenterBrowserPort, select_partner_center_page, safe_page_metadata,
)

KNOWN_WARNING = "Package acceptance validation warning: The following restricted capabilities require approval before you can use them in your app: runFullTrust."
CONFIG = {
    "product_name": "Folder Automation Engine",
    "product_id": "9P99MJX1R4V6",
    "submission_id": "1152921505702423660",
    "known_warnings": [KNOWN_WARNING],
    "upload_approved": False,
    "identity_name": "OkinawaDesktopTools.FolderAutomationEngine",
    "publisher": "CN=46263F21-A700-41DB-8C9B-114C22FB82FC",
}
APPROVED_DEVICE_FAMILY_CONFIG = {
    **CONFIG,
    "device_family_settings": {
        "status": "OWNER_APPROVED",
        "manifest_target_device_families": ["Windows.Desktop"],
        "approved_store_device_families": ["Windows 10/11 Desktop"],
        "approval": {"product_id": CONFIG["product_id"],
                     "submission_id": CONFIG["submission_id"],
                     "approval_ref": "MOCK_OWNER_APPROVAL",
                     "approved_by": "mock-owner", "approved_at": "2026-11-28"},
    },
}


class Locator:
    def __init__(self, page, selector, *, text="", role=""):
        self.page, self.selector, self.text, self.role = page, selector, text, role

    def count(self):
        p = self.page
        if self.role == "link" and self.text == "Product Identity": return int(p.is_overview)
        if self.role == "link" and self.text == "Application overview": return int("/identity" in p.url)
        if self.selector.startswith("a[href*='/dashboard/products/"):
            return 1 if p.is_apps_overview else 0
        if self.selector == "a[href$='/packages']":
            return 1 if p.is_overview else 0
        if self.selector == "input[type='password']": return 0
        if self.selector == FILE_INPUT: return 1 if p.is_packages else 0
        if self.selector == PACKAGE_NAME_SELECTOR: return 1 if p.package_present and p.is_packages else 0
        if self.selector == "table.package-table": return 1 if p.package_present and p.is_packages else 0
        if self.selector == WARNING_SELECTOR: return 1 if p.package_present and p.is_packages else 0
        if self.selector == ".alert.alert-danger .alert-string": return 0
        if self.selector == PACKAGES_COMPLETE: return 1 if p.saved and p.is_overview else 0
        if self.role == "checkbox": return 1 if self.text in p.device_family_checked else 0
        if self.role == "button" and self.text == "Save": return 1 if p.is_packages else 0
        if self.role == "link" and self.text == CONFIG["product_name"]: return 1 if p.is_packages else 0
        if self.role == "heading" and self.text == CONFIG["product_name"]: return 1 if p.is_overview else 0
        if self.text in {"9P99MJX1R4V6", "OkinawaDesktopTools.FolderAutomationEngine", "CN=46263F21-A700-41DB-8C9B-114C22FB82FC"}:
            return 1 if "/identity" in p.url else 0
        if self.text == CONFIG["product_name"]:
            if p.combined_product_heading and "/identity" in p.url:
                return 0
            return 1 if "/identity" in p.url else 0
        if self.text == p.job.file_name: return int(p.package_present and (p.is_packages or p.is_overview))
        if self.text in {"Validated"}: return int(p.saved and p.is_overview)
        if self.text in {"Uploading", "Analyzing package"}: return 0
        return 0

    def all_text_contents(self):
        p = self.page
        if self.selector == "h1, h2, [role='heading']":
            if "/identity" in p.url:
                return [f"{CONFIG['product_name']} | Product identity"]
            if p.is_overview:
                return [f"Overview | {CONFIG['product_name']}"]
            return []
        if self.selector == PACKAGE_NAME_SELECTOR and self.count(): return [p.job.file_name]
        if self.selector == WARNING_SELECTOR and self.count(): return [KNOWN_WARNING]
        if self.selector == "table.package-table" and self.count(): return [f"{p.job.file_name} v{p.job.version} {p.job.architecture.upper()} Windows.Desktop"]
        if self.selector == ".alert.alert-danger .alert-string": return []
        return []

    def set_input_files(self, path):
        self.page.upload_calls += 1
        self.page.package_present = True
        self.page.upload_path = path

    def is_checked(self): return self.page.device_family_checked.get(self.text, False)
    def is_enabled(self):
        if self.role == "button" and self.text == "Save": return not self.page.saved
        return True
    def click(self, timeout=None):
        if self.role == "checkbox":
            self.page.device_family_checked[self.text] = not self.page.device_family_checked[self.text]
        elif self.role == "button":
            self.page.save_calls += 1
            self.page.saved = True
            self.page.url = f"https://partner.microsoft.com/en-us/dashboard/products/{self.page.job.product_id}/overview"
        elif self.selector.startswith("a[href*='/dashboard/products/"):
            self.page.url = f"https://partner.microsoft.com/en-us/dashboard/products/{self.page.job.product_id}/overview"
        elif self.selector == "a[href$='/packages']":
            self.page.url = f"https://partner.microsoft.com/en-us/dashboard/products/{self.page.job.product_id}/submissions/{self.page.job.submission_id}/packages"
        elif self.role == "link" and self.text == "Product Identity":
            self.page.url = f"https://partner.microsoft.com/en-us/dashboard/products/{self.page.job.product_id}/identity"
        elif self.role == "link" and self.text == "Application overview":
            self.page.url = f"https://partner.microsoft.com/en-us/dashboard/products/{self.page.job.product_id}/overview"
    def wait_for(self, state=None, timeout=None):
        if self.count() != 1: raise TimeoutError("expected postcondition absent")
    def get_attribute(self, name):
        if name == "href" and self.role == "link" and self.text == "Product Identity":
            return f"/en-us/dashboard/products/{self.page.job.product_id}/identity"
        if name == "href" and self.role == "link" and self.text == "Application overview":
            return f"/en-us/dashboard/products/{self.page.job.product_id}/overview"
        if name == "href" and self.selector == "a[href$='/packages']":
            return f"/en-us/dashboard/products/{self.page.job.product_id}/submissions/{self.page.job.submission_id}/packages"
        if name == "href" and self.selector == PACKAGES_COMPLETE:
            return f"/en-us/dashboard/products/{self.page.job.product_id}/submissions/{self.page.job.submission_id}/packages"
        return None

    def inner_text(self):
        if self.selector.startswith("a[href*='/dashboard/products/"):
            return CONFIG["product_name"]
        return "Packages"


class FakePage:
    def __init__(self, job):
        self.job = job
        self.url = "https://partner.microsoft.com/en-us/dashboard/apps-and-games/overview"
        self.package_present = False
        self.saved = False
        self.upload_calls = 0
        self.save_calls = 0
        self.upload_path = None
        self.goto_calls = 0
        self.goto_paths = []
        self.reload_calls = 0
        self.combined_product_heading = False
        self.device_family_checked = {
            "Windows 10/11 Desktop": True,
            "Windows 10 Mobile": False,
            "Windows 10/11 Xbox": False,
            "Windows 10 Team": False,
            "Windows 10 Mixed Reality": False,
            "Let Microsoft decide whether to make this app available to any future device families": True,
        }

    def title(self):
        if "/identity" in self.url:
            return f"Product identity | {CONFIG['product_name']} | Partner Center"
        if self.is_overview:
            return f"Overview | {CONFIG['product_name']} | Partner Center"
        return f"Packages | {CONFIG['product_name']} | Partner Center"

    @property
    def is_packages(self): return "/packages" in self.url
    @property
    def is_overview(self): return self.url.endswith("/overview")
    @property
    def is_apps_overview(self): return self.url.endswith("/apps-and-games/overview")
    def locator(self, selector): return Locator(self, selector)
    def get_by_text(self, text, exact=True): return Locator(self, "text", text=text)
    def get_by_role(self, role, name="", exact=True): return Locator(self, "role", text=name, role=role)
    def goto(self, url, wait_until=None, timeout=None):
        self.goto_calls += 1
        self.goto_paths.append(url)
        self.url = url
    def wait_for_load_state(self, state=None, timeout=None): pass
    def reload(self, wait_until=None, timeout=None): self.reload_calls += 1
    def wait_for_timeout(self, milliseconds): pass


class SelectionLocator:
    def __init__(self, page, selector):
        self.page, self.selector = page, selector

    def count(self):
        if self.selector == "input[type='password']":
            return 1 if self.page.password_prompt else 0
        if self.selector == "body":
            return 1
        return 0

    def inner_text(self):
        if self.selector != "body":
            raise AssertionError("Only read-only body text is exposed by this fixture")
        return self.page.body


class SelectionPage:
    def __init__(self, url, title, body, *, password_prompt=False):
        self.url = url
        self._title = title
        self.body = body
        self.password_prompt = password_prompt

    def title(self):
        return self._title

    def locator(self, selector):
        return SelectionLocator(self, selector)


class PartnerCenterBrowserTests(unittest.TestCase):
    def test_pipe_delimited_identity_heading_is_accepted_without_same_route_reload(self):
        page = FakePage(None)
        page.url = (
            f"https://partner.microsoft.com/en-us/dashboard/products/"
            f"{CONFIG['product_id']}/identity"
        )
        page.combined_product_heading = True
        port = PartnerCenterBrowserPort(page, CONFIG)

        before = page.goto_calls
        port._goto(page.url)
        port._assert_product_name("Identity")

        self.assertEqual(page.goto_calls, before)
        self.assertEqual(page.url.rsplit("/", 1)[-1], "identity")

    def test_selects_exact_dca_draft_when_other_partner_center_product_is_open(self):
        exact_url = f"https://partner.microsoft.com/en-us/dashboard/products/{CONFIG['product_id']}/submissions/{CONFIG['submission_id']}/packages"
        exact = SelectionPage(exact_url, "Packages | Folder Automation Engine | Partner Center", "Folder Automation Engine Packages")
        other = SelectionPage("https://partner.microsoft.com/en-us/dashboard/products/OTHER123/overview", "Overview | Other App | Partner Center", "Other App")
        selected, status, _ = select_partner_center_page([other, exact], CONFIG)
        self.assertIs(selected, exact)
        self.assertEqual(status, "READY_EXACT_DRAFT_TAB")

    def test_exact_packages_route_is_preferred_over_generic_product_overview(self):
        base = f"https://partner.microsoft.com/en-us/dashboard/products/{CONFIG['product_id']}"
        overview = SelectionPage(base + "/overview", "Overview | Folder Automation Engine | Partner Center", "Folder Automation Engine Overview")
        packages = SelectionPage(base + f"/submissions/{CONFIG['submission_id']}/packages", "Packages | Folder Automation Engine | Partner Center", "Folder Automation Engine Packages")
        selected, status, _ = select_partner_center_page([overview, packages], CONFIG)
        self.assertIs(selected, packages)
        self.assertEqual(status, "READY_EXACT_DRAFT_TAB")

    def test_equivalent_duplicate_exact_draft_tabs_are_safely_collapsed_without_mutation(self):
        exact_url = f"https://partner.microsoft.com/en-us/dashboard/products/{CONFIG['product_id']}/submissions/{CONFIG['submission_id']}/packages"
        title = "Packages | Folder Automation Engine | Partner Center"
        body = "Folder Automation Engine\nPackages\nWindows Desktop"
        first = SelectionPage(exact_url, title, body)
        second = SelectionPage(exact_url, title, body)
        selected, status, _ = select_partner_center_page([first, second], CONFIG)
        self.assertIs(selected, first)
        self.assertEqual(status, "READY_EXACT_DRAFT_TAB")
        self.assertEqual(first.url, exact_url)
        self.assertEqual(second.url, exact_url)

    def test_non_equivalent_duplicate_exact_draft_tabs_remain_ambiguous(self):
        exact_url = f"https://partner.microsoft.com/en-us/dashboard/products/{CONFIG['product_id']}/submissions/{CONFIG['submission_id']}/packages"
        title = "Packages | Folder Automation Engine | Partner Center"
        first = SelectionPage(exact_url, title, "Folder Automation Engine\nPackages\nNo package rows")
        second = SelectionPage(exact_url, title, "Folder Automation Engine\nPackages\nUnexpected package row")
        with self.assertRaises(UploadError) as caught:
            select_partner_center_page([first, second], CONFIG)
        self.assertEqual(caught.exception.code, "PARTNER_CENTER_TAB_AMBIGUOUS")

    def test_signed_in_exact_draft_tab_is_preferred_over_signed_out_duplicate(self):
        exact_url = f"https://partner.microsoft.com/en-us/dashboard/products/{CONFIG['product_id']}/submissions/{CONFIG['submission_id']}/packages"
        title = "Packages | Folder Automation Engine | Partner Center"
        signed_out = SelectionPage(exact_url, title, "Sign in to Partner Center", password_prompt=True)
        signed_in = SelectionPage(exact_url, title, "Folder Automation Engine Packages")
        selected, status, _ = select_partner_center_page([signed_out, signed_in], CONFIG)
        self.assertIs(selected, signed_in)
        self.assertEqual(status, "READY_EXACT_DRAFT_TAB")

    def test_unrelated_origins_are_ignored_and_query_fragment_are_not_exposed(self):
        exact_url = f"https://partner.microsoft.com/en-us/dashboard/products/{CONFIG['product_id']}/submissions/{CONFIG['submission_id']}/packages?code=secret#fragment"
        exact = SelectionPage(exact_url, "Packages | Folder Automation Engine | Partner Center", "Folder Automation Engine Packages")
        cloudflare = SelectionPage("https://dash.cloudflare.com/account/workers-and-pages", "Workers & Pages | Cloudflare", "Cloudflare")
        selected, status, _ = select_partner_center_page([cloudflare, exact], CONFIG)
        metadata = safe_page_metadata(exact)
        self.assertIs(selected, exact)
        self.assertEqual(status, "READY_EXACT_DRAFT_TAB")
        self.assertNotIn("secret", str(metadata))
        self.assertNotIn("fragment", str(metadata))
        self.assertNotIn("?", metadata["path"])
        self.assertNotIn("#", metadata["path"])

    def make_package(self, path):
        with zipfile.ZipFile(path, "w") as z:
            z.writestr("AppxManifest.xml", '''<Package xmlns="http://schemas.microsoft.com/appx/manifest/foundation/windows10"><Identity Name="OkinawaDesktopTools.FolderAutomationEngine" Publisher="CN=46263F21-A700-41DB-8C9B-114C22FB82FC" Version="1.0.0.0" ProcessorArchitecture="x64" /><Dependencies><TargetDeviceFamily Name="Windows.Desktop" MinVersion="10.0.17763.0" MaxVersionTested="10.0.22621.0" /></Dependencies></Package>''')
            z.writestr("payload", b"fixture")

    def test_replays_successful_existing_draft_packages_route(self):
        with tempfile.TemporaryDirectory() as tmp:
            package = Path(tmp) / "FolderAutomationEngine_1.0.0.0_x64_StoreDraft_UNSIGNED.msix"
            self.make_package(package)
            job_config = {
                **CONFIG,
                "schema_version": 1,
                "repository": "owner/repo",
                "ref": "a" * 40,
                "path": package.name,
                "version": "1.0.0.0",
                "destination": "microsoft_partner_center_existing_draft",
                "identity_name": "OkinawaDesktopTools.FolderAutomationEngine",
                "publisher": "CN=46263F21-A700-41DB-8C9B-114C22FB82FC",
                "architecture": "x64",
                "upload_approved": False,
            }
            job = verify_file(job_config, package)
            page = FakePage(job)
            approved_config = {**APPROVED_DEVICE_FAMILY_CONFIG, "expected_existing_package_names": [],
                               "known_warnings": [KNOWN_WARNING]}
            page.device_family_checked["Windows 10/11 Desktop"] = False
            result = PartnerCenterBrowserPort(page, approved_config).upload_save_and_reconcile(job, package)
            self.assertTrue(result["partner_center_confirmed"])
            self.assertEqual(result["method"], "authenticated_playwright_cdp_existing_draft_packages")
            self.assertEqual(result["package_validation"], "WARNING")
            self.assertEqual(page.upload_calls, 1)
            self.assertEqual(page.save_calls, 1)
            self.assertTrue(page.device_family_checked["Windows 10/11 Desktop"])
            self.assertEqual(result["device_family_selection"]["changed_device_family_checkboxes"],
                             ["Windows 10/11 Desktop"])
            self.assertEqual(result["state_transitions"], [
                "PACKAGE_UPLOAD_REQUIRED", "PACKAGE_WARNING_REVIEW", "PACKAGE_SAVE_REQUIRED",
                "PACKAGES_SAVED", "OVERVIEW_RELOADED", "PACKAGES_REOPENED_RETAINED",
            ])
            self.assertFalse(any("/identity" in route for route in page.goto_paths),
                             "Identity must be reached through the visible link, never a constructed deep link")

    def test_device_family_without_persisted_owner_approval_holds_before_file_selection(self):
        with tempfile.TemporaryDirectory() as tmp:
            package = Path(tmp) / "FolderAutomationEngine_1.0.0.0_x64_StoreDraft_UNSIGNED.msix"
            self.make_package(package)
            job_config = {
                **CONFIG,
                "schema_version": 1,
                "repository": "owner/repo",
                "ref": "a" * 40,
                "path": package.name,
                "version": "1.0.0.0",
                "destination": "microsoft_partner_center_existing_draft",
                "identity_name": "OkinawaDesktopTools.FolderAutomationEngine",
                "publisher": "CN=46263F21-A700-41DB-8C9B-114C22FB82FC",
                "architecture": "x64",
            }
            job = verify_file(job_config, package)
            page = FakePage(job)
            page.device_family_checked["Windows 10/11 Desktop"] = False
            with self.assertRaisesRegex(UploadError, "No persisted owner approval"):
                PartnerCenterBrowserPort(page, CONFIG).upload_save_and_reconcile(job, package)
            self.assertEqual(page.upload_calls, 0)
            self.assertEqual(page.save_calls, 0)

    def test_preflight_allows_exact_existing_file_only_for_local_reconciliation(self):
        with tempfile.TemporaryDirectory() as tmp:
            package = Path(tmp) / "FolderAutomationHub_1.0.0.0_x64_StoreDraft_UNSIGNED.msix"
            self.make_package(package)
            config = {
                "schema_version": 1, **CONFIG, "repository": "owner/repo", "ref": "a" * 40,
                "path": package.name, "version": "1.0.0.0", "destination": "microsoft_partner_center_existing_draft",
                "identity_name": "OkinawaDesktopTools.FolderAutomationEngine",
                "publisher": "CN=46263F21-A700-41DB-8C9B-114C22FB82FC", "architecture": "x64",
                "expected_existing_package_names": [], "upload_approved": False,
            }
            job = verify_file(config, package)
            page = FakePage(job); page.package_present = True
            port = PartnerCenterBrowserPort(page, config)
            with self.assertRaisesRegex(UploadError, "package rows"):
                port.preflight_target(job, recovery_required=False)
            navigation_count = len(page.goto_paths)
            report = port.preflight_target(job, recovery_required=True)
            self.assertEqual(report["status"], "READY_EXACT_DRAFT_TAB")
            self.assertEqual(report["existing_package_rows"], [job.file_name])
            self.assertEqual(len(page.goto_paths), navigation_count,
                             "save-only recovery must retain the current possibly-unsaved Packages page")
            self.assertEqual(page.upload_calls, 0)
            self.assertEqual(page.save_calls, 0)

    def test_successful_save_receipt_reconciles_in_place_without_reload_or_save(self):
        from uploader.receipts import new_execution_receipt
        with tempfile.TemporaryDirectory() as tmp:
            package = Path(tmp) / "FolderAutomationHub_1.0.0.0_x64_StoreDraft_UNSIGNED.msix"
            self.make_package(package)
            config = {
                "schema_version": 1, **CONFIG, "repository": "owner/repo", "ref": "a" * 40,
                "path": package.name, "version": "1.0.0.0", "destination": "microsoft_partner_center_existing_draft",
                "identity_name": "OkinawaDesktopTools.FolderAutomationEngine",
                "publisher": "CN=46263F21-A700-41DB-8C9B-114C22FB82FC", "architecture": "x64",
                "known_warnings": [KNOWN_WARNING],
                "device_family_settings": {"status": "OWNER_APPROVED",
                    "approved_store_device_families": ["Windows 10/11 Desktop"]},
                "packages_save_approval": {"approved_store_device_families": ["Windows 10/11 Desktop"],
                    "future_device_families_enabled": True},
            }
            job = verify_file(config, package)
            page = FakePage(job)
            page.url = f"https://partner.microsoft.com/en-us/dashboard/products/{job.product_id}/submissions/{job.submission_id}/packages"
            page.package_present = True
            page.saved = True
            receipt = new_execution_receipt(
                product_id=job.product_id, submission_id=job.submission_id,
                package_file_name=job.file_name, sha256=job.sha256, result="SAVED_AND_RECONCILED",
                partner_center_confirmation="UI_PACKAGE_ROW_AND_VALIDATION_SHA_UNOBSERVABLE")
            result = PartnerCenterBrowserPort(page, config).reconcile_saved_package_current_view(job, receipt)
            self.assertEqual(result["status"], "DUPLICATE_CONFIRMED")
            self.assertTrue(result["save_skipped"])
            self.assertFalse(result["page_reloaded"])
            self.assertEqual(page.goto_calls, 0)
            self.assertEqual(page.reload_calls, 0)
            self.assertEqual(page.save_calls, 0)
            self.assertEqual(page.upload_calls, 0)

    def test_existing_filename_is_not_saved_again_without_hash_bound_receipt(self):
        with tempfile.TemporaryDirectory() as tmp:
            package = Path(tmp) / "FolderAutomationEngine_1.0.0.0_x64_StoreDraft_UNSIGNED.msix"
            self.make_package(package)
            job_config = {
                "schema_version": 1, **CONFIG, "repository": "owner/repo", "ref": "a" * 40,
                "path": package.name, "version": "1.0.0.0", "destination": "microsoft_partner_center_existing_draft",
                "identity_name": "OkinawaDesktopTools.FolderAutomationEngine",
                "publisher": "CN=46263F21-A700-41DB-8C9B-114C22FB82FC", "architecture": "x64",
                "upload_approved": False,
            }
            job = verify_file(job_config, package)
            page = FakePage(job)
            page.package_present = True
            from uploader.core import UploadError
            with self.assertRaisesRegex(UploadError, "prior SHA-bound receipt"):
                PartnerCenterBrowserPort(page, CONFIG).upload_save_and_reconcile(job, package)
            self.assertEqual(page.upload_calls, 0)
            self.assertEqual(page.save_calls, 0)

    def test_overview_filename_validated_and_complete_need_matching_prior_receipt(self):
        with tempfile.TemporaryDirectory() as tmp:
            package = Path(tmp) / "FolderAutomationEngine_1.0.0.0_x64_StoreDraft_UNSIGNED.msix"
            self.make_package(package)
            job_config = {
                "schema_version": 1, **CONFIG, "repository": "owner/repo", "ref": "a" * 40,
                "path": package.name, "version": "1.0.0.0", "destination": "microsoft_partner_center_existing_draft",
                "identity_name": "OkinawaDesktopTools.FolderAutomationEngine",
                "publisher": "CN=46263F21-A700-41DB-8C9B-114C22FB82FC", "architecture": "x64",
                "upload_approved": False,
            }
            job = verify_file(job_config, package)
            page = FakePage(job)
            page.package_present = True
            page.saved = True
            port = PartnerCenterBrowserPort(page, CONFIG)
            no_receipt = port.reconcile_ambiguous_upload(job, package)
            self.assertFalse(no_receipt["partner_center_confirmed"])
            self.assertFalse(no_receipt["safe_to_retry"])
            self.assertIsNone(no_receipt["partner_center_sha256"])

            prior = new_execution_receipt(
                product_id=job.product_id, submission_id=job.submission_id,
                package_file_name=job.file_name, sha256=job.sha256, result="SUCCEEDED",
                partner_center_confirmation="UI_VALIDATED_SHA_UNOBSERVABLE",
                details={"partner_center_confirmed": True, "partner_center_sha256": None},
            )
            confirmed = port.reconcile_ambiguous_upload(job, package, prior)
            self.assertTrue(confirmed["partner_center_confirmed"])
            self.assertTrue(confirmed["current_partner_center_reconciled"])
            self.assertTrue(confirmed["prior_receipt_sha256_match"])
            self.assertTrue(confirmed["no_reupload"])
            self.assertEqual(page.upload_calls, 0)


if __name__ == "__main__":
    unittest.main()
