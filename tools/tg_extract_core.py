"""Чистая логика обработки JSON-экспорта Telegram Desktop (без FS/сети/печати)."""

from __future__ import annotations

from typing import Any

CHANNEL_MARKER = "<channel>"


def flatten_text(text_field: Any) -> str:
    """Превращает поле `text` из Telegram JSON (str или list) в обычный текст."""
    if text_field is None:
        return ""
    if isinstance(text_field, str):
        return text_field.strip()
    if not isinstance(text_field, list):
        return str(text_field).strip()

    parts: list[str] = []
    for item in text_field:
        if isinstance(item, str):
            parts.append(item)
        elif isinstance(item, dict):
            text = str(item.get("text") or "")
            href = str(item.get("href") or "").strip()
            if item.get("type") == "text_link" and href and href not in text:
                parts.append(f"{text} ({href})")
            else:
                parts.append(text)
    return "".join(parts).strip()


def extract_attachment_note(msg: dict[str, Any]) -> str:
    """Возвращает короткую пометку о вложении, если оно есть в сообщении."""
    if msg.get("photo"):
        return "[вложение: photo]"
    media_type = str(msg.get("media_type") or "").strip()
    if media_type:
        return f"[вложение: {media_type}]"
    file_name = str(msg.get("file") or "").strip()
    if file_name and file_name != "(File not included. Change data exporting settings to download.)":
        return f"[вложение: file ({file_name})]"
    mime_type = str(msg.get("mime_type") or "").strip()
    if mime_type:
        return f"[вложение: {mime_type}]"
    if file_name:
        return "[вложение: file]"
    return ""


def _msg_date(msg: dict[str, Any]) -> str:
    raw = str(msg.get("date") or "")
    return raw[:10] if len(raw) >= 10 else raw


def _truncate_text(text: str, max_chars: int) -> str:
    if max_chars <= 0 or len(text) <= max_chars:
        return text
    if max_chars <= 1:
        return "…"
    return text[: max_chars - 1].rstrip() + "…"


def summarize_authors(messages: list[dict[str, Any]], top_n: int = 25) -> list[dict[str, Any]]:
    """Группирует обычные сообщения по `(from_id, from)` и сортирует по убыванию числа."""
    stats: dict[tuple[str, str], dict[str, Any]] = {}
    for msg in messages:
        if msg.get("type") != "message":
            continue
        author_id = str(msg.get("from_id") or "").strip() or CHANNEL_MARKER
        author_name = str(msg.get("from") or "").strip() or CHANNEL_MARKER
        key = (author_id, author_name)
        date_str = _msg_date(msg)
        row = stats.get(key)
        if row is None:
            stats[key] = {
                "author_id": author_id,
                "author": author_name,
                "count": 1,
                "first_date": date_str,
                "last_date": date_str,
            }
        else:
            row["count"] += 1
            if date_str and (not row["first_date"] or date_str < row["first_date"]):
                row["first_date"] = date_str
            if date_str and (not row["last_date"] or date_str > row["last_date"]):
                row["last_date"] = date_str

    ordered = sorted(
        stats.values(),
        key=lambda item: (-item["count"], item["author"], item["author_id"]),
    )
    return ordered[: max(0, top_n)]


def extract_author_entries(
    messages: list[dict[str, Any]],
    author_ids: set[str] | None = None,
    author_name_substr: str | None = None,
    author_names_exact: set[str] | None = None,
    include_channel_posts: bool = False,
    since_date: str | None = None,
    keywords: list[str] | None = None,
    include_reply_context: bool = True,
    max_reply_chars: int = 500,
) -> list[dict[str, Any]]:
    """Фильтрует сообщения нужного автора с анонимизированным контекстом ответа."""
    norm_ids = {aid.strip() for aid in (author_ids or set()) if aid.strip()}
    name_needle = (author_name_substr or "").strip().casefold()
    exact_names = {name.strip().casefold() for name in (author_names_exact or set()) if name.strip()}
    since_clean = (since_date or "").strip()[:10]
    kw_needles = [kw.strip().casefold() for kw in (keywords or []) if kw.strip()]

    by_id: dict[Any, dict[str, Any]] = {}
    if include_reply_context:
        for msg in messages:
            msg_id = msg.get("id")
            if msg_id is not None:
                by_id[msg_id] = msg

    entries: list[dict[str, Any]] = []
    for msg in messages:
        if msg.get("type") != "message":
            continue

        raw_from_id = str(msg.get("from_id") or "").strip()
        raw_from_name = str(msg.get("from") or "").strip()

        matched = False
        if norm_ids and raw_from_id in norm_ids:
            matched = True
        if not matched and exact_names and raw_from_name.casefold() in exact_names:
            matched = True
        if not matched and name_needle and name_needle in raw_from_name.casefold():
            matched = True
        if not matched and include_channel_posts and not raw_from_id:
            matched = True
        if not matched:
            continue

        date_str = _msg_date(msg)
        if since_clean and date_str < since_clean:
            continue

        text = flatten_text(msg.get("text"))
        attachment = extract_attachment_note(msg)
        if not text and not attachment:
            continue

        reply_to_id = msg.get("reply_to_message_id")
        reply_to_text = ""
        if include_reply_context and reply_to_id is not None:
            parent = by_id.get(reply_to_id)
            if parent is not None:
                parent_text = flatten_text(parent.get("text"))
                parent_att = extract_attachment_note(parent)
                combined_parent = " ".join(part for part in (parent_text, parent_att) if part).strip()
                reply_to_text = _truncate_text(combined_parent, max_reply_chars)

        if kw_needles:
            haystack = f"{text}\n{reply_to_text}".casefold()
            if not any(kw in haystack for kw in kw_needles):
                continue

        entries.append(
            {
                "id": msg.get("id"),
                "date": date_str,
                "author": raw_from_name or CHANNEL_MARKER,
                "author_id": raw_from_id or CHANNEL_MARKER,
                "text": text,
                "attachment": attachment,
                "reply_to_id": reply_to_id if reply_to_text else None,
                "reply_to_text": reply_to_text,
            }
        )

    entries.sort(key=lambda item: (item["date"], int(item["id"]) if str(item["id"]).isdigit() else 0))
    return entries


def format_entry_markdown(entry: dict[str, Any]) -> str:
    """Форматирует одну запись в компактный Markdown-блок без чужих PII."""
    msg_id = entry.get("id")
    date_str = entry.get("date") or "unknown-date"
    lines = [f"### [{date_str} | #{msg_id}]"]
    if entry.get("reply_to_text"):
        quoted = str(entry["reply_to_text"]).replace("\n", "\n> ")
        lines.append(f"> Вопрос участника (#{entry['reply_to_id']}): {quoted}")
        lines.append("")
    body_parts = [part for part in (entry.get("text"), entry.get("attachment")) if part]
    lines.append("\n".join(body_parts))
    return "\n".join(lines).strip()


def _build_header(title: str, count: int, part_idx: int | None = None, total_parts: int | None = None) -> str:
    suffix = f" — Часть {part_idx} из {total_parts}" if part_idx is not None and total_parts is not None else ""
    heading = f"# Выгрузка сообщений Игоря{f' ({title})' if title else ''}{suffix}"
    return f"{heading}\n\nЗаписей: {count}\n"


def format_entries_markdown(entries: list[dict[str, Any]], chat_name: str = "") -> str:
    """Форматирует все записи в один Markdown-документ."""
    header = _build_header(chat_name, len(entries))
    if not entries:
        return header + "\n*Совпадений не найдено.*\n"
    blocks = [format_entry_markdown(entry) for entry in entries]
    return header + "\n" + "\n\n---\n\n".join(blocks) + "\n"


def chunk_markdown_entries(
    entries: list[dict[str, Any]],
    max_chars: int = 45000,
    chat_name: str = "",
) -> list[str]:
    """Разбивает записи на Markdown-части не длиннее `max_chars` по границам записей."""
    if not entries:
        return [format_entries_markdown([], chat_name=chat_name)]

    limit = max(1, int(max_chars))
    sep = "\n\n---\n\n"
    # Запас на заголовок «Часть XXX из XXX» и перевод строки.
    header_reserve = len(_build_header(chat_name, len(entries), part_idx=999, total_parts=999)) + 2
    body_budget = max(1, limit - header_reserve)

    raw_chunks: list[list[str]] = []
    current_blocks: list[str] = []
    current_len = 0

    for entry in entries:
        block = format_entry_markdown(entry)
        added_len = len(block) if not current_blocks else len(sep) + len(block)
        if current_blocks and current_len + added_len > body_budget:
            raw_chunks.append(current_blocks)
            current_blocks = [block]
            current_len = len(block)
        else:
            current_blocks.append(block)
            current_len += added_len

    if current_blocks:
        raw_chunks.append(current_blocks)

    total = len(raw_chunks)
    result: list[str] = []
    for idx, blocks in enumerate(raw_chunks, start=1):
        header = _build_header(chat_name, len(blocks), part_idx=idx, total_parts=total)
        result.append(header + "\n" + sep.join(blocks) + "\n")
    return result
