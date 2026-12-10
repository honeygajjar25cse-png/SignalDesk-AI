"""Regression tests for untrusted HTML and external URL handling."""
import unittest

from signaldesk_guardrails import escape_untrusted_html, safe_http_url


class UntrustedFeedRenderingTests(unittest.TestCase):
    def test_html_text_escapes_markup_and_quotes(self):
        self.assertEqual(
            escape_untrusted_html('<img src=x onerror="alert(1)">'),
            '&lt;img src=x onerror=&quot;alert(1)&quot;&gt;',
        )

    def test_safe_http_url_accepts_http_and_https(self):
        self.assertEqual(safe_http_url("https://example.org/story"), "https://example.org/story")
        self.assertEqual(safe_http_url("http://example.org/story"), "http://example.org/story")

    def test_safe_http_url_rejects_script_data_and_relative_urls(self):
        for value in ("javascript:alert(1)", "data:text/html,hi", "/relative/path", "//example.org/path"):
            with self.subTest(value=value):
                self.assertIsNone(safe_http_url(value))

    def test_safe_http_url_rejects_credentials_and_bad_ports(self):
        for value in ("https://user:pass@example.org/", "https://example.org:99999/"):
            with self.subTest(value=value):
                self.assertIsNone(safe_http_url(value))

    def test_safe_http_url_rejects_control_characters(self):
        self.assertIsNone(safe_http_url("https://example.org/\\nheader"))


if __name__ == "__main__":
    unittest.main()
