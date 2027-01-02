"""Чистые генераторы контекста для ИИ: llms.txt, spec.json и SKILL.md."""

from __future__ import annotations

import json
from typing import Any


def _hardware_anchors(portal_data: dict[str, Any]) -> list[dict[str, Any]]:
    items = (portal_data.get("dossier") or {}).get("hardware_new") or []
    return [row for row in items if row.get("status") == "УЖЕ КУПЛЕНО"]


def _format_url(base_url: str, path: str) -> str:
    clean = (base_url or "").rstrip("/")
    return f"{clean}{path}" if clean else path


def render_llms_txt(portal_data: dict[str, Any], base_url: str = "") -> str:
    """Формирует компактный llms.txt с якорями, запретами и открытыми вопросами."""
    meta = portal_data.get("meta") or {}
    stats = portal_data.get("stats") or {}
    anchors = _hardware_anchors(portal_data)
    rejections = portal_data.get("hard_rejections") or []
    subsystems = portal_data.get("subsystems") or []

    lines: list[str] = [
        f"# {meta.get('project', 'bolid-kb')}",
        "",
        (
            "> Открытое КБ нового трекового болида Игоря Негоды (рабочее имя «Рыжик»). "
            "Только подтверждённые факты из Telegram и видео; старый болид R1 помечен отдельно (r1_lesson)."
        ),
        "",
        "## Ключевые ориентиры нового болида",
        "- Габариты: ~5 × 2 м (endurance-класс), ориентировочная база ~2950 мм, псевдодвухместный кокпит.",
        "- Мощность и скорость: 600–700 л.с. (мин. 550 л.с.), макс. скорость 330–335+ км/ч, тормоза с 350 км/ч.",
        "- Масса: желаемый ориентир ~700 кг, реалистичная прикидка 800–900 кг (развесовка смещена назад).",
        f"- Полнота базы (v{meta.get('version', '0.1.0')}, {meta.get('updated_at', '')}): "
        f"{stats.get('subsystems_count', 0)} узлов, {stats.get('canon_count', 0)} фактов canon, "
        f"{stats.get('open_questions_count', 0)} открытых вопросов, "
        f"{stats.get('variants_count', 0)} вариантов матрицы, "
        f"{stats.get('unique_sources_count', 0)} уникальных ссылок.",
        "",
        "## Машиночитаемые экспорты",
        f"- [llms-full.txt]({_format_url(base_url, '/llms-full.txt')}): полная база знаний в чистом Markdown (все факты, таблицы железа нового болида и R1, варианты матрицы, хронология, цитаты).",
        f"- [spec.json]({_format_url(base_url, '/spec.json')}): полная схема узлов, вариантов и Матрицы Игоря.",
        f"- [SKILL.md]({_format_url(base_url, '/SKILL.md')}): инструкция-скилл для любого ИИ-ассистента.",
        f"- [Инженерные справки (/research)]({_format_url(base_url, '/research')}): отдельные глубокие разборы в Markdown (подгружать только по задаче, не засоряют базовый контекст).",
        "",
        "## Якоря (уже купленное железо нового болида)",
    ]

    for row in anchors:
        model = f" — {row['model']}" if row.get("model") and row["model"] != "—" else ""
        specs = f" ({row['specs']})" if row.get("specs") and row["specs"] != "—" else ""
        lines.append(f"- {row['name']}{model}{specs}")

    lines.extend(["", "## Жёсткие запреты [НЕЛЬЗЯ] (не предлагать)"])
    for item in rejections:
        lines.append(f"- [{item.get('subsystem_title', '')}] {item.get('fact', '')}")

    lines.extend(["", "## Подсистемы и открытые вопросы"])
    for sub in subsystems:
        c_cnt = len(sub.get("canon") or [])
        q_list = sub.get("open_questions") or []
        v_cnt = len(sub.get("variants") or [])
        lines.append(f"### {sub.get('title', '')} (`{sub.get('id', '')}`: {c_cnt} canon, {len(q_list)} вопросов, {v_cnt} вариантов)")
        for q in q_list:
            lines.append(f"- {q.get('question', '')}")

    return "\n".join(lines).rstrip() + "\n"


def render_spec_json(portal_data: dict[str, Any]) -> str:
    """Формирует валидный JSON-контекст spec.json в UTF-8."""
    payload = {
        "meta": portal_data.get("meta") or {},
        "stats": portal_data.get("stats") or {},
        "matrix_schema": portal_data.get("matrix_schema") or {},
        "hardware_anchors": _hardware_anchors(portal_data),
        "hard_rejections": portal_data.get("hard_rejections") or [],
        "subsystems": portal_data.get("subsystems") or [],
        "exports": {
            "llms_txt": "/llms.txt",
            "llms_full_txt": "/llms-full.txt",
            "spec_json": "/spec.json",
            "skill_md": "/SKILL.md",
        },
    }
    return json.dumps(payload, ensure_ascii=False, indent=2) + "\n"


def _fmt_sources(sources: list[str] | None) -> str:
    return " ".join(sources) if sources else ""


def _render_hardware_md(rows: list[dict[str, Any]], heading: str) -> list[str]:
    if not rows:
        return []
    out = ["", f"## {heading}"]
    for row in rows:
        model = row.get("model") or "—"
        specs = row.get("specs") or "—"
        status = row.get("status") or ""
        status_note = row.get("status_note") or ""
        status_str = f"{status}: {status_note}" if status_note else status
        notes = row.get("notes") or ""
        srcs = _fmt_sources(row.get("sources"))
        line = f"- **{row.get('name', '')}** [{status_str}] | Модель: {model} | Параметры: {specs}"
        if notes:
            line += f" | Заметки: {notes}"
        if srcs:
            line += f" | Источники: {srcs}"
        out.append(line)
    return out


def render_llms_full_txt(portal_data: dict[str, Any], base_url: str = "") -> str:
    """Формирует полную базу знаний в чистом Markdown без HTML-тегов."""
    meta = portal_data.get("meta") or {}
    stats = portal_data.get("stats") or {}
    dossier = portal_data.get("dossier") or {}
    rejections = portal_data.get("hard_rejections") or []
    subsystems = portal_data.get("subsystems") or []

    lines: list[str] = [
        f"# {meta.get('project', 'bolid-kb')} — полная база знаний (v{meta.get('version', '0.1.0')})",
        "",
        (
            f"> Обновлено: {meta.get('updated_at', '')} | Период источников: {meta.get('source_period', '')} | "
            f"{stats.get('subsystems_count', 0)} подсистем, {stats.get('canon_count', 0)} фактов canon, "
            f"{stats.get('open_questions_count', 0)} открытых вопросов, "
            f"{stats.get('variants_count', 0)} вариантов матрицы, "
            f"{stats.get('unique_sources_count', 0)} уникальных ссылок."
        ),
        "",
        "Связанные экспорты: "
        f"[llms.txt]({_format_url(base_url, '/llms.txt')}) · "
        f"[spec.json]({_format_url(base_url, '/spec.json')}) · "
        f"[SKILL.md]({_format_url(base_url, '/SKILL.md')})",
    ]

    lines.extend(_render_hardware_md(dossier.get("hardware_new") or [], "Железо нового болида («якоря» и проработки)"))
    lines.extend(
        _render_hardware_md(
            dossier.get("hardware_r1") or [],
            "Справочное железо старого болида R1 — НЕ путать с новым болидом",
        )
    )

    if rejections:
        lines.extend(["", f"## Жёсткие запреты [НЕЛЬЗЯ] ({len(rejections)})"])
        for item in rejections:
            srcs = _fmt_sources(item.get("sources"))
            suffix = f" {srcs}" if srcs else ""
            lines.append(f"- [{item.get('subsystem_title', '')}] {item.get('fact', '')}{suffix}")

    lines.extend(["", "## Подсистемы (полный канон, вопросы и варианты)"])
    for sub in subsystems:
        lines.append(f"\n### {sub.get('title', '')} (`{sub.get('id', '')}`)")
        if sub.get("scope"):
            lines.append(f"Область: {sub['scope']}")
        canon = sub.get("canon") or []
        if canon:
            lines.append("#### Канон")
            for c in canon:
                srcs = _fmt_sources(c.get("sources"))
                note = f" (хронология: {c['chronology_note']})" if c.get("chronology_note") else ""
                lines.append(f"- [{c.get('status', '')} | {c.get('scope', '')}] {c.get('fact', '')}{note} {srcs}".rstrip())
        questions = sub.get("open_questions") or []
        if questions:
            lines.append("#### Открытые вопросы")
            for q in questions:
                ctx = f" — {q['context']}" if q.get("context") else ""
                srcs = _fmt_sources(q.get("sources"))
                lines.append(f"- {q.get('question', '')}{ctx} {srcs}".rstrip())
        variants = sub.get("variants") or []
        if variants:
            lines.append("#### Варианты в Матрице Игоря")
            for v in variants:
                mass = f"{v['mass_kg']} кг" if v.get("mass_kg") is not None else "—"
                budget = f"{v['budget_rub']} ₽" if v.get("budget_rub") is not None else "—"
                label = f", {v['status_label']}" if v.get("status_label") else ""
                notes = f" | {v['notes']}" if v.get("notes") else ""
                srcs = _fmt_sources(v.get("sources"))
                lines.append(
                    f"- **{v.get('title', '')}** (сложность {v.get('complexity_1_5')}/5, "
                    f"эффект {v.get('effect_1_5')}/5, масса {mass}, бюджет {budget}, "
                    f"{v.get('availability', '')}{label}){notes} {srcs}".rstrip()
                )

    chronology = dossier.get("chronology") or []
    if chronology:
        lines.extend(["", f"## Хронология изменений решений ({len(chronology)})"])
        for ch in chronology:
            prefix = f"**{ch['title']}:** " if ch.get("title") else ""
            lines.append(f"- {prefix}{ch.get('text', '')}")

    quotes = dossier.get("quotes") or []
    if quotes:
        lines.extend(["", f"## Ключевые дословные цитаты Игоря ({len(quotes)})"])
        for qt in quotes:
            lines.append(f"- {qt.get('source', '')} «{qt.get('text', '')}»")

    return "\n".join(lines).rstrip() + "\n"


def render_skill_md(portal_data: dict[str, Any]) -> str:
    """Формирует готовый SKILL.md для подключения базы знаний болида в любой ИИ."""
    meta = portal_data.get("meta") or {}
    anchors = _hardware_anchors(portal_data)
    rejections = portal_data.get("hard_rejections") or []
    schema_fields = ((portal_data.get("matrix_schema") or {}).get("fields")) or {}

    lines: list[str] = [
        "---",
        "name: bolid-kb-engineer",
        "description: >-",
        "  Инженерный контекст нового болида Игоря Негоды («Рыжик»): канон, купленные якоря,",
        "  жёсткие запреты, открытые вопросы и формат предложений для «Матрицы Игоря».",
        "---",
        "",
        f"# Скилл `bolid-kb-engineer` (база v{meta.get('version', '0.1.0')}, обновлено {meta.get('updated_at', '')})",
        "",
        "## Главные правила работы",
        "1. **Опирайся на купленные якоря.** Ключевые уже купленные узлы нового болида (AP Racing Pro 5000 R `CP9440`, BRAID Forged GT R18 + 335/30 ZR 18 center-lock, готовый карбоновый руль, новая технология монокока) менять без явной причины нельзя.",
        "2. **Не нарушай запреты `[НЕЛЬЗЯ]`.** Перед любым советом проверь список отвергнутых решений ниже — не предлагай их повторно.",
        "3. **Не путай старый R1 и новый болид.** Факты с `scope: \"r1_lesson\"` относятся к старому Yamaha R1 (320–340 кг без пилота) и используются только как уроки и ориентиры.",
        "4. **Честность по данным.** Не выдумывай массы, цены, артикулы и наличие. Если нет свежего подтверждения поставщика (TTL 14 дней), явно ставь `availability: \"yellow\"` или `\"red\"` и `proofs: []`.",
        "5. **Разделяй источник.** Цитируй ссылки в формате `[YYYY-MM-DD | #msg_id]` или `[видео NN]`; не упоминай личные имена/ID участников чата.",
        "",
        "## Купленные якоря нового болида",
    ]

    for row in anchors:
        model = f" — {row['model']}" if row.get("model") and row["model"] != "—" else ""
        lines.append(f"- **{row['name']}**{model}")

    lines.extend(["", "## Жёсткие запреты `[НЕЛЬЗЯ]`"])
    for item in rejections:
        lines.append(f"- **{item.get('subsystem_title', '')}:** {item.get('fact', '')}")

    lines.extend(
        [
            "",
            "## Формат предложения варианта («Матрица Игоря»)",
            "Оформляй инженерные предложения в виде JSON-объекта, совместимого со схемой `matrix_schema`:",
            "",
            "```json",
            "{",
            '  "id": "unique_snake_case_id",',
            '  "title": "Краткое название решения",',
            '  "complexity_1_5": 3,',
            '  "effect_1_5": 4,',
            '  "mass_kg": null,',
            '  "budget_rub": null,',
            '  "availability": "yellow",',
            '  "status_label": "Предложение сообщества",',
            '  "notes": "Инженерное обоснование, плюсы, риски и совместимость с якорями",',
            '  "proofs": [],',
            '  "cad_files": [],',
            '  "simulations": [],',
            '  "sources": []',
            "}",
            "```",
            "",
            "### Расшифровка полей схемы",
        ]
    )

    for key, desc in schema_fields.items():
        lines.append(f"- `{key}` — {desc}")

    return "\n".join(lines).rstrip() + "\n"
