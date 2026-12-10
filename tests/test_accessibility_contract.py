"""Static accessibility guardrails for Streamlit widget labels."""
import ast
import re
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

    def _assert_contrast(self, foreground_hex, background_hex, minimum=4.5):
        foreground = self._relative_luminance(foreground_hex)
        background = self._relative_luminance(background_hex)
        lighter, darker = max(background, foreground), min(background, foreground)
        ratio = (lighter + 0.05) / (darker + 0.05)
        self.assertGreaterEqual(
            ratio, minimum,
            f"{foreground_hex} on {background_hex}: {ratio:.2f}:1 is below {minimum}:1.",
        )

    def test_text_and_status_palette_meets_aa_on_every_light_surface(self):
        # Page canvas, white cards/sidebar, muted cards, selected navigation.
        backgrounds = ("#f4f7fb", "#ffffff", "#f7faff", "#edf3fa")
        foregrounds = (
            "#243247", "#334155", "#52647b", "#174ea6",
            "#146c43", "#8a4b08", "#a61b1b", "#164e80",
        )
        for background in backgrounds:
            for foreground in foregrounds:
                self._assert_contrast(foreground, background)

    def test_dark_skip_link_and_keyboard_focus_indicator_are_visible(self):
        self._assert_contrast("#ffffff", "#17263d")
        self.assertIn(".skip-link:focus", self.source)
        self.assertIn("outline: 3px solid var(--a11y-focus)", self.source)
        for background in ("#ffffff", "#f4f7fb", "#f7faff", "#080d19", "#0c1323", "#17263d"):
            self._assert_contrast("#3b82f6", background, minimum=3.0)

    def test_dark_surface_text_and_status_colors_meet_aa(self):
        dark_surfaces = ("#080d19", "#0c1323", "#101a2b", "#121d31", "#172641")
        dark_foregrounds = (
            "#edf2ff", "#b4c2dc", "#9ec5ff", "#75d6a4", "#ff9ba7", "#ffd07a",
        )
        for background in dark_surfaces:
            for foreground in dark_foregrounds:
                self._assert_contrast(foreground, background)

    def test_dark_and_light_surfaces_are_scoped_separately(self):
        self.assertIn("--a11y-dark-primary: #edf2ff", self.source)
        self.assertIn("--a11y-dark-secondary: #b4c2dc", self.source)
        self.assertIn('section[data-testid="stSidebar"] *', self.source)
        self.assertIn(".stApp .workflow-card p", self.source)
        self.assertIn(".stApp .panel", self.source)
        self.assertIn('[data-testid="stMarkdownContainer"] p', self.source)
        self.assertIn('[data-testid="stMetricLabel"] p', self.source)
        self.assertIn('[data-testid="stMetricValue"]', self.source)
        self.assertIn('.stApp div[data-testid="stAlert"]', self.source)

    def test_button_gradient_and_sidebar_brand_have_readable_text(self):
        self._assert_contrast("#ffffff", "#1f5ec4")
        self._assert_contrast("#ffffff", "#5c3ac5")
        self._assert_contrast("#ffffff", "#174ea6")
        self.assertIn("background:#174ea6", self.source)

    def test_every_page_accent_keeps_button_text_legible(self):
        accents = (
            "#63b8ff", "#42e0c1", "#ffad66", "#b69aff", "#4f9ee8",
            "#ffc66d", "#7ce0a0", "#62d6e8", "#ff8297", "#c0a6ff",
        )
        for accent in accents:
            self._assert_contrast("#17263d", accent)

    def test_accessibility_styles_cover_alerts_charts_tables_and_states(self):
        required_contracts = (
            "--a11y-text-primary: #243247",
            "--a11y-text-secondary: #52647b",
            "--a11y-link: #174ea6",
            "--a11y-success: #146c43",
            "--a11y-warning: #8a4b08",
            "--a11y-danger: #a61b1b",
            'div[data-testid="stAlert"]',
            '[data-testid="stVegaLiteChart"]',
            '[data-testid="stDataFrame"]',
            '[aria-disabled="true"]',
            '[aria-selected="true"]',
        )
        for contract in required_contracts:
            self.assertIn(contract, self.source)
        config = APP_PATH.parent / ".streamlit" / "config.toml"
        self.assertTrue(config.exists(), "Streamlit chart theme must be configured.")
        config_text = config.read_text(encoding="utf-8")
        self.assertIn('textColor = "#243247"', config_text)
        self.assertIn('backgroundColor = "#f4f7fb"', config_text)
        chart_colors = []
        for line in config_text.splitlines():
            if line.startswith("chartCategoricalColors") or line.startswith("chartSequentialColors"):
                chart_colors.extend(re.findall(r"#[0-9a-fA-F]{6}", line))
        self.assertGreaterEqual(len(chart_colors), 8)
        for chart_color in chart_colors:
            self._assert_contrast(chart_color, "#ffffff", minimum=3.0)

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


    def test_data_tables_have_plain_language_descriptions(self):
        self.assertNotIn("st.dataframe(", self.source)
        self.assertGreaterEqual(self.source.count("st.table("), 5)
        self.assertGreaterEqual(
            self.source.count("table:"),
            5,
            "Each static table needs a nearby plain-language explanation.",
        )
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
