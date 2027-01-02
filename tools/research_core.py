"""Чистый рендерер и маршруты on-demand для инженерных справок data/research/*.md."""

from __future__ import annotations

import html
import re
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import Response

_GITHUB_RESEARCH_BASE = "https://github.com/RandomSlava/bolid-kb/blob/main/data/research"
_PRIORITY_DOCS = ("hub_bearing_rf_guide.md",)
_VALID_NAME_RE = re.compile(r"^[a-zA-Z0-9_-]+(\.md)?$")
_ALERT_MARKER_RE = re.compile(r"^\[!(?:NOTE|TIP|IMPORTANT|WARNING|CAUTION)\]$")
_INLINE_TOKEN_RE = re.compile(
    r"(\\\*"
    r"|`[^`]+`"
    r"|\*\*(?:\\\*|[^*\n]|\*(?!\*))+?\*\*"
    r"|\[[^\]]+\]\((?:https?://(?:[^\s()]+|\([^\s()]*\))+|\./[a-zA-Z0-9_-]+\.md)\)"
    r"|https?://(?:[^\s<>\"()]+|\([^\s<>\"()]*\))+"
    r"|(?<!\*)\*(?!\s|\*)(?:\\\*|`[^`\n]+`|\*\*[^*\n]+?\*\*|[^*\n])+?(?<!\s)\*(?!\*))"
)
_TABLE_SEP_RE = re.compile(r"^\|?[\s:\-|]+\|?$")


def _extract_title(md_text: str, fallback: str) -> str:
    for raw_line in md_text.splitlines():
        line = raw_line.strip()
        if line.startswith("# "):
            return line[2:].strip()
    return fallback


def list_research_docs(research_dir: Path) -> list[dict[str, Any]]:
    """Возвращает компактные метаданные всех Markdown-справок в data/research/."""
    if not research_dir.is_dir():
        return []
    files = [p for p in research_dir.iterdir() if p.is_file() and p.suffix.lower() == ".md"]
    files.sort(key=lambda p: (0 if p.name in _PRIORITY_DOCS else 1, p.name.lower()))
    docs: list[dict[str, Any]] = []
    for path in files:
        text = path.read_text(encoding="utf-8", errors="ignore")
        slug = path.stem
        size_kb = round(path.stat().st_size / 1024.0, 1)
        docs.append(
            {
                "filename": path.name,
                "slug": slug,
                "title": _extract_title(text, slug),
                "size_kb": size_kb,
                "url": f"/research/{slug}",
                "raw_url": f"/research/{path.name}",
                "github_url": f"{_GITHUB_RESEARCH_BASE}/{path.name}",
            }
        )
    return docs


def resolve_research_file(research_dir: Path, name: str) -> tuple[Path, bool] | None:
    """Строго валидирует имя справки и защищает от path traversal."""
    clean = (name or "").strip()
    if not clean or not _VALID_NAME_RE.match(clean):
        return None
    is_raw_md = clean.lower().endswith(".md")
    filename = clean if is_raw_md else f"{clean}.md"
    try:
        base = research_dir.resolve()
        candidate = (base / filename).resolve()
    except OSError:
        return None
    if candidate.parent != base or not candidate.is_file():
        return None
    return candidate, is_raw_md


def _format_inline(raw_text: str, depth: int = 0) -> str:
    if depth > 3:
        return html.escape(raw_text)
    parts: list[str] = []
    pos = 0
    for match in _INLINE_TOKEN_RE.finditer(raw_text):
        if match.start() > pos:
            parts.append(html.escape(raw_text[pos : match.start()]))
        token = match.group(0)
        if token == r"\*":
            parts.append("*")
        elif token.startswith("`") and token.endswith("`"):
            parts.append(f"<code>{html.escape(token[1:-1])}</code>")
        elif token.startswith("**") and token.endswith("**") and len(token) > 4:
            parts.append(f"<strong>{_format_inline(token[2:-2], depth + 1)}</strong>")
        elif token.startswith("["):
            split_idx = token.index("](")
            label = token[1:split_idx]
            href = token[split_idx + 2 : -1]
            inner_label = _format_inline(label, depth + 1)
            if href.startswith("./") and href.endswith(".md"):
                slug = href[2:-3]
                safe_href = html.escape(f"/research/{slug}", quote=True)
                parts.append(f'<a href="{safe_href}">{inner_label}</a>')
            else:
                safe_href = html.escape(href, quote=True)
                parts.append(
                    f'<a href="{safe_href}" target="_blank" rel="noopener noreferrer">{inner_label}</a>'
                )
        elif token.startswith(("http://", "https://")):
            href = token.rstrip(".,;:")
            trail = token[len(href) :]
            safe_href = html.escape(href, quote=True)
            parts.append(
                f'<a href="{safe_href}" target="_blank" rel="noopener noreferrer">{html.escape(href)}</a>'
                f"{html.escape(trail)}"
            )
        elif token.startswith("*") and token.endswith("*") and len(token) > 2:
            parts.append(f"<em>{_format_inline(token[1:-1], depth + 1)}</em>")
        else:
            parts.append(html.escape(token))
        pos = match.end()
    if pos < len(raw_text):
        parts.append(html.escape(raw_text[pos:]))
    return "".join(parts)


def _split_table_row(line: str) -> list[str]:
    stripped = line.strip()
    if stripped.startswith("|"):
        stripped = stripped[1:]
    if stripped.endswith("|"):
        stripped = stripped[:-1]
    return [cell.strip() for cell in stripped.split("|")]


def render_markdown_to_html(md_text: str) -> str:
    """Безопасный чистый рендерер Markdown -> HTML без внешних зависимостей."""
    lines = md_text.splitlines()
    out: list[str] = []
    i = 0
    total = len(lines)
    while i < total:
        raw = lines[i]
        stripped = raw.strip()
        if not stripped:
            i += 1
            continue
        if stripped.startswith("```"):
            i += 1
            code_lines: list[str] = []
            while i < total and not lines[i].strip().startswith("```"):
                code_lines.append(html.escape(lines[i]))
                i += 1
            i += 1
            out.append(f"<pre><code>{chr(10).join(code_lines)}</code></pre>")
            continue
        if stripped in ("---", "***"):
            out.append("<hr>")
            i += 1
            continue
        if stripped.startswith("### "):
            out.append(f"<h3>{_format_inline(stripped[4:].strip())}</h3>")
            i += 1
            continue
        if stripped.startswith("## "):
            out.append(f"<h2>{_format_inline(stripped[3:].strip())}</h2>")
            i += 1
            continue
        if stripped.startswith("# "):
            out.append(f"<h1>{_format_inline(stripped[2:].strip())}</h1>")
            i += 1
            continue
        if stripped.startswith("> "):
            quote_lines: list[str] = []
            while i < total and lines[i].strip().startswith("> "):
                qline = lines[i].strip()[2:].strip()
                if not quote_lines and _ALERT_MARKER_RE.match(qline):
                    i += 1
                    continue
                quote_lines.append(_format_inline(qline))
                i += 1
            if quote_lines:
                out.append(f"<blockquote>{'<br>'.join(quote_lines)}</blockquote>")
            continue
        if "|" in stripped and i + 1 < total and _TABLE_SEP_RE.match(lines[i + 1].strip()) and "-" in lines[i + 1]:
            headers = _split_table_row(stripped)
            i += 2
            rows: list[list[str]] = []
            while i < total and lines[i].strip() and "|" in lines[i]:
                rows.append(_split_table_row(lines[i]))
                i += 1
            thead = "".join(f"<th>{_format_inline(cell)}</th>" for cell in headers)
            body_rows = [
                "<tr>" + "".join(f"<td>{_format_inline(cell)}</td>" for cell in row) + "</tr>"
                for row in rows
            ]
            out.append(
                f'<div class="table-wrap"><table><thead><tr>{thead}</tr></thead>'
                f"<tbody>{''.join(body_rows)}</tbody></table></div>"
            )
            continue
        if re.match(r"^[-*]\s+", stripped):
            items: list[str] = []
            while i < total and re.match(r"^\s*[-*]\s+", lines[i]):
                item_text = re.sub(r"^\s*[-*]\s+", "", lines[i]).strip()
                items.append(f"<li>{_format_inline(item_text)}</li>")
                i += 1
            out.append(f"<ul>{''.join(items)}</ul>")
            continue
        if re.match(r"^\d+\.\s+", stripped):
            items = []
            while i < total and re.match(r"^\s*\d+\.\s+", lines[i]):
                item_text = re.sub(r"^\s*\d+\.\s+", "", lines[i]).strip()
                items.append(f"<li>{_format_inline(item_text)}</li>")
                i += 1
            out.append(f"<ol>{''.join(items)}</ol>")
            continue
        para_lines = [stripped]
        i += 1
        while (
            i < total
            and lines[i].strip()
            and not lines[i].strip().startswith(("#", "```", "> ", "---", "***"))
            and not re.match(r"^([-*]|\d+\.)\s+", lines[i].strip())
        ):
            if "|" in lines[i] and i + 1 < total and _TABLE_SEP_RE.match(lines[i + 1].strip()):
                break
            para_lines.append(lines[i].strip())
            i += 1
        out.append(f"<p>{_format_inline(' '.join(para_lines))}</p>")
    return "\n".join(out)


def _page_shell(title: str, nav_html: str, body_html: str) -> str:
    safe_title = html.escape(title)
    return f"""<!DOCTYPE html>
<html lang="ru">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{safe_title} — bolid-kb</title>
  <link rel="icon" href="/favicon.svg" type="image/svg+xml">
  <link rel="stylesheet" href="/css/style.css">
  <style>
    .research-wrap {{ max-width: 1020px; margin: 0 auto; padding: 20px 16px 48px; }}
    .research-nav {{ display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 16px; }}
    .research-body h1, .research-body h2, .research-body h3 {{ margin: 18px 0 8px; line-height: 1.3; }}
    .research-body h1 {{ font-size: 1.55rem; margin-top: 4px; }}
    .research-body h2 {{ font-size: 1.2rem; color: #ff9c66; border-bottom: 1px solid #273142; padding-bottom: 4px; }}
    .research-body h3 {{ font-size: 1.02rem; }}
    .research-body p, .research-body li {{ color: #d7e0ec; line-height: 1.55; }}
    .research-body ul, .research-body ol {{ padding-left: 22px; margin: 6px 0 12px; }}
    .research-body blockquote {{ margin: 10px 0; padding: 10px 14px; border-left: 3px solid #ff6b2b; background: rgba(255,107,43,0.08); border-radius: 4px; }}
    .research-body a {{ color: #7cc4ff; word-break: break-word; }}
    .research-body hr {{ border: 0; border-top: 1px solid #273142; margin: 18px 0; }}
    .research-body pre {{ background: #0c0f14; padding: 12px; border-radius: 6px; overflow-x: auto; }}
  </style>
</head>
<body>
  <main class="research-wrap">
    <nav class="research-nav">{nav_html}</nav>
    <article class="panel research-body">{body_html}</article>
  </main>
</body>
</html>
"""


def render_research_page_html(title: str, md_text: str, filename: str, github_url: str) -> str:
    """Рендерит отдельную страницу инженерной справки в тёмной теме портала."""
    safe_file = html.escape(filename, quote=True)
    safe_gh = html.escape(github_url, quote=True)
    nav = (
        '<a class="btn btn-sm" href="/">← Портал bolid-kb</a>'
        '<a class="btn btn-sm" href="/research">Все справки</a>'
        f'<a class="btn btn-sm" href="/research/{safe_file}">Скачать .md</a>'
        f'<a class="btn btn-accent btn-sm" href="{safe_gh}" target="_blank" rel="noopener noreferrer">GitHub</a>'
    )
    return _page_shell(title, nav, render_markdown_to_html(md_text))


def render_research_index_html(docs: list[dict[str, Any]]) -> str:
    """Рендерит индексную страницу /research со списком справок."""
    nav = '<a class="btn btn-sm" href="/">← Портал bolid-kb</a>'
    cards: list[str] = []
    for doc in docs:
        cards.append(
            f'<div class="item-card">'
            f'<div><strong>{html.escape(str(doc["title"]))}</strong></div>'
            f'<div class="small muted" style="margin:4px 0 8px;">'
            f'<code>{html.escape(str(doc["filename"]))}</code> · {doc["size_kb"]} КБ</div>'
            f'<div style="display:flex;gap:8px;flex-wrap:wrap;">'
            f'<a class="btn btn-accent btn-sm" href="{html.escape(str(doc["url"]), quote=True)}">Читать на сайте</a>'
            f'<a class="btn btn-sm" href="{html.escape(str(doc["raw_url"]), quote=True)}">.md</a>'
            f'<a class="btn btn-sm" href="{html.escape(str(doc["github_url"]), quote=True)}" target="_blank" rel="noopener noreferrer">GitHub</a>'
            f'</div></div>'
        )
    body = (
        "<h1>Инженерные справки (data/research)</h1>"
        "<p class=\"muted\">Подробные расчёты и каталожные гайды вынесены сюда отдельно — "
        "они подгружаются только по запросу и не засоряют базовый ИИ-контекст "
        "(<code>/llms.txt</code>, <code>/llms-full.txt</code>, <code>/spec.json</code>).</p>"
        f'<div class="card-list">{"".join(cards) if cards else "<p class=muted>Справок пока нет.</p>"}</div>'
    )
    return _page_shell("Инженерные справки", nav, body)


def register_research_routes(
    fastapi_app: FastAPI,
    research_dir: Path,
    cache_headers: dict[str, str],
) -> None:
    """Регистрирует маршруты /research, /api/research и /research/{name}."""

    @fastapi_app.get("/api/research")
    def api_research_list() -> dict[str, Any]:
        return {"docs": list_research_docs(research_dir)}

    @fastapi_app.get("/research")
    def research_index() -> Response:
        docs = list_research_docs(research_dir)
        page = render_research_index_html(docs)
        return Response(content=page.encode("utf-8"), media_type="text/html; charset=utf-8", headers=cache_headers)

    @fastapi_app.get("/research/{name:path}")
    def research_detail(name: str) -> Response:
        resolved = resolve_research_file(research_dir, name)
        if resolved is None:
            raise HTTPException(status_code=404, detail="Справка не найдена")
        path, is_raw_md = resolved
        md_text = path.read_text(encoding="utf-8")
        if is_raw_md:
            return Response(
                content=md_text.encode("utf-8"),
                media_type="text/markdown; charset=utf-8",
                headers=cache_headers,
            )
        title = _extract_title(md_text, path.stem)
        github_url = f"{_GITHUB_RESEARCH_BASE}/{path.name}"
        page = render_research_page_html(title, md_text, path.name, github_url)
        return Response(
            content=page.encode("utf-8"),
            media_type="text/html; charset=utf-8",
            headers=cache_headers,
        )
