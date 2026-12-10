"""Automated WCAG-oriented smoke audit of the judge-facing Streamlit UI."""
from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


class AccessibilityBrowserAudit(unittest.TestCase):
    @unittest.skipUnless(os.environ.get("AXE_CORE_PATH"), "Run in the dedicated axe-core CI step.")
    def test_judge_desk_has_no_critical_or_serious_axe_violations(self):
        axe_path = os.environ.get("AXE_CORE_PATH")
        if not axe_path or not Path(axe_path).is_file():
            self.fail("AXE_CORE_PATH must point to the pinned axe-core distribution.")
        port = free_port()
        env = os.environ.copy()
        env.update({
            "SIGNALDESK_COMPETITION_MODE": "true",
            "STREAMLIT_BROWSER_GATHER_USAGE_STATS": "false",
            "STREAMLIT_SERVER_HEADLESS": "true",
        })
        env.pop("OPENAI_API_KEY", None)
        process = subprocess.Popen(
            [sys.executable, "-m", "streamlit", "run", str(ROOT / "app.py"),
             "--server.address", "127.0.0.1", "--server.port", str(port),
             "--server.headless", "true", "--browser.gatherUsageStats", "false"],
            cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT,
        )
        url = f"http://127.0.0.1:{port}"
        try:
            deadline = time.monotonic() + 60
            while time.monotonic() < deadline:
                if process.poll() is not None:
                    self.fail("Streamlit exited before accessibility audit.")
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
                page = browser.new_page(viewport={"width": 1440, "height": 1000})
                page.goto(url, wait_until="domcontentloaded", timeout=60000)
                page.get_by_role(
                    "heading", name="SignalDesk AI — Competition Research Desk"
                ).wait_for(timeout=30000)
                page.add_script_tag(path=axe_path)

                audits = []
                for width in (1440, 375):
                    page.set_viewport_size({"width": width, "height": 900})
                    page.wait_for_timeout(500)
                    result = page.evaluate("""async () => {
                      const report = await axe.run(document, {
                        runOnly: { type: 'tag', values: ['wcag2a','wcag2aa','wcag21a','wcag21aa'] }
                      });
                      return {
                        violations: report.violations.map(v => ({
                          id: v.id, impact: v.impact, help: v.help,
                          nodes: v.nodes.slice(0, 8).map(n => ({
                            target: n.target, summary: n.failureSummary
                          }))
                        })),
                        passes: report.passes.length,
                        incomplete: report.incomplete.length
                      };
                    }""")
                    audits.append({"viewport_width": width, **result})

                report = {"standard": "WCAG 2.1 A/AA automated axe-core scan",
                          "audits": audits,
                          "note": "Automated scan only; manual keyboard, screen-reader and reflow review is still required."}
                output = Path(tempfile.gettempdir()) / "signaldesk-accessibility-report.json"
                output.write_text(json.dumps(report, indent=2), encoding="utf-8")
                serious = [
                    {"viewport": audit["viewport_width"], **violation}
                    for audit in audits for violation in audit["violations"]
                    if violation["impact"] in {"critical", "serious"}
                ]
                browser.close()
                self.assertFalse(
                    serious,
                    "Critical/serious accessibility violations found: "
                    + json.dumps(serious, ensure_ascii=False)[:12000],
                )
        finally:
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)


if __name__ == "__main__":
    unittest.main()
