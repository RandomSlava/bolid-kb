"""Быстрые тесты модуля tools/research_core.py и маршрутов /research."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

PROJECT_ROOT = Path(__file__).resolve().parents[1]
TOOLS_DIR = PROJECT_ROOT / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from portal_app import create_app  # noqa: E402
from research_core import (  # noqa: E402
    list_research_docs,
    render_markdown_to_html,
    resolve_research_file,
)


class TestResearchCore(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.research_dir = PROJECT_ROOT / "data" / "research"
        cls.client = TestClient(create_app(rate_limit_per_10s=200))

    def test_list_research_docs_prioritizes_rf_guide(self) -> None:
        docs = list_research_docs(self.research_dir)
        self.assertGreaterEqual(len(docs), 4)
        self.assertEqual(docs[0]["filename"], "hub_bearing_rf_guide.md")
        self.assertEqual(docs[0]["url"], "/research/hub_bearing_rf_guide")
        self.assertEqual(docs[0]["raw_url"], "/research/hub_bearing_rf_guide.md")
        self.assertIn("github.com/RandomSlava/bolid-kb", docs[0]["github_url"])

    def test_resolve_research_file_blocks_traversal(self) -> None:
        for bad in ("../dossier.md", "a/b.md", "..", "", "hub_bearing_rf_guide.py", "..\\dossier.md"):
            self.assertIsNone(resolve_research_file(self.research_dir, bad), f"Должно блокироваться: {bad!r}")

        ok_html = resolve_research_file(self.research_dir, "hub_bearing_rf_guide")
        self.assertIsNotNone(ok_html)
        assert ok_html is not None
        self.assertFalse(ok_html[1])
        self.assertEqual(ok_html[0].name, "hub_bearing_rf_guide.md")

        ok_md = resolve_research_file(self.research_dir, "hub_bearing_rf_guide.md")
        self.assertIsNotNone(ok_md)
        assert ok_md is not None
        self.assertTrue(ok_md[1])

    def test_render_markdown_to_html_escapes_script_and_renders_elements(self) -> None:
        sample = (
            "# Заголовок <script>alert(1)</script>\n\n"
            "Текст с **жирным**, `кодом` и [ссылкой](https://example.com/x).\n\n"
            "| A | B |\n|---|---|\n| 1 | 2 |\n"
        )
        rendered = render_markdown_to_html(sample)
        self.assertNotIn("<script>", rendered)
        self.assertIn("&lt;script&gt;", rendered)
        self.assertIn("<strong>жирным</strong>", rendered)
        self.assertIn("<code>кодом</code>", rendered)
        self.assertIn('href="https://example.com/x"', rendered)
        self.assertIn("<table>", rendered)

    def test_render_markdown_handles_nested_code_parens_relative_links_and_alerts(self) -> None:
        sample = (
            "> [!WARNING]\n"
            "> **Текст**\n\n"
            "**`32012 X`** и [Ozon `SKF`](https://example.com/a_(b))\n\n"
            "См. [guide](./hub_bearing_rf_guide.md).\n\n"
            "*\\*Потери **`32011X`**.*"
        )
        rendered = render_markdown_to_html(sample)
        self.assertIn("<blockquote><strong>Текст</strong></blockquote>", rendered)
        self.assertNotIn("[!WARNING]", rendered)
        self.assertIn("<strong><code>32012 X</code></strong>", rendered)
        self.assertIn('href="https://example.com/a_(b)"', rendered)
        self.assertIn("<code>SKF</code></a>", rendered)
        self.assertIn('<a href="/research/hub_bearing_rf_guide">guide</a>', rendered)
        self.assertIn("<em>*Потери <strong><code>32011X</code></strong>.</em>", rendered)

    def test_all_research_docs_render_without_leaked_markdown(self) -> None:
        import re

        alert_markers = ("[!WARNING]", "[!CAUTION]", "[!NOTE]", "[!TIP]", "[!IMPORTANT]")
        for path in sorted(self.research_dir.glob("*.md")):
            md_text = path.read_text(encoding="utf-8")
            rendered = render_markdown_to_html(md_text)
            stripped = re.sub(r"<pre><code>.*?</code></pre>", "", rendered, flags=re.DOTALL)
            for marker in alert_markers:
                self.assertNotIn(marker, stripped, f"Найден необработанный {marker} в {path.name}")
            self.assertNotIn("`", stripped, f"Найден сырой бэктик в HTML {path.name}")
            self.assertNotIn("./hub_bearing_rf_guide.md", stripped, f"Не переписана относительная ссылка в {path.name}")
            if path.name == "r2_e_axle_tabless_review.md":
                self.assertIn(
                    "https://openinverter.org/wiki/Tesla_Model_S/X_Small_Drive_Unit_(%22SDU%22)",
                    stripped,
                )

    def test_research_routes_and_ai_exports_stay_lean(self) -> None:
        idx = self.client.get("/research")
        self.assertEqual(idx.status_code, 200)
        self.assertIn("text/html", idx.headers.get("content-type", ""))
        self.assertIn("hub_bearing_rf_guide.md", idx.text)

        api = self.client.get("/api/research")
        self.assertEqual(api.status_code, 200)
        self.assertEqual(api.json()["docs"][0]["slug"], "hub_bearing_rf_guide")

        page = self.client.get("/research/hub_bearing_rf_guide")
        self.assertEqual(page.status_code, 200)
        self.assertIn("713 6110 60", page.text)

        raw = self.client.get("/research/hub_bearing_rf_guide.md")
        self.assertEqual(raw.status_code, 200)
        self.assertIn("text/markdown", raw.headers.get("content-type", ""))
        self.assertIn("g18350357051", raw.text)

        self.assertEqual(self.client.get("/research/nonexistent").status_code, 404)
        self.assertEqual(self.client.get("/research/..%2Fdossier.md").status_code, 404)

        llms = self.client.get("/llms.txt")
        self.assertEqual(llms.status_code, 200)
        self.assertIn("/research", llms.text)

        llms_full = self.client.get("/llms-full.txt")
        self.assertEqual(llms_full.status_code, 200)
        self.assertNotIn("one-zap", llms_full.text)
        self.assertNotIn("g18350357051", llms_full.text)

        portal = self.client.get("/api/portal")
        self.assertEqual(portal.status_code, 200)
        self.assertTrue(portal.json()["research_docs"])
        self.assertEqual(portal.json()["research_docs"][0]["slug"], "hub_bearing_rf_guide")


if __name__ == "__main__":
    unittest.main()
