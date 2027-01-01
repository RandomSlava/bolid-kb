"""Чистый SSR-рендерер HTML для ИИ-ботов и первого кадра (stdlib, без I/O)."""

from __future__ import annotations

from html import escape
from typing import Any

SSR_PLACEHOLDER = '<div class="panel loading-box">Загрузка данных портала…</div>'
_HEADER_META_PLACEHOLDER = '<div class="brand-sub" id="header-meta">Загрузка базы знаний…</div>'


def _esc(value: Any) -> str:
    return escape(str(value if value is not None else ""), quote=True)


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


def _render_contribute_ssr() -> str:
    return (
        '<section class="panel">'
        "<h2>Что уже есть и что делать прямо сейчас</h2>"
        "<p>Сначала собираем подтверждённые факты по R1 и новому болиду, потом — расчёты и модели.</p>"
        "<ul>"
        "<li><strong>1. Срочно нужно из роликов R1 (остатки аудита видео):</strong> аудит 28/28 видео R1 в режиме «кадр + речь» завершён — 1 040 фактов в "
        '<a href="https://github.com/RandomSlava/bolid-kb/blob/main/data/r1_audit/negoda_r1_db.csv">data/r1_audit/negoda_r1_db.csv</a> '
        "(подтверждены кадром Dragy 0–100 3.41s / 1/4 11.60s, прижим 295 кг @ 174 км/ч с крыльями и 140 кг @ 180 км/ч без крыльев, титр массы 330 кг + 80 кг пилот, Hoosier R25B, LSD NEW DIFFER 4964→3440 г, Wilwood + balance bar, TAS510, 02i8UZHIhQ4, выхлоп 4-2-1, насос Yamaha, карбоновые диски и титан ВТ-8). "
        "Остались точечные пробелы (кадр весов болида, Ø/толщина Proma и Ø ГТЦ, донор/шлицы полуосей и рейки, жёсткость пружин, база/колея, вес крыльев) и проверка строк со знаком «?» — список и промпты в "
        '<a href="https://github.com/RandomSlava/bolid-kb/blob/main/data/r1_audit/COMMUNITY_TASKS.md">data/r1_audit/COMMUNITY_TASKS.md</a>. '
        "Разделять [ВИДНО В КАДРЕ] и [СКАЗАНО ГОЛОСОМ].</li>"
        "<li><strong>2. Статус по 3D-модели R1 и формату вклада:</strong> 3D-модель R1 с нуля перерисовывать не нужно — Игорь планирует сам скомпоновать и выложить её в общий доступ (#248436). Готовим к ней точную текстовую спецификацию по узлам из видео. Новые факты, замеры, чертежи, расчёты и варианты матрицы присылайте через "
        '<a href="https://github.com/RandomSlava/bolid-kb/issues/new/choose">GitHub Issues</a> или Pull Request (авторство и история правок сохраняются). Для самого Игоря на базе этого собираются короткие текстовые выжимки (он не переходит по ссылкам и не любит лички, #248492).</li>'
        "<li><strong>3. Открытые запросы по новому болиду («Рыжик»):</strong> первичные расчёты по ступичному узлу (Al–Ti–сталь + SKF/Kaydon), секвентальным трансакселям (Kotouč/Samsonas/Gearset, #248528/#248537) и роторам Ø330×28 мм + сухому картеру уже сведены в data/research/ и «Матрицу Игоря». Сейчас особенно нужны: пруфы наличия и цен поставщиков в РФ, подбор ШРУСов/приводов под ~700 л.с., тормозные колодки и необходимость ABS, охлаждение тормозов (воздух vs вода), открытые фото/чертежи ходовой LMP1–LMP3/BR-03, ЭБУ/телеметрия и 3D-сканер ≤ 0,2 мм. Мотор пока на паузе — допустимо снижение планки до ~300+ л.с. без «100 кг блоков управления» (#248448, #248462).</li>"
        "</ul>"
        "</section>"
        '<section class="panel">'
        "<h2>Куда и как присылать вклад</h2>"
        "<ul>"
        "<li><strong>Вводные от Игоря:</strong> правки фактов, первоисточники, купленные «якоря», запреты [НЕЛЬЗЯ], хронология.</li>"
        "<li><strong>Архив R1:</strong> железо, замеры, история ремонта, уроки r1_lesson и открытые вопросы старого болида R1.</li>"
        "<li><strong>Дерево узлов:</strong> инженерные разборы, каталожные даташиты, чертежи, расчёты и ответы на вопросы по 9 узлам.</li>"
        "<li><strong>Матрица Игоря:</strong> готовые инженерные варианты (JSON из формы черновика) и пруфы поставщиков (TTL 14 дней).</li>"
        "<li><strong>Этап 3: 3D и симуляции (в плане):</strong> файлы STEP / DXF / GLB и архивы FEA/CFD (будущее хранилище 250 ГБ).</li>"
        "</ul>"
        '<p>Канал отправки: '
        '<a href="https://github.com/RandomSlava/bolid-kb/issues/new/choose">GitHub Issues</a> · '
        '<a href="https://github.com/RandomSlava/bolid-kb">Репозиторий bolid-kb</a></p>'
        "</section>"
    )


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
        _render_contribute_ssr(),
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
