from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

PORT = 8897
BASE = f"http://127.0.0.1:{PORT}"
SHOT_DIR = Path(__file__).resolve().parent.parent / "screenshots"
SHOT_DIR.mkdir(exist_ok=True)


def run_e2e() -> None:
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "specgate.app:app", "--host", "127.0.0.1", "--port", str(PORT)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    try:
        # Wait for server
        import urllib.request

        for _ in range(30):
            try:
                with urllib.request.urlopen(f"{BASE}/api/health", timeout=1) as resp:
                    if resp.status == 200:
                        break
            except Exception:
                time.sleep(0.3)
        else:
            raise RuntimeError("SpecGate server did not start in time")

        console_errors: list[str] = []
        http_errors: list[str] = []

        with sync_playwright() as p:
            launch_kwargs = {"headless": True}
            try:
                browser = p.chromium.launch(**launch_kwargs)
            except Exception:
                candidates = list(Path.home().glob("Library/Caches/ms-playwright/chromium_headless_shell-*/chrome-headless-shell-*/chrome-headless-shell"))
                candidates += list(Path.home().glob(".cache/ms-playwright/chromium_headless_shell-*/chrome-headless-shell-*/chrome-headless-shell"))
                if not candidates:
                    raise
                browser = p.chromium.launch(headless=True, executable_path=str(sorted(candidates)[-1]))

            def check_page(viewport: dict[str, int], label: str) -> None:
                context = browser.new_context(viewport=viewport)
                page = context.new_page()
                page.on("console", lambda m: console_errors.append(f"[{label}] {m.text}") if m.type == "error" else None)
                page.on("pageerror", lambda e: console_errors.append(f"[{label}] pageerror: {e}"))
                page.on(
                    "response",
                    lambda r: http_errors.append(f"[{label}] {r.status} {r.url}") if r.status >= 400 else None,
                )

                # 1. Personalized Landing Demo
                page.goto(f"{BASE}/?agency=105+Studio&domain=assets.105.studio", wait_until="networkidle")
                assert "105 Studio" in page.inner_text("#heroAgencyPillText")
                assert "assets.105.studio" in page.inner_text("#demoUrlBar")
                page.screenshot(path=str(SHOT_DIR / f"landing_{label}.png"), full_page=False)

                # 2. Agency Dashboard
                page.goto(f"{BASE}/app", wait_until="networkidle")
                assert "Nordic Roast Coffee" in page.content()
                page.screenshot(path=str(SHOT_DIR / f"dashboard_{label}.png"), full_page=False)

                # 3. Live Client Portal
                page.goto(f"{BASE}/p/nordic-roast-shopify", wait_until="networkidle")
                assert "Shopify 2.0 Store Redesign" in page.content()
                page.screenshot(path=str(SHOT_DIR / f"portal_{label}.png"), full_page=False)

                context.close()

            check_page({"width": 1440, "height": 900}, "desktop")
            check_page({"width": 390, "height": 844}, "mobile")
            browser.close()

        if console_errors or http_errors:
            raise AssertionError(f"E2E errors found! console={console_errors}, http={http_errors}")

        print("E2E verification PASSED on Desktop (1440x900) and Mobile (390x844) with 0 console/HTTP errors!")
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()


if __name__ == "__main__":
    run_e2e()
