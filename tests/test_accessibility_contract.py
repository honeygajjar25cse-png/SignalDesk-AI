"""Static accessibility guardrails for Streamlit widget labels."""
import ast
from pathlib import Path
import unittest


APP_PATH = Path(__file__).resolve().parents[1] / "app.py"
WIDGETS_REQUIRING_LABELS = {
    "button", "checkbox", "date_input", "download_button", "file_uploader",
    "form_submit_button", "multiselect", "number_input", "radio", "selectbox",
    "slider", "text_area", "text_input", "time_input", "toggle",
}


class AccessibilityContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = APP_PATH.read_text(encoding="utf-8")
        cls.tree = ast.parse(cls.source)

    def _widget_calls(self):
        for node in ast.walk(self.tree):
            if not isinstance(node, ast.Call):
                continue
            func = node.func
            if (
                isinstance(func, ast.Attribute)
                and isinstance(func.value, ast.Name)
                and func.value.id == "st"
                and func.attr in WIDGETS_REQUIRING_LABELS
            ):
                yield node, func.attr

    def test_interactive_widgets_have_a_visible_label(self):
        missing = []
        for node, name in self._widget_calls():
            label = node.args[0] if node.args else None
            label_kw = next((kw.value for kw in node.keywords if kw.arg == "label"), None)
            if label is None and label_kw is None:
                missing.append(f"{name} at line {node.lineno}")
            elif isinstance(label, ast.Constant) and label.value == "":
                missing.append(f"{name} has an empty label at line {node.lineno}")
        self.assertEqual(missing, [], "Every interactive control needs an accessible label.")

    def test_no_widget_hides_its_label_from_assistive_technology(self):
        violations = []
        for node, name in self._widget_calls():
            for keyword in node.keywords:
                if keyword.arg == "label_visibility":
                    if isinstance(keyword.value, ast.Constant) and keyword.value.value == "collapsed":
                        violations.append(f"{name} at line {node.lineno}")
        self.assertEqual(violations, [], "Do not collapse accessible widget labels.")

    def test_keyboard_focus_and_reduced_motion_styles_exist(self):
        self.assertIn(":focus-visible", self.source)
        self.assertIn("prefers-reduced-motion: reduce", self.source)
        self.assertIn("outline: 3px solid", self.source)

    def test_major_sections_use_semantic_headings(self):
        self.assertIn('<h1', self.source)
        self.assertGreaterEqual(self.source.count('<h2 class="section-heading">'), 10)
        self.assertNotIn('<div class="section-heading">', self.source)

    @staticmethod
    def _relative_luminance(hex_color):
        channels = [int(hex_color[index:index + 2], 16) / 255 for index in (1, 3, 5)]
        linear = [
            channel / 12.92 if channel <= 0.04045
            else ((channel + 0.055) / 1.055) ** 2.4
            for channel in channels
        ]
        return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]

    def test_secondary_text_and_links_meet_light_workspace_contrast(self):
        # The final interface override is light; verify page, panel and sidebar surfaces.
        for background_hex in ("#f4f7fb", "#ffffff", "#f7faff"):
            background = self._relative_luminance(background_hex)
            for foreground_hex in ("#52647b", "#174ea6"):
                foreground = self._relative_luminance(foreground_hex)
                lighter, darker = max(background, foreground), min(background, foreground)
                ratio = (lighter + 0.05) / (darker + 0.05)
                self.assertGreaterEqual(
                    ratio, 4.5,
                    f"{foreground_hex} on {background_hex}: {ratio:.2f}:1 is below 4.5:1.",
                )

    def test_keyboard_and_choice_controls_have_large_targets(self):
        self.assertIn(".stTabs [data-baseweb=\"tab\"]", self.source)
        self.assertIn(".stRadio [role=\"radio\"]", self.source)
        self.assertIn(".stCheckbox [role=\"checkbox\"]", self.source)
        self.assertIn("min-height: 44px", self.source)

    def test_skip_link_allows_keyboard_users_to_bypass_sidebar(self):
        self.assertIn('class="skip-link"', self.source)
        self.assertIn('href="#main-content"', self.source)
        self.assertIn('id="main-content" tabindex="-1"', self.source)
        self.assertIn(".skip-link:focus", self.source)

    def test_interactive_targets_have_minimum_height(self):
        self.assertIn("min-height: 44px", self.source)
        self.assertIn("max-width: 640px", self.source)

    def test_charts_have_text_descriptions(self):
        lines = self.source.splitlines()
        chart_lines = [
            index for index, line in enumerate(lines)
            if "st.line_chart(" in line or "st.bar_chart(" in line
        ]
        self.assertGreaterEqual(len(chart_lines), 5)
        for index in chart_lines:
            nearby = "\n".join(lines[max(0, index - 3):index])
            self.assertIn(
                "st.caption(",
                nearby,
                f"Add a text description before chart at line {index + 1}.",
            )


if __name__ == "__main__":
    unittest.main()
