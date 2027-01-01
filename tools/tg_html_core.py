"""Чистый парсер HTML-экспорта Telegram Desktop (`messages*.html`, без FS/печати)."""

from __future__ import annotations

import re
from html.parser import HTMLParser
from typing import Any

_FILE_NUM_RE = re.compile(r"^messages(\d*)\.html$", re.IGNORECASE)
_DATE_TITLE_RE = re.compile(r"(\d{2})\.(\d{2})\.(\d{4})(?:\s+(\d{2}):(\d{2}):(\d{2}))?")
_MSG_ID_RE = re.compile(r"^message(\d+)$")
_REPLY_ID_RE = re.compile(r"go_to_message(\d+)")

_MEDIA_CLASS_SKIP = {"media_wrap", "media_live_location"}


def sort_html_names(names: list[str]) -> list[str]:
    """Сортирует `messages.html` как 1, `messages2.html` как 2, ..., `messagesN.html` как N."""
    matched: list[tuple[int, str]] = []
    for name in names:
        m = _FILE_NUM_RE.match(name)
        if not m:
            continue
        num = 1 if m.group(1) == "" else int(m.group(1))
        matched.append((num, name))
    matched.sort(key=lambda item: (item[0], item[1].lower()))
    return [name for _, name in matched]


def extract_html_date_bounds(html_text: str) -> tuple[str, str]:
    """Быстро находит `(min_date, max_date)` в формате `YYYY-MM-DD` по `title="DD.MM.YYYY ..."`."""
    dates: list[str] = []
    for m in re.finditer(r'title="(\d{2})\.(\d{2})\.(\d{4})\s', html_text):
        day, month, year = m.group(1), m.group(2), m.group(3)
        dates.append(f"{year}-{month}-{day}")
    if not dates:
        return ("", "")
    return (min(dates), max(dates))


def _parse_title_datetime(title: str) -> str:
    m = _DATE_TITLE_RE.search(title)
    if not m:
        return ""
    day, month, year = m.group(1), m.group(2), m.group(3)
    hour, minute, second = m.group(4) or "00", m.group(5) or "00", m.group(6) or "00"
    return f"{year}-{month}-{day}T{hour}:{minute}:{second}"


def _format_link(label: str, href: str) -> str:
    clean_href = href.strip()
    if clean_href.startswith(("http://", "https://")) and clean_href not in label:
        return f"{label} ({clean_href})" if label else clean_href
    return label


class _TgHtmlParser(HTMLParser):
    def __init__(self, initial_author: str = "") -> None:
        super().__init__(convert_charrefs=True)
        self.chat_name: str = ""
        self.messages: list[dict[str, Any]] = []
        self.current_author: str = initial_author.strip()

        self._div_roles: list[str] = []
        self._header_depth: int = 0
        self._msg_depth: int = 0
        self._fwd_depth: int = 0
        self._media_depth: int = 0

        self._chat_title_buf: list[str] = []
        self._author_buf: list[str] = []
        self._text_buf: list[str] = []
        self._fwd_text_buf: list[str] = []
        self._media_title_buf: list[str] = []

        self._link_href: str | None = None
        self._link_target: str | None = None
        self._link_buf: list[str] = []

        self._msg: dict[str, Any] | None = None

    def _active_role(self) -> str:
        return self._div_roles[-1] if self._div_roles else ""

    def _append_to_text_target(self, target: str, piece: str) -> None:
        if target == "text":
            self._text_buf.append(piece)
        elif target == "fwd_text":
            self._fwd_text_buf.append(piece)

    def _text_target(self) -> str | None:
        for role in reversed(self._div_roles):
            if role in ("text", "fwd_text"):
                return role
        return None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag_l = tag.lower()
        attrs_d = {k.lower(): (v or "") for k, v in attrs}

        if tag_l == "br":
            target = self._text_target()
            if target is not None:
                if self._link_target == target:
                    self._link_buf.append("\n")
                else:
                    self._append_to_text_target(target, "\n")
            return

        if tag_l == "a":
            href = attrs_d.get("href", "")
            if self._msg is not None and "reply_to" in self._div_roles:
                m_rep = _REPLY_ID_RE.search(href)
                if m_rep:
                    self._msg["reply_to_message_id"] = int(m_rep.group(1))
            target = self._text_target()
            if target is not None:
                self._link_href = href
                self._link_target = target
                self._link_buf = []
            return

        if tag_l != "div":
            return

        cls = set(attrs_d.get("class", "").split())
        role = ""

        if self._msg_depth == 0:
            if "page_header" in cls:
                role = "page_header"
                self._header_depth += 1
            elif self._header_depth > 0 and "text" in cls and "bold" in cls:
                role = "chat_title"
                self._chat_title_buf = []
            elif "message" in cls:
                if "service" in cls:
                    self.current_author = ""
                    role = "message_service"
                elif "default" in cls:
                    m_id = _MSG_ID_RE.match(attrs_d.get("id", ""))
                    if m_id:
                        self._msg_depth = 1
                        self._msg = {
                            "id": int(m_id.group(1)),
                            "type": "message",
                            "date": "",
                            "from": "",
                            "from_id": "",
                            "text": "",
                            "reply_to_message_id": None,
                            "media_type": "",
                            "_joined": "joined" in cls,
                            "_has_direct_author": False,
                            "_text_parts": [],
                            "_fwd_parts": [],
                        }
                        role = "message_default"
        else:
            if self._msg is not None:
                self._msg_depth += 1
                if self._fwd_depth > 0:
                    self._fwd_depth += 1
                if self._media_depth > 0:
                    self._media_depth += 1

                if self._media_depth > 0:
                    for c in cls:
                        if c.startswith("media_") and c not in _MEDIA_CLASS_SKIP:
                            if not self._msg["media_type"]:
                                self._msg["media_type"] = c[len("media_") :]
                    if "title" in cls and "bold" in cls and not self._msg["media_type"]:
                        role = "media_title"
                        self._media_title_buf = []
                elif self._fwd_depth == 0:
                    if "forwarded" in cls and "body" in cls:
                        self._fwd_depth = 1
                        role = "forwarded_body"
                    elif "media_wrap" in cls:
                        self._media_depth = 1
                        role = "media_wrap"
                    elif "from_name" in cls:
                        role = "from_name"
                        self._author_buf = []
                    elif "date" in cls and "details" in cls and not self._msg["date"]:
                        parsed = _parse_title_datetime(attrs_d.get("title", ""))
                        if parsed:
                            self._msg["date"] = parsed
                    elif "reply_to" in cls:
                        role = "reply_to"
                    elif "text" in cls:
                        role = "text"
                        self._text_buf = []
                else:
                    # Внутри forwarded body чужой from_name намеренно игнорируется.
                    if "media_wrap" in cls:
                        self._media_depth = 1
                        role = "media_wrap"
                    elif "text" in cls:
                        role = "fwd_text"
                        self._fwd_text_buf = []

        self._div_roles.append(role)

    def handle_endtag(self, tag: str) -> None:
        tag_l = tag.lower()
        if tag_l == "a" and self._link_target is not None:
            formatted = _format_link("".join(self._link_buf), self._link_href or "")
            self._append_to_text_target(self._link_target, formatted)
            self._link_href = None
            self._link_target = None
            self._link_buf = []
            return

        if tag_l != "div" or not self._div_roles:
            return

        role = self._div_roles.pop()

        if role == "chat_title":
            title = "".join(self._chat_title_buf).strip()
            if title and not self.chat_name:
                self.chat_name = title
            self._chat_title_buf = []
        elif role == "page_header":
            self._header_depth = max(0, self._header_depth - 1)

        if self._msg is None:
            return

        if role == "from_name":
            author = " ".join("".join(self._author_buf).split()).strip()
            if author:
                self._msg["from"] = author
                self._msg["_has_direct_author"] = True
                self.current_author = author
            self._author_buf = []
        elif role == "text":
            chunk = "".join(self._text_buf).strip()
            if chunk:
                self._msg["_text_parts"].append(chunk)
            self._text_buf = []
        elif role == "fwd_text":
            chunk = "".join(self._fwd_text_buf).strip()
            if chunk:
                self._msg["_fwd_parts"].append(chunk)
            self._fwd_text_buf = []
        elif role == "media_title":
            mt = " ".join("".join(self._media_title_buf).split()).strip()
            if mt and not self._msg["media_type"]:
                self._msg["media_type"] = mt.lower().replace(" ", "_")
            self._media_title_buf = []

        if self._media_depth > 0:
            self._media_depth -= 1
        if self._fwd_depth > 0:
            self._fwd_depth -= 1
        if self._msg_depth > 0:
            self._msg_depth -= 1

        if role == "message_default":
            self._finalize_message()

    def handle_data(self, data: str) -> None:
        if self._link_target is not None:
            self._link_buf.append(data)
            return
        if not self._div_roles:
            return

        role = self._active_role()
        if role == "chat_title":
            self._chat_title_buf.append(data)
        elif role == "from_name":
            self._author_buf.append(data)
        elif role == "media_title":
            self._media_title_buf.append(data)
        else:
            target = self._text_target()
            if target == "text":
                self._text_buf.append(data)
            elif target == "fwd_text":
                self._fwd_text_buf.append(data)

    def _finalize_message(self) -> None:
        msg = self._msg
        self._msg = None
        if msg is None:
            return

        author = msg["from"]
        if not author and msg["_joined"]:
            author = self.current_author
        elif not author and not msg["_joined"]:
            author = self.current_author if msg["_has_direct_author"] else ""

        text_parts: list[str] = []
        if msg["_fwd_parts"]:
            text_parts.append("[переслано] " + "\n".join(msg["_fwd_parts"]))
        if msg["_text_parts"]:
            text_parts.append("\n".join(msg["_text_parts"]))
        full_text = "\n\n".join(text_parts).strip()

        emitted: dict[str, Any] = {
            "id": msg["id"],
            "type": "message",
            "date": msg["date"],
            "from": author,
            "from_id": f"html:{author}" if author else "",
            "text": full_text,
            "reply_to_message_id": msg["reply_to_message_id"],
            "media_type": msg["media_type"],
        }
        self.messages.append(emitted)


def parse_tg_html_document(html_text: str, initial_author: str = "") -> tuple[list[dict[str, Any]], str, str]:
    """Парсит один файл `messages*.html`.

    Возвращает `(messages, chat_name, last_author)`.
    """
    parser = _TgHtmlParser(initial_author=initial_author)
    parser.feed(html_text)
    parser.close()
    return parser.messages, parser.chat_name, parser.current_author
