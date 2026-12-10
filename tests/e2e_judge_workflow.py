"""Real-browser regression test for the judge-facing Competition Desk.

Runs a local Streamlit process in Competition-only presentation, exercises the
synthetic workflow, downloads the evidence ZIP, and verifies its contents.
No organiser data or external AI key is required.
"""
from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import zipfile
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

from playwright.sync_api import sync_playwright


ROOT = Path(__file__).resolve().parents[1]


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


class JudgeWorkflowBrowserTests(unittest.TestCase):
    def test_demo_evidence_download_and_clear_in_real_browser(self):
        port = _free_port()
        env = os.environ.copy()
        env.update({
            "SIGNALDESK_COMPETITION_MODE": "true",
            "STREAMLIT_BROWSER_GATHER_USAGE_STATS": "false",
            "STREAMLIT_SERVER_HEADLESS": "true",
        })
        env.pop("OPENAI_API_KEY", None)
        process = subprocess.Popen(
            [
                sys.executable, "-m", "streamlit", "run", str(ROOT / "app.py"),
                "--server.address", "127.0.0.1",
                "--server.port", str(port),
                "--server.headless", "true",
                "--browser.gatherUsageStats", "false",
            ],
            cwd=ROOT,
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.STDOUT,
        )
        url = f"http://127.0.0.1:{port}"
        try:
            deadline = time.monotonic() + 60
            while time.monotonic() < deadline:
                if process.poll() is not None:
                    self.fail("Streamlit exited before the browser could connect.")
                try:
                    with urlopen(url, timeout=2) as response:
                        if response.status == 200:
                            break
                except (URLError, TimeoutError, OSError):
                    time.sleep(0.5)
            else:
                self.fail("Streamlit did not become healthy within 60 seconds.")

            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                page = browser.new_page(accept_downloads=True)
                page.goto(url, wait_until="domcontentloaded", timeout=60000)
                page.get_by_role(
                    "heading", name="SignalDesk AI — Competition Research Desk"
                ).wait_for(timeout=30000)

                page.get_by_role(
                    "button", name="Load interactive synthetic judge demo"
                ).click()
                page.get_by_text("Judge-visible evidence coverage", exact=True).wait_for(timeout=30000)
                page.get_by_text("Synthetic test data", exact=False).first.wait_for(timeout=30000)

                # Exercise the live Market Shock path a judge will use during scoring.
                shock_title = "Judge-added test shock: unexpected rate increase"
                page.get_by_label("Add a live feed item / Market Shock").fill(shock_title)
                page.get_by_label("Source label").fill("Judge-added live item")
                page.get_by_label("Feed content / claim").fill(
                    "Synthetic browser-test event only; no real market claim."
                )
                page.get_by_label("Feed item type").click()
                page.get_by_role("option", name="Judge-added shock").click()
                page.get_by_role(
                    "button", name="Add item and re-run screening"
                ).click()
                page.get_by_text("Live item added to this session's feed.").wait_for(timeout=30000)
                page.get_by_text(f"Latest screened feed item: {shock_title}", exact=True).wait_for(timeout=30000)

                with page.expect_download(timeout=30000) as download_info:
                    page.get_by_role(
                        "button", name="Download complete judge evidence bundle (ZIP)"
                    ).click()
                download = download_info.value
                self.assertEqual(
                    download.suggested_filename,
                    "signaldesk_judge_evidence_bundle.zip",
                )

                with tempfile.TemporaryDirectory() as temp_dir:
                    archive_path = Path(temp_dir) / download.suggested_filename
                    download.save_as(archive_path)
                    with zipfile.ZipFile(archive_path) as archive:
                        names = set(archive.namelist())
                        self.assertIn("manifest.json", names)
                        self.assertIn("judge_readiness_audit.json", names)
                        manifest = json.loads(archive.read("manifest.json"))
                        self.assertTrue(manifest["synthetic_demo"])
                        self.assertFalse(
                            manifest["privacy"]["raw_uploaded_source_documents_included"]
                        )
                        self.assertFalse(
                            manifest["privacy"]["credentials_or_api_keys_included"]
                        )

                page.get_by_role("button", name="Clear demo").click()
                page.get_by_role(
                    "button", name="Load interactive synthetic judge demo"
                ).wait_for(timeout=30000)
                page.get_by_text(f"Latest screened feed item: {shock_title}", exact=True).wait_for(state="detached", timeout=30000)
                self.assertEqual(page.get_by_text(f"Latest screened feed item: {shock_title}", exact=True).count(), 0)
                browser.close()
        finally:
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)


if __name__ == "__main__":
    unittest.main()
