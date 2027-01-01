"""Быстрые модульные тесты для tools/ai_exports_core.py."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
TOOLS_DIR = PROJECT_ROOT / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from ai_exports_core import (  # noqa: E402
    render_llms_full_txt,
    render_llms_txt,
    render_skill_md,
    render_spec_json,
)
from kb_parser_core import build_portal_payload  # noqa: E402


class TestAiExportsCore(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        sub_raw = json.loads((PROJECT_ROOT / "data" / "subsystems.json").read_text(encoding="utf-8"))
        dos_raw = (PROJECT_ROOT / "data" / "dossier.md").read_text(encoding="utf-8")
        cls.portal_data = build_portal_payload(sub_raw, dos_raw)

    def test_render_llms_txt_contains_anchors_rejections_and_questions(self) -> None:
        text = render_llms_txt(self.portal_data, base_url="https://bolid.example")
        self.assertTrue(text.startswith("# Открытое КБ"))
        self.assertIn("AP Racing Pro 5000 R", text)
        self.assertIn("BRAID Forged GT", text)
        self.assertIn("Жёсткие запреты [НЕЛЬЗЯ]", text)
        self.assertIn("Открытые вопросы".lower(), text.lower())
        self.assertIn("https://bolid.example/llms-full.txt", text)
        self.assertIn("https://bolid.example/spec.json", text)
        self.assertIn("https://bolid.example/SKILL.md", text)
        self.assertNotIn("from_id", text)

    def test_render_spec_json_is_valid_utf8_json(self) -> None:
        raw = render_spec_json(self.portal_data)
        parsed = json.loads(raw)
        self.assertEqual(parsed["stats"]["canon_count"], 73)
        self.assertEqual(parsed["stats"]["open_questions_count"], 22)
        self.assertEqual(parsed["stats"]["unique_sources_count"], 301)
        self.assertEqual(len(parsed["subsystems"]), 9)
        self.assertIn("matrix_schema", parsed)
        self.assertIn("hardware_anchors", parsed)
        self.assertEqual(parsed["exports"]["llms_txt"], "/llms.txt")
        self.assertEqual(parsed["exports"]["llms_full_txt"], "/llms-full.txt")

    def test_render_llms_full_txt_has_complete_markdown_without_html(self) -> None:
        text = render_llms_full_txt(self.portal_data, base_url="https://bolid.example")
        for needle in (
            "AP Racing Pro 5000 R",
            "CP9440-2S4L",
            "CP9440-3S4L",
            "2173 г",
            "5,5–6 кг",
            "заказаны 2 шт. на пробу",
            "в работе: макет и передний CAD готовы",
            "BRAID Forged GT",
            "25,00 кг",
            "OZ Racing R13",
            "9,00–9,05 кг",
            "НЕ путать с новым",
            "Хронология изменений решений",
            "Ключевые дословные цитаты Игоря",
            "https://bolid.example/spec.json",
        ):
            self.assertIn(needle, text)
        for sub in self.portal_data["subsystems"]:
            self.assertIn(sub["title"], text)
        self.assertNotIn("<tr>", text)
        self.assertNotIn("<td>", text)

    def test_render_skill_md_has_frontmatter_and_schema(self) -> None:
        text = render_skill_md(self.portal_data)
        self.assertTrue(text.startswith("---\nname: bolid-kb-engineer\n"))
        self.assertIn("AP Racing Pro 5000 R", text)
        self.assertIn("BRAID", text)
        self.assertIn("r1_lesson", text)
        self.assertIn("complexity_1_5", text)
        self.assertIn("TTL 14 дней", text)


if __name__ == "__main__":
    unittest.main()
