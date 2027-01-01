"""Быстрые модульные тесты для tools/tg_extract_core.py."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parents[1] / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from tg_extract_core import (  # noqa: E402
    chunk_markdown_entries,
    extract_author_entries,
    flatten_text,
    format_entries_markdown,
    summarize_authors,
)


def _sample_messages() -> list[dict]:
    return [
        {
            "id": 1,
            "type": "service",
            "date": "2026-09-01T10:00:00",
            "action": "create_group",
        },
        {
            "id": 10,
            "type": "message",
            "date": "2026-10-01T12:00:00",
            "from": "Секретный Участник",
            "from_id": "user999999",
            "text": "Игорь, какие диски под новый болид берёшь?",
        },
        {
            "id": 11,
            "type": "message",
            "date": "2026-10-01T12:05:00",
            "from": "Игорь Негода",
            "from_id": "user111111",
            "reply_to_message_id": 10,
            "text": [
                "13-е кованые, уже прикинул ",
                {"type": "text_link", "text": "ссылка", "href": "https://example.com/wheel"},
            ],
        },
        {
            "id": 12,
            "type": "message",
            "date": "2026-11-15T09:00:00",
            "from": "Игорь Негода",
            "from_id": "user111111",
            "text": "Приехали тормозные машинки",
            "photo": "(File not included. Change data exporting settings to download.)",
        },
        {
            "id": 13,
            "type": "message",
            "date": "2026-12-01T15:00:00",
            "from": "Игорь Негода",
            "from_id": "user111111",
            "text": "",
        },
        {
            "id": 14,
            "type": "message",
            "date": "2026-12-05T18:00:00",
            "from": "",
            "from_id": "",
            "text": "Пост от имени канала про подшипники",
        },
    ]


class TestTgExtractCore(unittest.TestCase):
    def test_flatten_text_variants(self) -> None:
        self.assertEqual(flatten_text("  привет  "), "привет")
        self.assertEqual(
            flatten_text(
                [
                    "Смотри ",
                    {"type": "bold", "text": "ТУТ"},
                    " ",
                    {"type": "text_link", "text": "чертёж", "href": "https://example.com/cad"},
                    " ",
                    {"type": "text_link", "text": "https://dup.test", "href": "https://dup.test"},
                ]
            ),
            "Смотри ТУТ чертёж (https://example.com/cad) https://dup.test",
        )

    def test_summarize_authors_counts_and_dates(self) -> None:
        summary = summarize_authors(_sample_messages(), top_n=10)
        self.assertEqual(summary[0]["author_id"], "user111111")
        self.assertEqual(summary[0]["count"], 3)
        self.assertEqual(summary[0]["first_date"], "2026-10-01")
        self.assertEqual(summary[0]["last_date"], "2026-12-01")
        self.assertEqual(len(summary), 3)

    def test_extract_anonymizes_reply_context_and_supports_name(self) -> None:
        msgs = _sample_messages()
        by_id = extract_author_entries(msgs, author_ids={"user111111"})
        by_name = extract_author_entries(msgs, author_name_substr="негода")
        self.assertEqual([e["id"] for e in by_id], [11, 12])
        self.assertEqual([e["id"] for e in by_name], [11, 12])

        first = by_id[0]
        self.assertEqual(first["reply_to_id"], 10)
        self.assertIn("какие диски", first["reply_to_text"])
        self.assertNotIn("Секретный Участник", str(first))
        self.assertNotIn("user999999", str(first))

        rendered = format_entries_markdown(by_id, chat_name="Закрытый чат")
        self.assertIn("Вопрос участника (#10)", rendered)
        self.assertNotIn("Секретный Участник", rendered)
        self.assertNotIn("user999999", rendered)
        self.assertIn("https://example.com/wheel", rendered)

    def test_since_keywords_and_attachments(self) -> None:
        msgs = _sample_messages()
        # Ключевое слово находится в вопросе участника (#10), ответ (#11) должен пройти.
        kw_hits = extract_author_entries(msgs, author_ids={"user111111"}, keywords=["диски"])
        self.assertEqual([e["id"] for e in kw_hits], [11])

        recent = extract_author_entries(
            msgs,
            author_ids={"user111111"},
            include_channel_posts=True,
            since_date="2026-11-01",
        )
        self.assertEqual([e["id"] for e in recent], [12, 14])
        self.assertEqual(recent[0]["attachment"], "[вложение: photo]")

    def test_chunk_markdown_entries_preserves_all_without_splitting(self) -> None:
        entries = extract_author_entries(
            _sample_messages(),
            author_ids={"user111111"},
            include_channel_posts=True,
        )
        chunks = chunk_markdown_entries(entries, max_chars=240, chat_name="Чат")
        self.assertGreaterEqual(len(chunks), 2)
        joined = "\n".join(chunks)
        for entry in entries:
            self.assertIn(f"### [{entry['date']} | #{entry['id']}]", joined)
        for idx, chunk in enumerate(chunks, start=1):
            self.assertIn(f"Часть {idx} из {len(chunks)}", chunk)


if __name__ == "__main__":
    unittest.main()
