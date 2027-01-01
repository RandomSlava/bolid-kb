"""Чистая логика парсинга data/dossier.md и сборки единого payload для портала."""

from __future__ import annotations

import re
from typing import Any

STATUS_ORDER = (
    "УЖЕ КУПЛЕНО",
    "ТВЁРДО",
    "ОРИЕНТИР",
    "РАЗМЫШЛЕНИЕ",
    "НЕЛЬЗЯ",
)

_SOURCE_TAG_RE = re.compile(r"\[[^\[\]]+\]")


def _extract_section(md_text: str, heading_prefix: str, stop_level: int) -> str:
    """Возвращает тело markdown-раздела до следующего заголовка уровня <= stop_level."""
    lines = md_text.splitlines()
    start_idx: int | None = None
    for idx, line in enumerate(lines):
        if line.strip().startswith(heading_prefix):
            start_idx = idx + 1
            break
    if start_idx is None:
        return ""

    collected: list[str] = []
    for line in lines[start_idx:]:
        stripped = line.strip()
        if stripped.startswith("#"):
            hashes = len(stripped) - len(stripped.lstrip("#"))
            if hashes <= stop_level and stripped[hashes:hashes + 1] == " ":
                break
        collected.append(line)
    return "\n".join(collected)


def _split_md_row(line: str) -> list[str]:
    text = line.strip()
    if text.startswith("|"):
        text = text[1:]
    if text.endswith("|"):
        text = text[:-1]
    return [cell.strip() for cell in text.split("|")]


def _is_separator_row(cells: list[str]) -> bool:
    if not cells:
        return False
    return all(bool(re.fullmatch(r":?-{3,}:?", c.replace(" ", ""))) for c in cells)


def _clean_md_text(value: str) -> str:
    cleaned = value.strip()
    cleaned = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1", cleaned)
    cleaned = cleaned.replace("**", "").replace("`", "")
    cleaned = re.sub(r"(?<!\w)\*(?!\s)(.+?)(?<!\s)\*(?!\w)", r"\1", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned.strip()


def _extract_status_tag(raw: str) -> str:
    cleaned = raw.replace("`", "").strip()
    match = re.search(r"\[([^\[\]]+)\]", cleaned)
    return match.group(1).strip() if match else cleaned


def _extract_status_note(raw: str) -> str:
    cleaned = raw.replace("`", "").strip()
    match = re.search(r"\[([^\[\]]+)\]", cleaned)
    if not match:
        return ""
    rest = _clean_md_text(cleaned[match.end():])
    if rest.startswith("(") and rest.endswith(")") and "(" not in rest[1:-1] and ")" not in rest[1:-1]:
        return rest[1:-1].strip()
    return rest


def _extract_sources(raw: str) -> list[str]:
    cleaned = raw.replace("`", "").strip()
    return [m.group(0).strip() for m in _SOURCE_TAG_RE.finditer(cleaned)]


def _parse_markdown_table(section_text: str) -> list[list[str]]:
    rows: list[list[str]] = []
    header_seen = False
    for line in section_text.splitlines():
        stripped = line.strip()
        if not stripped.startswith("|"):
            continue
        cells = _split_md_row(stripped)
        if _is_separator_row(cells):
            header_seen = True
            continue
        if not header_seen:
            # Строка заголовка таблицы
            continue
        if any(cells):
            rows.append(cells)
    return rows


def _parse_sources_registry(md_text: str) -> list[dict[str, str]]:
    section = _extract_section(md_text, "## 0.", stop_level=2)
    items: list[dict[str, str]] = []
    for cells in _parse_markdown_table(section):
        if len(cells) < 6:
            continue
        items.append(
            {
                "id": _clean_md_text(cells[0]),
                "type": _clean_md_text(cells[1]),
                "period": _clean_md_text(cells[2]),
                "source": _clean_md_text(cells[3]),
                "count": _clean_md_text(cells[4]),
                "status": _clean_md_text(cells[5]),
            }
        )
    return items


def _parse_hardware_table(md_text: str, heading_prefix: str) -> list[dict[str, Any]]:
    section = _extract_section(md_text, heading_prefix, stop_level=3)
    items: list[dict[str, Any]] = []
    for cells in _parse_markdown_table(section):
        if len(cells) < 6:
            continue
        items.append(
            {
                "name": _clean_md_text(cells[0]),
                "model": _clean_md_text(cells[1]),
                "specs": _clean_md_text(cells[2]),
                "status": _extract_status_tag(cells[3]),
                "status_note": _extract_status_note(cells[3]),
                "notes": _clean_md_text(cells[4]),
                "sources": _extract_sources(cells[5]),
            }
        )
    return items


def _parse_r1_specs(md_text: str) -> list[dict[str, Any]]:
    section = _extract_section(md_text, "### Справочные цифры старого болида R1", stop_level=3)
    items: list[dict[str, Any]] = []
    for line in section.splitlines():
        stripped = line.strip()
        if not stripped.startswith("- "):
            continue
        body = stripped[2:].strip()
        sources = _extract_sources(body)
        body_no_src = _SOURCE_TAG_RE.sub("", body)
        body_no_src = re.sub(r"\s+([,.;:])", r"\1", body_no_src)
        body_no_src = re.sub(r",\s*([,.;:])", r"\1", body_no_src)
        body_no_src = re.sub(r"\s+", " ", body_no_src).strip().rstrip(",;")
        match = re.match(r"^\*\*(.+?)\*\*:\s*(.+)$", body_no_src)
        if match:
            items.append(
                {
                    "title": _clean_md_text(match.group(1)),
                    "text": _clean_md_text(match.group(2)),
                    "sources": sources,
                }
            )
        else:
            items.append(
                {
                    "title": "",
                    "text": _clean_md_text(body_no_src),
                    "sources": sources,
                }
            )
    return items


def _parse_chronology(md_text: str) -> list[dict[str, str]]:
    section = _extract_section(md_text, "## 7.", stop_level=2)
    items: list[dict[str, str]] = []
    for line in section.splitlines():
        stripped = line.strip()
        if not stripped.startswith("- "):
            continue
        body = stripped[2:].strip()
        match = re.match(r"\*\*(.+?)\*\*:\s*(.+)", body)
        if match:
            items.append(
                {
                    "title": _clean_md_text(match.group(1)),
                    "text": _clean_md_text(match.group(2)),
                }
            )
        else:
            items.append({"title": "", "text": _clean_md_text(body)})
    return items


def _parse_quotes(md_text: str) -> list[dict[str, str]]:
    section = _extract_section(md_text, "## 8.", stop_level=2)
    items: list[dict[str, str]] = []
    for line in section.splitlines():
        stripped = line.strip()
        match = re.match(r"^\d+\.\s+(?:`([^`]+)`|(\[[^\]]+\]))\s*(.+)$", stripped)
        if not match:
            continue
        source = (match.group(1) or match.group(2) or "").strip()
        quote_text = match.group(3).strip().strip("«»\"")
        items.append({"source": source, "text": quote_text})
    return items


def parse_dossier_markdown(md_text: str) -> dict[str, Any]:
    """Извлекает структурированные разделы из markdown-файла data/dossier.md."""
    return {
        "sources_registry": _parse_sources_registry(md_text),
        "hardware_new": _parse_hardware_table(md_text, "### 1.1."),
        "hardware_r1": _parse_hardware_table(md_text, "### 1.2."),
        "r1_specs": _parse_r1_specs(md_text),
        "chronology": _parse_chronology(md_text),
        "quotes": _parse_quotes(md_text),
    }


def compute_kb_stats(subsystems_payload: dict[str, Any]) -> dict[str, Any]:
    """Подсчитывает агрегированную статистику по data/subsystems.json."""
    subsystems = subsystems_payload.get("subsystems") or []
    unique_sources: set[str] = set()
    status_counts = {status: 0 for status in STATUS_ORDER}
    scope_counts: dict[str, int] = {"new_bolid": 0, "r1_lesson": 0}
    canon_count = 0
    open_questions_count = 0
    variants_count = 0

    for sub in subsystems:
        unique_sources.update(sub.get("sources") or [])
        for fact in sub.get("canon") or []:
            canon_count += 1
            st = fact.get("status", "")
            status_counts[st] = status_counts.get(st, 0) + 1
            sc = fact.get("scope", "new_bolid")
            scope_counts[sc] = scope_counts.get(sc, 0) + 1
            unique_sources.update(fact.get("sources") or [])
        for question in sub.get("open_questions") or []:
            open_questions_count += 1
            unique_sources.update(question.get("sources") or [])
        for variant in sub.get("variants") or []:
            variants_count += 1
            unique_sources.update(variant.get("sources") or [])

    return {
        "subsystems_count": len(subsystems),
        "canon_count": canon_count,
        "open_questions_count": open_questions_count,
        "variants_count": variants_count,
        "unique_sources_count": len(unique_sources),
        "status_counts": status_counts,
        "scope_counts": scope_counts,
    }


def build_portal_payload(subsystems_payload: dict[str, Any], dossier_md: str) -> dict[str, Any]:
    """Собирает единый объект данных для API, фронтенда и генераторов ИИ-экспорта."""
    subsystems = subsystems_payload.get("subsystems") or []
    stats = compute_kb_stats(subsystems_payload)
    dossier = parse_dossier_markdown(dossier_md)

    hard_rejections: list[dict[str, Any]] = []
    for sub in subsystems:
        for fact in sub.get("canon") or []:
            if fact.get("status") == "НЕЛЬЗЯ" and fact.get("scope") == "new_bolid":
                hard_rejections.append(
                    {
                        "subsystem_id": sub.get("id", ""),
                        "subsystem_title": sub.get("title", ""),
                        "fact": fact.get("fact", ""),
                        "sources": list(fact.get("sources") or []),
                    }
                )

    return {
        "meta": {
            "project": subsystems_payload.get("project", "bolid-kb"),
            "version": subsystems_payload.get("version", "0.1.0"),
            "updated_at": subsystems_payload.get("updated_at", ""),
            "source_period": subsystems_payload.get("source_period", ""),
        },
        "stats": stats,
        "matrix_schema": subsystems_payload.get("matrix_schema") or {},
        "subsystems": subsystems,
        "dossier": dossier,
        "hard_rejections": hard_rejections,
    }
