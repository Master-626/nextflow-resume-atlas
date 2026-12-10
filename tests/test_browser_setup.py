"""Browser availability policy, tested offline without requiring the Playwright SDK."""
import importlib.util
import os
from pathlib import Path
import unittest
from unittest import mock


spec = importlib.util.spec_from_file_location(
    "atlas_browser_acceptance", Path(__file__).with_name("test_ui_browser.py")
)
browser_checks = importlib.util.module_from_spec(spec)
spec.loader.exec_module(browser_checks)


class BrowserError(Exception):
    """Stand-in for Playwright's launch exception when its SDK is not installed."""


class BrowserSetup(unittest.TestCase):
    def setUp(self):
        environment = mock.patch.dict(os.environ, {
            "ATLAS_REQUIRE_BROWSER": "0", "ATLAS_BROWSER_EXE": "",
        })
        environment.start()
        self.addCleanup(environment.stop)
        error_type = mock.patch.object(browser_checks, "PlaywrightError", BrowserError)
        error_type.start()
        self.addCleanup(error_type.stop)
        self.playwright = mock.Mock()

    def missing_browser(self):
        error = BrowserError("BrowserType.launch: Executable doesn't exist at /managed/chromium")
        self.playwright.chromium.launch.side_effect = error
        return error

    def test_optional_missing_managed_browser_skips(self):
        self.missing_browser()
        with self.assertRaisesRegex(unittest.SkipTest, "Chromium executable is not installed"):
            browser_checks._launch_chromium(self.playwright)

    def test_required_missing_managed_browser_fails(self):
        error = self.missing_browser()
        os.environ["ATLAS_REQUIRE_BROWSER"] = "1"
        with self.assertRaises(BrowserError) as caught:
            browser_checks._launch_chromium(self.playwright)
        self.assertIs(caught.exception, error)

    def test_explicit_executable_failure_is_not_skipped(self):
        error = self.missing_browser()
        os.environ["ATLAS_BROWSER_EXE"] = "/chosen/chromium"
        with self.assertRaises(BrowserError) as caught:
            browser_checks._launch_chromium(self.playwright)
        self.assertIs(caught.exception, error)
        self.playwright.chromium.launch.assert_called_once_with(executable_path="/chosen/chromium")

    def test_unrelated_launch_failures_are_not_skipped(self):
        errors = [
            BrowserError("BrowserType.launch: Browser closed unexpectedly"),
            BrowserError("BrowserType.launch: Host system is missing dependencies"),
            RuntimeError("BrowserType.launch: Executable doesn't exist at /managed/chromium"),
        ]
        for error in errors:
            with self.subTest(error=str(error)):
                self.playwright.chromium.launch.side_effect = error
                with self.assertRaises(type(error)) as caught:
                    browser_checks._launch_chromium(self.playwright)
                self.assertIs(caught.exception, error)

    def test_available_managed_browser_launches(self):
        browser = browser_checks._launch_chromium(self.playwright)
        self.assertIs(browser, self.playwright.chromium.launch.return_value)
        self.playwright.chromium.launch.assert_called_once_with(executable_path=None)

    def test_explicit_executable_is_used(self):
        os.environ["ATLAS_BROWSER_EXE"] = "/chosen/chromium"
        browser = browser_checks._launch_chromium(self.playwright)
        self.assertIs(browser, self.playwright.chromium.launch.return_value)
        self.playwright.chromium.launch.assert_called_once_with(executable_path="/chosen/chromium")

    def test_optional_missing_sdk_skips(self):
        with mock.patch.object(browser_checks, "sync_playwright", None):
            with self.assertRaisesRegex(unittest.SkipTest, "SDK not installed"):
                browser_checks.WorkbenchBrowser.setUpClass()

    def test_required_missing_sdk_fails(self):
        os.environ["ATLAS_REQUIRE_BROWSER"] = "1"
        with mock.patch.object(browser_checks, "sync_playwright", None):
            with self.assertRaisesRegex(RuntimeError, "requires playwright and Chromium"):
                browser_checks.WorkbenchBrowser.setUpClass()
