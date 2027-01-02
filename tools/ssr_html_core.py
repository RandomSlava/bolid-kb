"""Чистый SSR-рендерер HTML и резолвер текстов портала (stdlib, без I/O)."""

from __future__ import annotations

import csv
import io
import re
from html import escape
from typing import Any

SSR_PLACEHOLDER = '<div class="panel loading-box">Загрузка данных портала…</div>'
_HEADER_META_PLACEHOLDER = '<div class="brand-sub" id="header-meta">Загрузка базы знаний…</div>'
_SAFE_URL_RE = re.compile(r"^https?://", re.IGNORECASE)
_TOKEN_RE = re.compile(r"\{([a-zA-Z0-9_]+)\}")


def _esc(value: Any) -> str:
    return escape(str(value if value is not None else ""), quote=True)


def format_ru_int(value: int) -> str:
    """Форматирует целое число с обычным пробелом между разрядами (1 040)."""
    return f"{int(value):,}".replace(",", " ")


def ru_plural(value: int, one: str, few: str, many: str) -> str:
    """Выбирает форму русского существительного для целого числа."""
    n = abs(int(value)) % 100
    if 11 <= n <= 19:
        return many
    tail = n % 10
    if tail == 1:
        return one
    if 2 <= tail <= 4:
        return few
    return many


def compute_r1_csv_stats(csv_text: str) -> dict[str, int]:
    """Считает актуальные счётчики строк по содержимому negoda_r1_db.csv (без I/O)."""
    cleaned = csv_text.lstrip("\ufeff")
    if not cleaned.strip():
        return {"total": 0, "no_data": 0, "estimates": 0, "val_q": 0, "any_q": 0, "frame": 0, "speech": 0}
    reader = csv.reader(io.StringIO(cleaned), delimiter=";")
    next(reader, None)  # заголовок
    total = no_data = estimates = val_q = any_q = frame = speech = 0
    for row in reader:
        if not any(cell.strip() for cell in row):
            continue
        total += 1
        rel = row[3].strip() if len(row) > 3 else ""
        if rel == "Нет данных":
            no_data += 1
        elif rel == "Оценка":
            estimates += 1
        elif rel == "Кадр":
            frame += 1
        elif rel == "Со слов":
            speech += 1
        if len(row) > 2 and "?" in row[2]:
            val_q += 1
        if any("?" in cell for cell in row):
            any_q += 1
    return {
        "total": total,
        "no_data": no_data,
        "estimates": estimates,
        "val_q": val_q,
        "any_q": any_q,
        "frame": frame,
        "speech": speech,
    }


def _build_template_vars(
    kb_stats: dict[str, Any] | None = None,
    r1_stats: dict[str, int] | None = None,
) -> dict[str, str]:
    kb = kb_stats or {}
    r1 = r1_stats or {}
    r1_rows = int(r1.get("total", 0))
    r1_est = int(r1.get("estimates", 0))
    r1_nd = int(r1.get("no_data", 0))
    r1_vq = int(r1.get("val_q", 0))
    r1_aq = int(r1.get("any_q", 0))
    return {
        "subsystems_count": format_ru_int(int(kb.get("subsystems_count", 0))),
        "canon_count": format_ru_int(int(kb.get("canon_count", 0))),
        "open_questions_count": format_ru_int(int(kb.get("open_questions_count", 0))),
        "variants_count": format_ru_int(int(kb.get("variants_count", 0))),
        "unique_sources_count": format_ru_int(int(kb.get("unique_sources_count", 0))),
        "r1_rows": format_ru_int(r1_rows),
        "r1_rows_word": ru_plural(r1_rows, "строка", "строки", "строк"),
        "r1_estimates": format_ru_int(r1_est),
        "r1_estimates_word": ru_plural(r1_est, "оценку", "оценки", "оценок"),
        "r1_no_data": format_ru_int(r1_nd),
        "r1_no_data_word": ru_plural(r1_nd, "заглушку", "заглушки", "заглушек"),
        "r1_val_q": format_ru_int(r1_vq),
        "r1_val_q_word": ru_plural(r1_vq, "строки", "строк", "строк"),
        "r1_any_q": format_ru_int(r1_aq),
    }


def _interpolate_obj(value: Any, mapping: dict[str, str]) -> Any:
    if isinstance(value, str):
        return _TOKEN_RE.sub(lambda m: mapping.get(m.group(1), m.group(0)), value)
    if isinstance(value, list):
        return [_interpolate_obj(item, mapping) for item in value]
    if isinstance(value, dict):
        return {k: _interpolate_obj(v, mapping) for k, v in value.items()}
    return value


def resolve_portal_copy(
    copy_raw: dict[str, Any],
    kb_stats: dict[str, Any] | None = None,
    r1_stats: dict[str, int] | None = None,
) -> dict[str, Any]:
    """Подставляет живые счётчики КБ и R1 в структуру portal_copy.json."""
    mapping = _build_template_vars(kb_stats=kb_stats, r1_stats=r1_stats)
    return _interpolate_obj(copy_raw, mapping)


def _linkify_text(text: str, ssr_links: dict[str, str]) -> str:
    """Экранирует текст и превращает известные токены в безопасные ссылки <a>."""
    safe_pairs = [
        (token, url)
        for token, url in sorted(ssr_links.items(), key=lambda kv: -len(kv[0]))
        if token and isinstance(url, str) and _SAFE_URL_RE.match(url.strip())
    ]
    if not safe_pairs:
        return _esc(text)
    escaped_map = {_esc(tok): url.strip() for tok, url in safe_pairs}
    pattern = re.compile("|".join(re.escape(tok) for tok in escaped_map))
    escaped_text = _esc(text)
    return pattern.sub(lambda m: f'<a href="{_esc(escaped_map[m.group(0)])}">{m.group(0)}</a>', escaped_text)


def _render_sources(sources: list[str] | None) -> str:
    if not sources:
        return ""
    return " ".join(f'<span class="src-tag">{_esc(s)}</span>' for s in sources)


def _render_hardware_table(rows: list[dict[str, Any]], heading: str) -> str:
    if not rows:
        return ""
    body_rows = []
    for r in rows:
        srcs = _render_sources(r.get("sources"))
        status_note = r.get("status_note") or ""
        status_html = (
            f"{_esc(r.get('status'))} ({_esc(status_note)})"
            if status_note
            else _esc(r.get("status"))
        )
        body_rows.append(
            "<tr>"
            f"<td><strong>{_esc(r.get('name'))}</strong></td>"
            f"<td>{_esc(r.get('model'))}</td>"
            f"<td>{_esc(r.get('specs'))}</td>"
            f"<td>{status_html}</td>"
            f"<td>{_esc(r.get('notes'))} {srcs}</td>"
            "</tr>"
        )
    return (
        '<section class="panel">'
        f"<h2>{_esc(heading)}</h2>"
        '<div class="table-wrap"><table>'
        "<thead><tr><th>Узел</th><th>Модель / артикулы</th><th>Размеры / вес</th><th>Статус</th><th>Заметки и источники</th></tr></thead>"
        f"<tbody>{''.join(body_rows)}</tbody>"
        "</table></div></section>"
    )


def _render_r1_specs(items: list[dict[str, Any]]) -> str:
    if not items:
        return ""
    lis = []
    for item in items:
        title = item.get("title") or ""
        text = item.get("text") or ""
        srcs = _render_sources(item.get("sources"))
        head = f"<strong>{_esc(title)}:</strong> " if title else ""
        lis.append(f"<li>{head}{_esc(text)} {srcs}</li>")
    return (
        '<section class="panel">'
        "<h2>Архив R1: справочные цифры и замеры старого болида (НЕ новый болид)</h2>"
        f"<ul>{''.join(lis)}</ul>"
        "</section>"
    )


def _render_contribute_ssr(portal_copy: dict[str, Any] | None) -> str:
    if not portal_copy:
        return ""
    start_here = portal_copy.get("start_here") or {}
    contribute = portal_copy.get("contribute") or {}
    ssr_links = portal_copy.get("ssr_links") or {}
    parts: list[str] = []

    if start_here:
        todo_html = "".join(
            f"<li><strong>{_esc(item.get('title', ''))}:</strong> "
            f"{_linkify_text(str(item.get('text', '')), ssr_links)}</li>"
            for item in (start_here.get("todo") or [])
        )
        have_html = (
            f"<p>{_esc(start_here['have'])}</p>"
            if start_here.get("have")
            else ""
        )
        parts.append(
            '<section class="panel">'
            f"<h2>{_esc(start_here.get('title', ''))}</h2>"
            f"<p>{_esc(start_here.get('subtitle', ''))}</p>"
            f"<ul>{todo_html}</ul>"
            f"{have_html}"
            "</section>"
        )

    if contribute:
        routes_html = "".join(
            f"<li><strong>{_esc(r.get('title', ''))}:</strong> {_esc(r.get('what', ''))}</li>"
            for r in (contribute.get("routes") or [])
        )
        ch = contribute.get("channel") or {}
        ch_url = str(ch.get("url") or "").strip()
        repo_url = str(ch.get("repoUrl") or "").strip()
        links_list = []
        if _SAFE_URL_RE.match(ch_url):
            links_list.append(f'<a href="{_esc(ch_url)}">GitHub Issues</a>')
        if _SAFE_URL_RE.match(repo_url):
            links_list.append(f'<a href="{_esc(repo_url)}">{_esc(ch.get("repoLabel") or "Репозиторий")}</a>')
        footer = f'<p>Канал отправки: {" · ".join(links_list)}</p>' if links_list else ""
        parts.append(
            '<section class="panel">'
            f"<h2>{_esc(contribute.get('title', ''))}</h2>"
            f"<ul>{routes_html}</ul>"
            f"{footer}"
            "</section>"
        )

    return "".join(parts)


def render_ssr_main_html(portal_data: dict[str, Any]) -> str:
    """Рендерит полную базу знаний внутри <main> без необходимости выполнения JS."""
    meta = portal_data.get("meta") or {}
    stats = portal_data.get("stats") or {}
    dossier = portal_data.get("dossier") or {}
    rejections = portal_data.get("hard_rejections") or []
    subsystems = portal_data.get("subsystems") or []

    parts: list[str] = [
        '<section class="panel">',
        f"<h1>{_esc(meta.get('project', 'bolid-kb'))} (v{_esc(meta.get('version', '0.1.0'))})</h1>",
        f"<p>Обновлено: {_esc(meta.get('updated_at', ''))}. "
        f"Подсистем: {_esc(stats.get('subsystems_count', 0))}, "
        f"фактов canon: {_esc(stats.get('canon_count', 0))}, "
        f"открытых вопросов: {_esc(stats.get('open_questions_count', 0))}, "
        f"вариантов матрицы: {_esc(stats.get('variants_count', 0))}, "
        f"уникальных ссылок: {_esc(stats.get('unique_sources_count', 0))}.</p>",
        '<p>Машиночитаемые экспорты для ИИ: '
        '<a href="/llms.txt">/llms.txt</a> · '
        '<a href="/llms-full.txt">/llms-full.txt</a> · '
        '<a href="/spec.json">/spec.json</a> · '
        '<a href="/SKILL.md">/SKILL.md</a></p>',
        "</section>",
        _render_hardware_table(
            dossier.get("hardware_new") or [],
            "Железо нового болида («якоря» и проработки)",
        ),
        _render_hardware_table(
            dossier.get("hardware_r1") or [],
            "Справочное железо старого болида R1 — НЕ путать с новым болидом",
        ),
        _render_r1_specs(dossier.get("r1_specs") or []),
        _render_contribute_ssr(portal_data.get("portal_copy")),
    ]

    if rejections:
        rej_items = "".join(
            f"<li><strong>[{_esc(it.get('subsystem_title'))}]</strong> "
            f"{_esc(it.get('fact'))} {_render_sources(it.get('sources'))}</li>"
            for it in rejections
        )
        parts.append(
            f'<section class="panel"><h2>Категорические запреты [НЕЛЬЗЯ] ({len(rejections)})</h2>'
            f"<ul>{rej_items}</ul></section>"
        )

    for sub in subsystems:
        canon_items = "".join(
            f"<li><strong>[{_esc(c.get('status'))} | {_esc(c.get('scope'))}]</strong> "
            f"{_esc(c.get('fact'))} {_render_sources(c.get('sources'))}</li>"
            for c in (sub.get("canon") or [])
        )
        q_items = "".join(
            f"<li><strong>{_esc(q.get('question'))}</strong>"
            + (f" — {_esc(q.get('context'))}" if q.get("context") else "")
            + f" {_render_sources(q.get('sources'))}</li>"
            for q in (sub.get("open_questions") or [])
        )
        v_items = "".join(
            f"<li><strong>{_esc(v.get('title'))}</strong> "
            f"(сложность {_esc(v.get('complexity_1_5'))}/5, эффект {_esc(v.get('effect_1_5'))}/5, "
            f"{_esc(v.get('availability'))}"
            + (f", {_esc(v.get('status_label'))}" if v.get("status_label") else "")
            + (f"): {_esc(v.get('notes'))}" if v.get("notes") else ")")
            + f" {_render_sources(v.get('sources'))}</li>"
            for v in (sub.get("variants") or [])
        )
        sub_html = [
            f'<section class="panel"><h2>{_esc(sub.get("title"))} ({_esc(sub.get("id"))})</h2>',
            f'<p class="muted">{_esc(sub.get("scope", ""))}</p>',
        ]
        if canon_items:
            sub_html.append(f"<h3>Подтверждённый канон</h3><ul>{canon_items}</ul>")
        if q_items:
            sub_html.append(f"<h3>Открытые вопросы</h3><ul>{q_items}</ul>")
        if v_items:
            sub_html.append(f"<h3>Варианты в Матрице Игоря</h3><ul>{v_items}</ul>")
        sub_html.append("</section>")
        parts.append("".join(sub_html))

    return "\n".join(parts)


def render_ssr_index_html(template_html: str, portal_data: dict[str, Any]) -> str:
    """Подставляет SSR-контент и сводку в шаблон web/index.html."""
    meta = portal_data.get("meta") or {}
    stats = portal_data.get("stats") or {}
    summary = (
        f"v{_esc(meta.get('version', '0.1.0'))} · {_esc(meta.get('updated_at', ''))} · "
        f"{_esc(stats.get('canon_count', 0))} canon · "
        f"{_esc(stats.get('open_questions_count', 0))} вопросов · "
        f"{_esc(stats.get('unique_sources_count', 0))} ссылок"
    )
    rendered = template_html.replace(
        _HEADER_META_PLACEHOLDER,
        f'<div class="brand-sub" id="header-meta">{summary}</div>',
        1,
    )
    if SSR_PLACEHOLDER in rendered:
        rendered = rendered.replace(SSR_PLACEHOLDER, render_ssr_main_html(portal_data), 1)
    return rendered
