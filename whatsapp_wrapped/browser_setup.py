"""Prepare WebKit while the user imports a chat. No UI calls on worker threads."""

import re
import subprocess
import sys
from threading import Thread, Timer
from time import perf_counter


def _installed():
    from playwright.sync_api import sync_playwright

    with sync_playwright() as driver:
        browser = driver.webkit.launch()
        browser.close()


class BrowserSetup:
    def __init__(self, stages):
        self.stages = list(stages)
        self.detail = ""
        self.started = perf_counter()
        self.status = "running"
        self.worker = Thread(target=self._prepare, daemon=True)
        self.worker.start()

    def snapshot(self):
        return {
            "stages": self.stages.copy(),
            "detail": self.detail,
            "status": self.status,
            "elapsed": round(perf_counter() - self.started, 1),
        }

    def _install(self, command):
        args = [sys.executable, "-m", "playwright", command, "webkit"]
        with subprocess.Popen(
            args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace"
        ) as proc:
            timeout = Timer(300, proc.kill)
            timeout.start()
            try:
                for line in proc.stdout:
                    # Publish only known installer milestones, never arbitrary command output.
                    if event := installer_event(line):
                        self.detail = event
                if proc.wait():
                    raise RuntimeError("Browser installation failed")
            finally:
                timeout.cancel()

    def _step(self, title, fn):
        t = perf_counter()
        self.detail = title
        fn()
        self.stages.append([title, round(perf_counter() - t, 2)])

    def _prepare(self):
        try:
            self.detail = "Checking for an existing WebKit browser"
            try:
                _installed()
            except Exception:
                self._step("Install Linux libraries", lambda: self._install("install-deps"))
                self._step("Download WebKit", lambda: self._install("install"))
                self._step("Verify browser launch", _installed)
            else:
                self.stages.append(
                    ["Verified installed WebKit", round(perf_counter() - self.started, 2)]
                )
            self.detail = "Ready"
            self.status = "ready"
        except Exception as exc:
            self.detail = f"{self.detail} · {type(exc).__name__}"
            self.status = "failed"


def installer_event(line):
    if "Reading package lists" in line or line.startswith(("Get:", "Hit:")):
        return "Refreshing Linux package lists"
    if "Unpacking " in line or "Setting up " in line:
        match = re.match(r"(?:Unpacking|Setting up) ([\w.+-]+)", line)
        if match:
            return "Installing system library · " + match[1]
    if line.startswith("Downloading"):
        return (
            "Downloading WebKit"
            if "Webkit" in line or "WebKit" in line
            else "Downloading browser components"
        )
    if pct := re.search(r"(\d{1,3}% of [\d.]+ [KMGT]i?B)", line):
        return "Downloading browser components · " + pct[1]
    return None
