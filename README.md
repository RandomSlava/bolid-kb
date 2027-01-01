# bolid-kb — Открытое КБ нового болида Игоря Негоды

Модульная база знаний и инженерных инструментов для краудсорс-поддержки нового болида: сбор вводных из видео и Telegram, дерево узлов, «Матрица Игоря» и подготовка данных для открытого веб-портала на VPS.

## Структура проекта

- `data/` — структурированные данные болида:
  - `subsystems.json` — узлы болида и схема матрицы выбора.
  - `dossier.md` — сводное досье фактов, купленного железа и ограничений Игоря.
  - `r1_audit/` — отдельный архив аудита **28/28** видео старого болида R1 (НЕ путать с новым болидом):
    - `negoda_r1_db.csv` — 1040 проверенных строк фактов (`;`, UTF-8).
    - `r1_summary.md` — компактная сводка и статусы по каждому ролику.
    - `COMMUNITY_TASKS.md` — задания для сообщества и ИИ (8 аудио-роликов на покадровую проверку, оставшиеся пробелы и готовый промпт).
  - `research/` — справки и исследования по открытым вопросам нового болида (НЕ канон Игоря, требуют финальной проверки цен/чертежей):
    - `hub_bearing_thermal_analysis.md` — тепловой расчёт ступичного узла `Al–Ti–сталь`, разбор `VAG + Si₃N₄` и проверенные габариты `SKF Racing` / `Kaydon`.
    - `transaxle_sequential_options.md` — проверенное сравнение секвентальных трансакселей и гибридных китов (`Kotouč` / `Samsonas`).
    - `brakes_330x28_and_dry_sump.md` — плавающие роторы `Ø330×28 мм` под `CP9440` (`AP Racing` vs `Brembo`) и компактные насосы сухого картера.
- `prompts/` — шаблоны промптов для внешних чатов Gemini:
  - `video_analysis.md` — разбор одного видео (1 ролик = 1 чистый чат).
  - `telegram_analysis.md` — разбор выжимки сообщений Игоря из Telegram.
- `sources/` — исходные материалы:
  - `videos/` — готовые `.md`-выжимки по роликам (`video_01.md`, ...).
  - `telegram/` — локальная папка под `result.json` и выгрузки (в `.gitignore`).
- `tools/` — утилиты обработки данных и сервер портала:
  - `tg_extract_core.py` — чистое ядро фильтрации, анонимизации и нарезки на чанки.
  - `tg_html_core.py` — чистый парсер HTML-экспорта Telegram Desktop (`messages*.html`).
  - `tg_extract.py` — CLI-инструмент для `result.json`, одиночного `messages*.html` или папки `ChatExport_*`.
  - `kb_parser_core.py` — чистый парсер `data/dossier.md` и сборщик единого payload.
  - `ai_exports_core.py` — генераторы `llms.txt`, `spec.json` и `SKILL.md`.
  - `portal_app.py` — FastAPI-сервер портала MVP и ИИ-экспортов.
- `web/` — тёмный модульный фронтенд (без сборки): «Вводные от Игоря», «Архив R1», «Дерево узлов», «Матрица Игоря» и памятка вклада.
- `tests/` — автотесты (`unittest`).
- `CONTRIBUTING.md`, `.github/` — анкеты [GitHub Issues](https://github.com/RandomSlava/bolid-kb/issues/new/choose), шаблон PR, система рейтинга и CI.
- `BACKLOG.md` — план следующих этапов (веб-портал, 250 ГБ под 3D/CFD, скилл поиска запчастей).

## Веб-портал MVP и ИИ-экспорты

Зависимости: `pip install -r requirements.txt` (`fastapi`, `uvicorn`).

```powershell
# Локальный запуск
python tools/portal_app.py --host 127.0.0.1 --port 8080

# Запуск на VPS через uvicorn
uvicorn tools.portal_app:app --host 0.0.0.0 --port 8080

# Выгрузить ИИ-экспорты на диск
python tools/portal_app.py --dump-exports dist_exports
```

Доступные маршруты для ИИ-ассистентов:
- `/llms.txt` — компактное резюме с якорями, запретами и открытыми вопросами.
- `/llms-full.txt` — полная база знаний в чистом Markdown (все факты, таблицы железа нового болида и R1, варианты матрицы, хронология, цитаты).
- `/spec.json` — полная машиночитаемая схема узлов, вариантов и «Матрицы Игоря».
- `/SKILL.md` — готовый скилл-инструкция для подключения контекста болида в любой ИИ.

## Быстрый старт: выгрузка сообщений Игоря из Telegram

1. В **Telegram Desktop** сделайте экспорт истории чата в формате **JSON** без медиа и положите `result.json` в `sources/telegram/result.json`.
2. Посмотрите список самых активных авторов и найдите точный `from_id` Игоря:

```powershell
python tools/tg_extract.py --input sources/telegram/result.json --list-authors
```

3. Выгрузите сообщения и ответы Игоря с анонимизированным контекстом вопросов участников (и разбивкой на части для Gemini):

```powershell
python tools/tg_extract.py --input sources/telegram/result.json --author-id user123456 --out sources/telegram/igor_extracted.md --chunk-chars 45000
```

Дополнительные флаги: `--author-exact "Игорь Негода"` (точное имя, удобно для HTML-экспорта), `--channel-posts` (включить посты канала без `from_id`), `--since 2026-09-01`, `--keywords тормоза,резина,подшипник`, `--no-reply-context`, `--json-out out.json`.

Пример для папки HTML-экспорта (`ChatExport_*`):

```powershell
python tools/tg_extract.py --input "sources/telegram/ChatExport_2027-01-01" --author-exact "Игорь Негода" --since 2026-09-01 --out sources/telegram/igor_extracted.md --chunk-chars 50000
```

## Приватность

Файлы экспорта Telegram (`result.json`, `ChatExport*/`, `messages*.html`) и извлечённые дайджесты (`igor_extracted*.md`, `chunks/`) добавлены в `.gitignore`. Контекст родительских сообщений анонимизируется до `Вопрос участника` — имена и ID остальных участников чата не сохраняются.

## Проверка

```powershell
python -m unittest discover -s tests -v
```
