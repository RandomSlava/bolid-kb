"""Быстрые модульные тесты для tools/ssr_html_core.py."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
TOOLS_DIR = PROJECT_ROOT / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from kb_parser_core import build_portal_payload  # noqa: E402
from ssr_html_core import (  # noqa: E402
    SSR_PLACEHOLDER,
    compute_r1_csv_stats,
    render_ssr_index_html,
    render_ssr_main_html,
    resolve_portal_copy,
)


class TestSsrHtmlCore(unittest.TestCase):
    def test_escapes_html_and_replaces_placeholder(self) -> None:
        synthetic = {
            "meta": {"project": "<script>alert(1)</script>", "version": "0.1.0", "updated_at": "2027-01-01"},
            "stats": {"subsystems_count": 1, "canon_count": 1, "open_questions_count": 0, "variants_count": 0, "unique_sources_count": 1},
            "dossier": {"hardware_new": [{"name": "<b>Test</b>", "model": "M", "specs": "S", "status": "ТВЁРДО", "notes": "<img src=x>", "sources": ["[s]"]}], "hardware_r1": []},
            "hard_rejections": [],
            "subsystems": [{"id": "s1", "title": "Узел", "scope": "Описание", "canon": [], "open_questions": [], "variants": []}],
        }
        template = f'<html><body><div class="brand-sub" id="header-meta">Загрузка базы знаний…</div><main>{SSR_PLACEHOLDER}</main></body></html>'
        html = render_ssr_index_html(template, synthetic)
        self.assertNotIn("<script>alert(1)</script>", html)
        self.assertNotIn("<img src=x>", html)
        self.assertNotIn("Загрузка данных портала…", html)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", html)
        self.assertIn("1 canon", html)

    def test_real_data_contains_anchors_r1_and_subsystems(self) -> None:
        sub_raw = json.loads((PROJECT_ROOT / "data" / "subsystems.json").read_text(encoding="utf-8"))
        dos_raw = (PROJECT_ROOT / "data" / "dossier.md").read_text(encoding="utf-8")
        template = (PROJECT_ROOT / "web" / "index.html").read_text(encoding="utf-8")
        copy_raw = json.loads((PROJECT_ROOT / "data" / "portal_copy.json").read_text(encoding="utf-8"))
        csv_raw = (PROJECT_ROOT / "data" / "r1_audit" / "negoda_r1_db.csv").read_text(encoding="utf-8-sig")
        payload = build_portal_payload(sub_raw, dos_raw)
        r1_stats = compute_r1_csv_stats(csv_raw)
        payload["portal_copy"] = resolve_portal_copy(copy_raw, kb_stats=payload["stats"], r1_stats=r1_stats)

        main_html = render_ssr_main_html(payload)
        full_html = render_ssr_index_html(template, payload)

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
            "Архив R1",
            "320–340 кг",
            "1,7 g",
            "Куда и как присылать вклад",
            "Что уже есть и что делать прямо сейчас",
            "Аудит роликов R1 (остатки и перепроверка)",
            "Перепроверка всей собранной информации",
            "требует перепроверки",
            "02i8UZHIhQ4",
            "28/28",
            "1 030 строк",
            "разделять «Кадр» и «Со слов»",
            "data/r1_audit/COMMUNITY_TASKS.md",
            "https://github.com/RandomSlava/bolid-kb/issues/new/choose",
            "Этап 3",
            "/llms.txt",
            "/spec.json",
            "/SKILL.md",
        ):
            self.assertIn(needle, main_html)
            self.assertIn(needle, full_html)

        self.assertNotIn("Срочно нужно из роликов R1", main_html)
        self.assertNotIn("Срочно нужно из роликов R1", full_html)
        self.assertNotIn("TAS510, 02i8UZHIhQ4", main_html)
        self.assertNotIn("[ВИДНО В КАДРЕ]", main_html)

        self.assertIn('data-tab="archive_r1"', full_html)
        self.assertIn('id="open-contribute-modal"', full_html)

        for sub in sub_raw["subsystems"]:
            self.assertIn(sub["title"], main_html)
        self.assertNotIn("Загрузка данных портала…", full_html)


if __name__ == "__main__":
    unittest.main()
