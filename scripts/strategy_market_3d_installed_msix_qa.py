"""UIA smoke driver for an already launched STRATEGY MARKET 3D MSIX app.

The shared test-sign/install harness passes the derivative source SHA, process
id, AUMID and evidence path. This driver never opens Partner Center and never
touches the frozen source package. It uses UI Automation controls by accessible
name and fails closed if Electron does not expose them.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


SCHEMA = "strategy-market-3d-installed-msix-gui-qa/1"
PRODUCT = "STRATEGY MARKET 3D"


def _texts(window: Any) -> list[str]:
    values: list[str] = []
    for control in window.descendants(control_type="Text"):
        text = " ".join(str(control.window_text()).split())
        if text:
            values.append(text)
    return values


def _invoke_named(window: Any, pattern: str) -> Any:
    matches = [control for control in window.descendants(control_type="Button")
               if re.search(pattern, str(control.window_text()), re.I)]
    if len(matches) != 1:
        raise RuntimeError(f"Expected one accessible button matching {pattern!r}; observed {len(matches)}")
    control = matches[0]
    # InvokePattern is keyboard/accessibility based. Do not fall back to screen
    # coordinates when the packaged Electron UIA tree does not expose it.
    iface = getattr(control, "iface_invoke", None)
    if iface is None:
        raise RuntimeError(f"Accessible InvokePattern unavailable for {pattern!r}")
    iface.Invoke()
    return control


def _week(texts: list[str]) -> int:
    matches = [int(match.group(1)) for text in texts
               if (match := re.search(r"営業週\s*(\d+)", text))]
    if len(matches) != 1:
        raise RuntimeError("Could not read one visible game week from the UIA text tree")
    return matches[0]


def _window_for_pid(pid: int, timeout: float = 30.0) -> tuple[Any, Any]:
    from pywinauto import Application, Desktop
    deadline = time.monotonic() + timeout
    last_error: Exception | None = None
    while time.monotonic() < deadline:
        try:
            app = Application(backend="uia").connect(process=pid, timeout=2)
            candidates = [window for window in Desktop(backend="uia").windows()
                          if window.process_id() == pid and window.is_visible()]
            if candidates:
                window = candidates[0]
                if PRODUCT.casefold() not in str(window.window_text()).casefold():
                    raise RuntimeError("Window title does not identify STRATEGY MARKET 3D")
                return app, window
        except Exception as exc:  # accessibility surfaces can appear after Electron startup
            last_error = exc
        time.sleep(.5)
    raise RuntimeError(f"Packaged game window did not become accessible: {type(last_error).__name__ if last_error else 'timeout'}")


def _wait_for_pid(pid: int, timeout: float = 20.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        result = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/FO", "CSV", "/NH"],
                                capture_output=True, text=True, timeout=5, check=False)
        if str(pid) not in result.stdout:
            return True
        time.sleep(.25)
    return False


def _find_relaunched_process(timeout: float = 35.0) -> int:
    from pywinauto import Desktop
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        for window in Desktop(backend="uia").windows():
            try:
                if window.is_visible() and PRODUCT.casefold() in str(window.window_text()).casefold():
                    return int(window.process_id())
            except Exception:
                continue
        time.sleep(.5)
    raise RuntimeError("AUMID relaunch did not produce an accessible game window")


def run(args: argparse.Namespace) -> dict[str, Any]:
    if not re.fullmatch(r"[0-9a-fA-F]{64}", args.package_sha256):
        raise ValueError("package SHA-256 must be 64 hex characters")
    if not args.app_user_model_id.strip() or args.process_id <= 0:
        raise ValueError("the shared harness must supply the installed package PID and AUMID")
    checks: list[dict[str, Any]] = []
    screenshots: list[dict[str, str]] = []

    def passed(check_id: str, evidence: dict[str, Any]) -> None:
        checks.append({"id": check_id, "status": "PASS", "evidence": evidence})

    app, window = _window_for_pid(args.process_id)
    start_texts = _texts(window)
    if _week(start_texts) < 1 or not any("会社の資金" in value for value in start_texts):
        raise RuntimeError("Initial game week or finance state is not visible")
    for label in ("保存", "書き出し", "復元", "今週の事業方針"):
        if not any(label in value for value in start_texts) and not any(
                label in str(control.window_text()) for control in window.descendants()):
            raise RuntimeError(f"Required game control/section is not visible: {label}")
    before_week = _week(start_texts)
    before_economy = [value for value in start_texts if value.startswith(("¥", "今週", "企業数"))]
    screenshot = Path(args.evidence_path).with_name("strategy-market-3d-installed-window.png")
    window.capture_as_image().save(screenshot)
    screenshots.append({"path": str(screenshot), "sha256": hashlib.sha256(screenshot.read_bytes()).hexdigest()})
    passed("launch_and_render", {"window_title": str(window.window_text()), "week": before_week,
                                 "finance_visible": True, "screenshot": screenshots[-1]})

    _invoke_named(window, r"1\s*週間進める")
    time.sleep(.75)
    progressed = _texts(window)
    after_week = _week(progressed)
    after_economy = [value for value in progressed if value.startswith(("¥", "今週", "企業数"))]
    if after_week != before_week + 1:
        raise RuntimeError("Week advance click did not increment the displayed game week exactly once")
    if before_economy == after_economy:
        raise RuntimeError("Week advanced but no visible economy/market value changed")
    passed("weekly_gameplay_transition", {"week_before": before_week, "week_after": after_week,
                                          "economy_changed": True})

    sliders = window.descendants(control_type="Slider")
    if len(sliders) != 2:
        raise RuntimeError(f"Expected the price and advertising sliders in UIA order; observed {len(sliders)}")
    price_slider = sliders[0]  # visible Store UI order: price, then advertising budget
    try:
        price_slider.set_value("105")
        slider_value = str(price_slider.get_value()).strip()
    except Exception as exc:
        raise RuntimeError("Price slider is not accessible through UI Automation ValuePattern") from exc
    if slider_value not in {"105", "105.0"}:
        raise RuntimeError("Price slider did not retain the selected strategy value")
    _invoke_named(window, r"今週の方針を適用")
    time.sleep(.25)
    strategy_text = next((value for value in _texts(window) if "価格指数" in value and "適用中" in value), None)
    if not strategy_text or "価格指数 105" not in strategy_text:
        raise RuntimeError("Applying the business strategy did not update its visible summary")
    passed("strategy_controls", {"summary": strategy_text, "price_index_selected": slider_value})

    _invoke_named(window, r"^保存$")
    time.sleep(.25)
    saved_text = _texts(window)
    if not any("保存済み" in value for value in saved_text):
        raise RuntimeError("Explicit Save did not expose the saved status")
    saved_week = _week(saved_text)
    passed("save_state", {"saved_week": saved_week, "saved_status_visible": True})

    old_pid = int(args.process_id)
    window.close()
    if not _wait_for_pid(old_pid):
        raise RuntimeError("Normal window close did not exit the packaged game process")
    subprocess.Popen(["explorer.exe", f"shell:AppsFolder\\{args.app_user_model_id}"],
                     close_fds=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    new_pid = _find_relaunched_process()
    app, window = _window_for_pid(new_pid)
    relaunched = _texts(window)
    restored_week = _week(relaunched)
    if restored_week != saved_week:
        raise RuntimeError("Saved game state was not restored after AUMID relaunch")
    passed("normal_exit_and_relaunch", {"old_process_exited_normally": True, "new_process_id": new_pid})
    passed("save_restore_continuation", {"saved_week": saved_week, "restored_week": restored_week,
                                         "restore_method": "product_local_autosave_on_AUMID_relaunch"})

    _invoke_named(window, r"1\s*週間進める")
    time.sleep(.75)
    continued_week = _week(_texts(window))
    if continued_week != restored_week + 1:
        raise RuntimeError("Gameplay did not continue after restoring the saved state")
    relaunch_screenshot = Path(args.evidence_path).with_name("strategy-market-3d-after-relaunch.png")
    window.capture_as_image().save(relaunch_screenshot)
    screenshots.append({"path": str(relaunch_screenshot),
                        "sha256": hashlib.sha256(relaunch_screenshot.read_bytes()).hexdigest()})
    passed("post_restore_continuation", {"week_after_continue": continued_week})
    return {"schema_version": SCHEMA, "status": "INSTALLED_PACKAGE_FUNCTIONAL_QA_PASS",
            "product": PRODUCT, "candidate_package_sha256": args.package_sha256.lower(),
            "evidence_type": "TEST_SIGNED_DERIVATIVE", "application_id": args.app_user_model_id,
            "checks": checks, "screenshots": screenshots,
            "visual_dpi_review": "NOT_COVERED_REQUIRES_INTERACTIVE_WINDOWS_10_11",
            "fixed_unsigned_package_qa": "NOT_PROVEN_BY_DERIVATIVE",
            "store_write_performed": False, "certification_executed": False, "publish_executed": False,
            "created_at_utc": datetime.now(timezone.utc).isoformat()}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--process-id", type=int, required=True)
    parser.add_argument("--app-user-model-id", required=True)
    parser.add_argument("--package-sha256", required=True)
    parser.add_argument("--evidence-path", type=Path, required=True)
    args = parser.parse_args()
    args.evidence_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        receipt = run(args)
    except Exception as exc:
        receipt = {"schema_version": SCHEMA, "status": "INSTALLED_PACKAGE_FUNCTIONAL_QA_FAILED",
                   "product": PRODUCT, "candidate_package_sha256": args.package_sha256.lower(),
                   "evidence_type": "TEST_SIGNED_DERIVATIVE", "checks": [],
                   "failure": f"{type(exc).__name__}: {str(exc)[:400]}",
                   "store_write_performed": False, "certification_executed": False,
                   "publish_executed": False, "created_at_utc": datetime.now(timezone.utc).isoformat()}
    args.evidence_path.write_text(json.dumps(receipt, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
                                  encoding="utf-8")
    print(json.dumps({"status": receipt["status"], "check_count": len(receipt.get("checks", [])),
                      "evidence_path": str(args.evidence_path)}, ensure_ascii=False))
    return 0 if receipt.get("status") == "INSTALLED_PACKAGE_FUNCTIONAL_QA_PASS" else 2


if __name__ == "__main__":
    raise SystemExit(main())
