# AGENTS.md — bolid-kb

Открытое КБ нового болида Игоря Негоды: сбор вводных, дерево узлов, матрица решений и веб-портал MVP.

## Карта модулей
- `tools/tg_extract_core.py`, `tools/tg_html_core.py` — чистые парсеры/фильтры Telegram (без I/O).
- `tools/tg_extract.py` — тонкая CLI-обёртка чтения/записи JSON, HTML-папок и Markdown.
- `tools/kb_parser_core.py` — чистый парсер `data/dossier.md` и сборщик статистики/payload портала.
- `tools/ai_exports_core.py` — чистые генераторы `llms.txt`, `spec.json` и `SKILL.md`.
- `tools/rate_limit_core.py` — чистый потокобезопасный rate-limiter скользящего окна.
- `tools/ssr_html_core.py`, `tools/portal_cache.py` — чистый SSR-рендерер и потокобезопасный byte-кэш.
- `tools/portal_app.py` — FastAPI-портал (SSR, byte-кэш, rate-limit, `/robots.txt`, ИИ-экспорты, `web/`).
- `web/` — тёмный модульный фронтенд (`index.html`, `css/style.css`, `js/*.js`, тексты в `labels.js`).
- `tests/test_*.py` — быстрые `unittest`-тесты (парсеры, экспорты, `TestClient` портала).
- `data/subsystems.json`, `data/dossier.md` — канон узлов, `variants` матрицы и сводное досье.
- `prompts/`, `sources/` — промпты разбора и исходники (сырой ТГ в `.gitignore`).

## Правила
1. Мягкий лимит модуля — **≤ 400 строк**; новая логика выносится в отдельные модули.
2. Чистую логику (`*_core.py`, `matrix_core.js`) держать отдельно от FS/CLI/сети/DOM.
3. **Приватность и авторство:** никогда не коммитить сырые экспорты Telegram и закрытую локальную базу достоверности (`sources/private/`). В публичной базе авторство участников указывается по желанию, по умолчанию — анонимно («предложение участника сообщества»).
4. На каждый новый модуль — быстрый тест (`unittest`) без зависающих ресурсов.
5. `git push` и деплой на VPS — только по явной команде пользователя.

## Команды проверки и запуска
```powershell
python -m unittest discover -s tests -v
python tools/portal_app.py --host 127.0.0.1 --port 8080
```
