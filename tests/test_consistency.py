"""Автовалидатор согласованности SSOT, счётчиков R1-аудита и лимита 400 строк."""

from __future__ import annotations

import json
import re
import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
TOOLS_DIR = PROJECT_ROOT / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from kb_parser_core import build_portal_payload  # noqa: E402
from ssr_html_core import (  # noqa: E402
    compute_r1_csv_stats,
    format_ru_int,
    render_ssr_main_html,
    resolve_portal_copy,
    ru_plural,
)

FORBIDDEN_GARBAGE = (
    "TAS510, 02i8UZHIhQ4",
    "[ВИДНО В КАДРЕ]",
)

MAX_MODULE_LINES = 400


def _extract_js_string_field(js_text: str, section_marker: str, field_name: str) -> str:
    """Извлекает строковое значение поля внутри JS-объекта START_HERE_CONFIG."""
    idx = js_text.find(section_marker)
    if idx < 0:
        raise AssertionError(f"Не найден блок {section_marker} в labels.js")
    chunk = js_text[idx:]
    pattern = re.compile(rf'\b{re.escape(field_name)}:\s*\n?\s*"((?:\\.|[^"\\])*)"')
    match = pattern.search(chunk)
    if not match:
        raise AssertionError(f"Не найдено поле {field_name} в {section_marker}")
    return json.loads(f'"{match.group(1)}"')


def _extract_js_todo_items(js_text: str) -> list[dict[str, str]]:
    idx = js_text.find("export const START_HERE_CONFIG")
    if idx < 0:
        raise AssertionError("Не найден START_HERE_CONFIG в labels.js")
    todo_idx = js_text.find("todo:", idx)
    end_idx = js_text.find("export const CONTRIBUTE_CONFIG", todo_idx)
    block = js_text[todo_idx:end_idx if end_idx > 0 else len(js_text)]
    items: list[dict[str, str]] = []
    for m in re.finditer(
        r'title:\s*"((?:\\.|[^"\\])*)"\s*,\s*text:\s*"((?:\\.|[^"\\])*)"',
        block,
        flags=re.DOTALL,
    ):
        items.append(
            {
                "title": json.loads(f'"{m.group(1)}"'),
                "text": json.loads(f'"{m.group(2)}"'),
            }
        )
    return items


class TestConsistency(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.sub_raw = json.loads((PROJECT_ROOT / "data" / "subsystems.json").read_text(encoding="utf-8"))
        cls.dos_raw = (PROJECT_ROOT / "data" / "dossier.md").read_text(encoding="utf-8")
        cls.copy_raw = json.loads((PROJECT_ROOT / "data" / "portal_copy.json").read_text(encoding="utf-8"))
        cls.labels_js = (PROJECT_ROOT / "web" / "js" / "labels.js").read_text(encoding="utf-8")
        cls.r1_csv_text = (PROJECT_ROOT / "data" / "r1_audit" / "negoda_r1_db.csv").read_text(encoding="utf-8-sig")
        cls.r1_summary_md = (PROJECT_ROOT / "data" / "r1_audit" / "r1_summary.md").read_text(encoding="utf-8")
        cls.community_md = (PROJECT_ROOT / "data" / "r1_audit" / "COMMUNITY_TASKS.md").read_text(encoding="utf-8")
        cls.readme_md = (PROJECT_ROOT / "README.md").read_text(encoding="utf-8")

        cls.payload = build_portal_payload(cls.sub_raw, cls.dos_raw)
        cls.r1_stats = compute_r1_csv_stats(cls.r1_csv_text)
        cls.resolved_copy = resolve_portal_copy(
            cls.copy_raw,
            kb_stats=cls.payload["stats"],
            r1_stats=cls.r1_stats,
        )
        cls.payload_with_copy = {**cls.payload, "portal_copy": cls.resolved_copy}
        cls.ssr_html = render_ssr_main_html(cls.payload_with_copy)

    def test_pure_helpers_and_no_unresolved_tokens(self) -> None:
        self.assertEqual(format_ru_int(1040), "1 040")
        self.assertEqual(format_ru_int(999), "999")
        self.assertEqual(ru_plural(1, "оценку", "оценки", "оценок"), "оценку")
        self.assertEqual(ru_plural(19, "заглушку", "заглушки", "заглушек"), "заглушек")
        self.assertEqual(ru_plural(63, "оценку", "оценки", "оценок"), "оценки")
        self.assertEqual(ru_plural(10, "заглушку", "заглушки", "заглушек"), "заглушек")

        synthetic_csv = (
            "\ufeffУзел;Деталь;Значение;Достоверность;Источник;Дата;Комментарий\n"
            "ДВС;А;100?;Кадр;vid1 [00:01];2026-01-01;\n"
            "ДВС;Б;Нет данных;Нет данных;vid1 [00:02];2026-01-01;под?\n"
            "ДВС;В;~5 кг;Оценка;vid1 [00:03];2026-01-01;\n"
        )
        stats = compute_r1_csv_stats(synthetic_csv)
        self.assertEqual(stats["total"], 3)
        self.assertEqual(stats["val_q"], 1)
        self.assertEqual(stats["any_q"], 2)
        self.assertEqual(stats["no_data"], 1)
        self.assertEqual(stats["estimates"], 1)

        dumped = json.dumps(self.resolved_copy, ensure_ascii=False)
        leftover = re.findall(r"\{[a-zA-Z0-9_]+\}", dumped)
        self.assertEqual(leftover, [], f"Нераскрытые плейсхолдеры в portal_copy.json: {leftover}")

    def test_start_here_matches_ssot_ssr_and_js_fallback(self) -> None:
        ssot_sh = self.resolved_copy["start_here"]
        for field in ("title", "subtitle", "have", "primaryUrl", "primaryBtn", "r1Btn"):
            js_val = _extract_js_string_field(self.labels_js, "export const START_HERE_CONFIG", field)
            self.assertEqual(js_val, ssot_sh[field], f"Рассинхрон START_HERE.{field} между portal_copy.json и labels.js")

        js_todo = _extract_js_todo_items(self.labels_js)
        self.assertEqual(len(js_todo), len(ssot_sh["todo"]), "Разное число пунктов todo в START_HERE")
        for idx, (ssot_item, js_item) in enumerate(zip(ssot_sh["todo"], js_todo)):
            self.assertEqual(js_item["title"], ssot_item["title"], f"Рассинхрон START_HERE.todo[{idx}].title")
            self.assertEqual(js_item["text"], ssot_item["text"], f"Рассинхрон START_HERE.todo[{idx}].text")

        # SSR должен содержать ключевые заголовки и живые строки SSOT (учитывая html-экранирование / <a>)
        self.assertIn(ssot_sh["title"], self.ssr_html)
        self.assertIn(ssot_sh["subtitle"], self.ssr_html)
        self.assertIn(ssot_sh["have"], self.ssr_html)
        for item in ssot_sh["todo"]:
            self.assertIn(item["title"], self.ssr_html)
        self.assertIn(f'{format_ru_int(self.r1_stats["total"])} ', self.ssr_html)

    def test_no_forbidden_garbage_strings(self) -> None:
        targets = {
            "portal_copy.json": json.dumps(self.copy_raw, ensure_ascii=False),
            "labels.js": self.labels_js,
            "ssr_html_core.py": (TOOLS_DIR / "ssr_html_core.py").read_text(encoding="utf-8"),
            "ssr_output": self.ssr_html,
        }
        for name, text in targets.items():
            for garbage in FORBIDDEN_GARBAGE:
                self.assertNotIn(garbage, text, f"Найден мусор {garbage!r} в {name}")

    def test_r1_counts_match_csv_summary_community_and_readme(self) -> None:
        total = self.r1_stats["total"]
        total_spaced = format_ru_int(total)
        val_q = self.r1_stats["val_q"]
        any_q = self.r1_stats["any_q"]
        no_data = self.r1_stats["no_data"]
        estimates = self.r1_stats["estimates"]

        # r1_summary.md: Строк в CSV: `N`
        m_sum = re.search(r"\*\*Строк в CSV:\*\*\s*`(\d+)`", self.r1_summary_md)
        self.assertIsNotNone(m_sum, "В r1_summary.md не найдена строка 'Строк в CSV'")
        self.assertEqual(int(m_sum.group(1)), total, f"r1_summary.md ({m_sum.group(1)}) != CSV ({total})")

        # COMMUNITY_TASKS.md: Строк в базе / Оценка / Нет данных / ?-строк
        m_ct_total = re.search(r"\*\*Строк в базе:\*\*\s*`(\d+)`", self.community_md)
        self.assertIsNotNone(m_ct_total, "В COMMUNITY_TASKS.md не найдена строка 'Строк в базе'")
        self.assertEqual(int(m_ct_total.group(1)), total)

        m_ct_est = re.search(r"`(\d+)`\s*`Оценка`", self.community_md)
        self.assertIsNotNone(m_ct_est, "В COMMUNITY_TASKS.md не найден счётчик 'Оценка'")
        self.assertEqual(int(m_ct_est.group(1)), estimates)

        m_ct_nd = re.search(r"`(\d+)`\s*заглушек\s*`Нет данных`", self.community_md)
        self.assertIsNotNone(m_ct_nd, "В COMMUNITY_TASKS.md не найден счётчик 'Нет данных'")
        self.assertEqual(int(m_ct_nd.group(1)), no_data)

        m_ct_vq = re.search(r"осталось\s*\*\*(\d+)\s+строк\*\*", self.community_md)
        self.assertIsNotNone(m_ct_vq, "В COMMUNITY_TASKS.md не найден счётчик ?-строк в значении")
        self.assertEqual(int(m_ct_vq.group(1)), val_q)

        m_ct_aq = re.search(r"\(\*\*(\d+)\s+строк[аи]?\*\*,\s*если учитывать все колонки", self.community_md)
        self.assertIsNotNone(m_ct_aq, "В COMMUNITY_TASKS.md не найден счётчик ?-строк по всем колонкам")
        self.assertEqual(int(m_ct_aq.group(1)), any_q)

        # README.md
        self.assertIn(f"{total_spaced} строк", self.readme_md, "README.md: рассинхрон общего числа строк R1")
        self.assertIn(f"{val_q} `?`-строк", self.readme_md, "README.md: рассинхрон числа ?-строк R1")

    def test_module_line_limit_400(self) -> None:
        files = sorted((PROJECT_ROOT / "tools").glob("*.py")) + sorted((PROJECT_ROOT / "web" / "js").glob("*.js"))
        self.assertGreater(len(files), 0)
        offenders: list[str] = []
        for path in files:
            line_count = len(path.read_text(encoding="utf-8").splitlines())
            if line_count > MAX_MODULE_LINES:
                offenders.append(f"{path.relative_to(PROJECT_ROOT)} ({line_count} строк)")
        self.assertEqual(offenders, [], f"Превышен лимит {MAX_MODULE_LINES} строк: {offenders}")


if __name__ == "__main__":
    unittest.main()
