"""CLI-обёртка для фильтрации JSON и HTML-экспорта Telegram Desktop."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from tg_extract_core import (  # noqa: E402
    chunk_markdown_entries,
    extract_author_entries,
    format_entries_markdown,
    summarize_authors,
)
from tg_html_core import (  # noqa: E402
    extract_html_date_bounds,
    parse_tg_html_document,
    sort_html_names,
)


def _configure_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except OSError:
                pass


def _split_csv(values: list[str] | None) -> list[str]:
    result: list[str] = []
    for raw in values or []:
        for part in raw.split(","):
            cleaned = part.strip()
            if cleaned:
                result.append(cleaned)
    return result


def _load_json_export(path: Path) -> tuple[list[dict[str, Any]], str]:
    with path.open("r", encoding="utf-8") as fh:
        payload = json.load(fh)
    if isinstance(payload, dict):
        return (payload.get("messages") or []), str(payload.get("name") or "").strip()
    if isinstance(payload, list):
        return payload, ""
    raise ValueError("Неподдерживаемый формат JSON (ожидается объект с полем messages или список).")


def _load_html_export(paths: list[Path], since_date: str | None = None) -> tuple[list[dict[str, Any]], str]:
    since_clean = (since_date or "").strip()[:10]
    selected = paths

    if since_clean and len(paths) > 1:
        first_match: int | None = None
        for idx, p in enumerate(paths):
            text = p.read_text(encoding="utf-8", errors="replace")
            _, max_date = extract_html_date_bounds(text)
            if max_date and max_date >= since_clean:
                first_match = idx
                break
        if first_match is None:
            return [], ""
        start_idx = max(0, first_match - 2)
        selected = paths[start_idx:]

    all_messages: list[dict[str, Any]] = []
    chat_name = ""
    last_author = ""
    for p in selected:
        html_text = p.read_text(encoding="utf-8", errors="replace")
        msgs, name, last_author = parse_tg_html_document(html_text, initial_author=last_author)
        if name and not chat_name:
            chat_name = name
        all_messages.extend(msgs)
    return all_messages, chat_name


def _load_export(input_path: Path, since_date: str | None = None) -> tuple[list[dict[str, Any]], str]:
    if input_path.is_file():
        suffix = input_path.suffix.lower()
        if suffix == ".json":
            return _load_json_export(input_path)
        if suffix in (".html", ".htm"):
            return _load_html_export([input_path], since_date=since_date)
        raise ValueError(f"Неподдерживаемое расширение файла: {input_path.suffix}")

    if input_path.is_dir():
        json_candidate = input_path / "result.json"
        if json_candidate.is_file():
            return _load_json_export(json_candidate)
        html_names = sort_html_names([p.name for p in input_path.glob("messages*.html") if p.is_file()])
        if html_names:
            return _load_html_export([input_path / n for n in html_names], since_date=since_date)
        raise ValueError(f"В папке не найден ни result.json, ни messages*.html: {input_path}")

    raise FileNotFoundError(f"Путь не найден: {input_path}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Извлечение сообщений нужного автора из JSON или HTML-экспорта Telegram Desktop.",
    )
    parser.add_argument("--input", required=True, help="Путь к result.json, messages*.html или папке ChatExport_*")
    parser.add_argument("--list-authors", action="store_true", help="Показать топ авторов и их from_id")
    parser.add_argument("--top", type=int, default=25, help="Сколько авторов показать (по умолчанию 25)")
    parser.add_argument("--author-id", action="append", default=[], help="Точный from_id автора (можно несколько/через запятую)")
    parser.add_argument("--author-exact", action="append", default=[], help="Точное имя автора (без учёта регистра)")
    parser.add_argument("--author-name", default=None, help="Подстрока имени автора (без учёта регистра)")
    parser.add_argument("--channel-posts", action="store_true", help="Включить посты канала без from_id")
    parser.add_argument("--since", default=None, help="Фильтр по дате: YYYY-MM-DD")
    parser.add_argument("--keywords", default=None, help="Ключевые слова через запятую (по тексту и вопросу)")
    parser.add_argument("--no-reply-context", action="store_true", help="Не подтягивать текст родительского вопроса")
    parser.add_argument("--out", default=None, help="Путь для сохранения Markdown-выжимки")
    parser.add_argument("--chunk-chars", type=int, default=0, help="Разбить на part_XX.md в <out_dir>/chunks/")
    parser.add_argument("--json-out", default=None, help="Дополнительно сохранить извлечённые записи в JSON")
    return parser


def main(argv: list[str] | None = None) -> int:
    _configure_stdio()
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        messages, chat_name = _load_export(Path(args.input), since_date=args.since)
    except (FileNotFoundError, ValueError) as exc:
        print(f"Ошибка: {exc}", file=sys.stderr)
        return 1

    if args.list_authors:
        authors = summarize_authors(messages, top_n=args.top)
        print(f"Чат: {chat_name or '(без названия)'} | Всего записей: {len(messages)}")
        print(f"{'Сообщений':>9}  {'from_id':<24}  {'Период':<23}  Имя")
        print("-" * 84)
        for row in authors:
            period = f"{row['first_date']}..{row['last_date']}"
            print(f"{row['count']:>9}  {row['author_id']:<24}  {period:<23}  {row['author']}")
        return 0

    author_ids = set(_split_csv(args.author_id))
    author_exact = set(_split_csv(args.author_exact))
    if not author_ids and not author_exact and not args.author_name and not args.channel_posts:
        print(
            "Ошибка: укажите --author-id, --author-exact, --author-name, --channel-posts или --list-authors.",
            file=sys.stderr,
        )
        return 2

    keywords = _split_csv([args.keywords]) if args.keywords else None
    entries = extract_author_entries(
        messages=messages,
        author_ids=author_ids or None,
        author_names_exact=author_exact or None,
        author_name_substr=args.author_name,
        include_channel_posts=args.channel_posts,
        since_date=args.since,
        keywords=keywords,
        include_reply_context=not args.no_reply_context,
    )

    markdown = format_entries_markdown(entries, chat_name=chat_name)
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(markdown, encoding="utf-8")
        print(f"Сохранено записей: {len(entries)} -> {out_path}")

        if args.chunk_chars and args.chunk_chars > 0:
            chunks_dir = out_path.parent / "chunks"
            chunks_dir.mkdir(parents=True, exist_ok=True)
            for old_part in chunks_dir.glob("part_*.md"):
                old_part.unlink()
            chunks = chunk_markdown_entries(entries, max_chars=args.chunk_chars, chat_name=chat_name)
            for idx, content in enumerate(chunks, start=1):
                part_path = chunks_dir / f"part_{idx:02d}.md"
                part_path.write_text(content, encoding="utf-8")
            print(f"Создано частей: {len(chunks)} -> {chunks_dir}")
    else:
        print(markdown)

    if args.json_out:
        json_path = Path(args.json_out)
        json_path.parent.mkdir(parents=True, exist_ok=True)
        json_path.write_text(json.dumps(entries, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"JSON сохранён: {json_path}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
