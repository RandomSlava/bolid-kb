"""Быстрые модульные тесты для tools/tg_html_core.py."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parents[1] / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from tg_extract_core import extract_author_entries, format_entries_markdown  # noqa: E402
from tg_html_core import (  # noqa: E402
    extract_html_date_bounds,
    parse_tg_html_document,
    sort_html_names,
)

SAMPLE_HTML = """<!DOCTYPE html>
<html>
<body>
  <div class="page_header">
    <div class="content">
      <div class="text bold">Закрытый ЧАТ Негоды</div>
    </div>
  </div>
  <div class="page_body chat_page">
    <div class="history">
      <div class="message default clearfix joined" id="message247840">
        <div class="body">
          <div class="pull_right date details" title="20.12.2026 10:00:00 UTC+04:00">10:00</div>
          <div class="text">Продолжение с прошлого файла</div>
        </div>
      </div>
      <div class="message service" id="message247841">
        <div class="body details">21 December 2026</div>
      </div>
      <div class="message default clearfix" id="message247843">
        <div class="body">
          <div class="pull_right date details" title="21.12.2026 11:00:00 UTC+04:00">11:00</div>
          <div class="from_name">Секретный Спрашивающий</div>
          <div class="text">Какие тормозные машинки взял?</div>
        </div>
      </div>
      <div class="message default clearfix" id="message247844">
        <div class="body">
          <div class="pull_right date details" title="21.12.2026 11:05:00 UTC+04:00">11:05</div>
          <div class="from_name">Игорь Негода</div>
          <div class="reply_to details">
            In reply to <a href="messages211.html#go_to_message247843">this message</a>
          </div>
          <div class="media_wrap clearfix">
            <div class="media clearfix pull_left media_video">
              <div class="fill pull_left"></div>
              <div class="body"><div class="title bold">Video file</div></div>
            </div>
          </div>
          <div class="text">Вот эти,<br>глянь <a href="https://example.com/caliper">лотик</a></div>
        </div>
      </div>
      <div class="message default clearfix joined" id="message247845">
        <div class="body">
          <div class="pull_right date details" title="21.12.2026 11:06:00 UTC+04:00">11:06</div>
          <div class="forwarded body">
            <div class="from_name">Чужой Автор <span class="date details" title="19.12.2026 09:00:00 UTC+04:00">19.12.2026</span></div>
            <div class="text">Текст из пересылки про резину</div>
          </div>
          <div class="text">Мой комментарий</div>
        </div>
      </div>
      <div class="message default clearfix" id="message247846">
        <div class="body">
          <div class="pull_right date details" title="22.12.2026 12:00:00 UTC+04:00">12:00</div>
          <div class="from_name">Игорь Алдатов</div>
          <div class="text">Я другой Игорь</div>
        </div>
      </div>
    </div>
  </div>
</body>
</html>
"""


class TestTgHtmlCore(unittest.TestCase):
    def test_sort_html_names(self) -> None:
        raw = ["messages10.html", "notes.txt", "messages2.html", "messages.html", "messages100.html"]
        self.assertEqual(
            sort_html_names(raw),
            ["messages.html", "messages2.html", "messages10.html", "messages100.html"],
        )

    def test_extract_html_date_bounds(self) -> None:
        self.assertEqual(extract_html_date_bounds(SAMPLE_HTML), ("2026-12-19", "2026-12-22"))
        self.assertEqual(extract_html_date_bounds("<div>no dates</div>"), ("", ""))

    def test_parse_html_handles_joined_forwarded_reply_and_media(self) -> None:
        msgs, chat_name, last_author = parse_tg_html_document(SAMPLE_HTML, initial_author="Игорь Негода")
        self.assertEqual(chat_name, "Закрытый ЧАТ Негоды")
        self.assertEqual(last_author, "Игорь Алдатов")
        self.assertEqual(len(msgs), 5)

        self.assertEqual(msgs[0]["from"], "Игорь Негода")
        self.assertEqual(msgs[0]["id"], 247840)

        reply_msg = msgs[2]
        self.assertEqual(reply_msg["id"], 247844)
        self.assertEqual(reply_msg["reply_to_message_id"], 247843)
        self.assertEqual(reply_msg["media_type"], "video")
        self.assertIn("Вот эти,\nглянь лотик (https://example.com/caliper)", reply_msg["text"])

        fwd_msg = msgs[3]
        self.assertEqual(fwd_msg["id"], 247845)
        self.assertEqual(fwd_msg["from"], "Игорь Негода")
        self.assertIn("[переслано] Текст из пересылки про резину", fwd_msg["text"])
        self.assertIn("Мой комментарий", fwd_msg["text"])

    def test_end_to_end_exact_author_and_anonymization(self) -> None:
        msgs, chat_name, _ = parse_tg_html_document(SAMPLE_HTML, initial_author="Предыдущий")
        entries = extract_author_entries(msgs, author_names_exact={"Игорь Негода"})
        self.assertEqual([e["id"] for e in entries], [247844, 247845])
        rendered = format_entries_markdown(entries, chat_name=chat_name)
        self.assertIn("Вопрос участника (#247843)", rendered)
        self.assertIn("[вложение: video]", rendered)
        self.assertNotIn("Секретный Спрашивающий", rendered)
        self.assertNotIn("Игорь Алдатов", rendered)
        self.assertNotIn("Чужой Автор", rendered)


if __name__ == "__main__":
    unittest.main()
