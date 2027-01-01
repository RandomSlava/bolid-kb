"""Быстрые модульные тесты для tools/kb_parser_core.py."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
TOOLS_DIR = PROJECT_ROOT / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from kb_parser_core import (  # noqa: E402
    build_portal_payload,
    compute_kb_stats,
    parse_dossier_markdown,
)


class TestKbParserCore(unittest.TestCase):
    def test_parse_synthetic_dossier(self) -> None:
        sample = """# Досье

## 0. Источники (реестр)
| ID | Тип | Период | Файл | Записей | Статус |
|---|---|---|---|---:|---|
| VID-01 | Видео | 2026-12-30 | `video_01.md` | — | Разобрано |

## 1. Железо
### 1.1. Новый болид
| Узел | Модель | Параметры | Статус | Заметки | Источник |
|---|---|---|---|---|---|
| Суппорты | **AP Racing Pro 5000 R** | 2173 г | `[УЖЕ КУПЛЕНО]` | Оригинал | `[видео 01]` |
| Подшипники | Китайские радиально-упорные | 2 шт. | `[ОРИЕНТИР]` *(заказаны 2 шт. на пробу)* | Блокер CAD | `[видео 01]` |

### 1.2. Старый R1
| Узел | Модель | Параметры | Статус | Заметки | Источник |
|---|---|---|---|---|---|
| ДВС | Yamaha R1 | 86 кг | `[УЖЕ КУПЛЕНО]` | Референс | `[2026-11-01 | #234675]` |

### Справочные цифры старого болида R1 (НЕ новый болид)
- **Масса**: **320–340 кг** без пилота `[2026-11-03 | #235044]`, **400–420 кг** с пилотом `[2026-10-06 | #230997]`.

## 7. Хронологические изменения решений
- **Масса**: ~700 кг -> 800-900 кг `[видео 01]`

## 8. Ключевые дословные цитаты Игоря
1. `[видео 01]` «Машина должна быть красивой и быстрой.»
"""
        parsed = parse_dossier_markdown(sample)
        self.assertEqual(len(parsed["sources_registry"]), 1)
        self.assertEqual(parsed["sources_registry"][0]["id"], "VID-01")
        self.assertEqual(parsed["hardware_new"][0]["model"], "AP Racing Pro 5000 R")
        self.assertEqual(parsed["hardware_new"][0]["status"], "УЖЕ КУПЛЕНО")
        self.assertEqual(parsed["hardware_new"][0]["status_note"], "")
        self.assertEqual(parsed["hardware_new"][0]["sources"], ["[видео 01]"])
        self.assertEqual(parsed["hardware_new"][1]["status"], "ОРИЕНТИР")
        self.assertEqual(parsed["hardware_new"][1]["status_note"], "заказаны 2 шт. на пробу")
        self.assertEqual(parsed["hardware_r1"][0]["name"], "ДВС")
        self.assertEqual(len(parsed["r1_specs"]), 1)
        self.assertEqual(parsed["r1_specs"][0]["title"], "Масса")
        self.assertIn("320–340 кг", parsed["r1_specs"][0]["text"])
        self.assertEqual(
            parsed["r1_specs"][0]["sources"],
            ["[2026-11-03 | #235044]", "[2026-10-06 | #230997]"],
        )
        self.assertEqual(parsed["chronology"][0]["title"], "Масса")
        self.assertEqual(parsed["quotes"][0]["source"], "[видео 01]")
        self.assertIn("красивой", parsed["quotes"][0]["text"])

    def test_real_data_stats_and_variant_sources(self) -> None:
        sub_raw = json.loads((PROJECT_ROOT / "data" / "subsystems.json").read_text(encoding="utf-8"))
        dos_raw = (PROJECT_ROOT / "data" / "dossier.md").read_text(encoding="utf-8")

        stats = compute_kb_stats(sub_raw)
        self.assertEqual(stats["subsystems_count"], 9)
        self.assertEqual(stats["canon_count"], 73)
        self.assertEqual(stats["open_questions_count"], 22)
        self.assertEqual(stats["unique_sources_count"], 301)
        self.assertEqual(stats["variants_count"], 31)

        for sub in sub_raw["subsystems"]:
            known = set(sub.get("sources") or [])
            for variant in sub.get("variants") or []:
                self.assertIn(variant["availability"], {"green", "yellow", "red"})
                self.assertTrue(variant["sources"], f"Пустые sources у {sub['id']}/{variant['id']}")
                for src in variant["sources"]:
                    self.assertIn(src, known, f"Неизвестный источник {src} в {sub['id']}/{variant['id']}")

        payload = build_portal_payload(sub_raw, dos_raw)
        self.assertGreaterEqual(len(payload["dossier"]["sources_registry"]), 12)
        self.assertGreaterEqual(len(payload["dossier"]["hardware_new"]), 10)
        self.assertGreaterEqual(len(payload["dossier"]["hardware_r1"]), 14)
        self.assertGreaterEqual(len(payload["dossier"]["r1_specs"]), 8)
        r1_specs_blob = " ".join(
            f"{s['title']} {s['text']}" for s in payload["dossier"]["r1_specs"]
        )
        for needle in ("320–340 кг", "1,7 g", "96 °C", "3,41 с", "3 571 Н·м/град"):
            self.assertIn(needle, r1_specs_blob)
        r1_hw_blob = " ".join(
            f"{r['name']} {r['model']} {r['specs']}" for r in payload["dossier"]["hardware_r1"]
        )
        self.assertIn("Hoosier", r1_hw_blob)
        self.assertIn("NEW DIFFER", r1_hw_blob)
        self.assertIn("TAS510", r1_hw_blob)
        self.assertGreaterEqual(len(payload["dossier"]["chronology"]), 10)
        self.assertGreaterEqual(len(payload["dossier"]["quotes"]), 20)
        self.assertGreaterEqual(len(payload["hard_rejections"]), 5)

        hw_by_name = {row["name"]: row for row in payload["dossier"]["hardware_new"]}
        calipers = next(r for k, r in hw_by_name.items() if "Тормозные суппорты" in k)
        self.assertIn("CP9440-3S4L", calipers["model"])
        rotors = next(r for k, r in hw_by_name.items() if "Тормозные роторы" in k)
        self.assertIn("5,5–6 кг", rotors["specs"])
        wheels = next(r for k, r in hw_by_name.items() if "Колёсные диски" in k)
        self.assertIn("надпись краской у ступицы B 1 D", wheels["model"])
        angular = next(r for k, r in hw_by_name.items() if "Радиально-упорные подшипники" in k)
        self.assertEqual(angular["status"], "ОРИЕНТИР")
        self.assertEqual(angular["status_note"], "заказаны 2 шт. на пробу")
        hat = next(r for k, r in hw_by_name.items() if "Шляпа" in k)
        self.assertEqual(hat["status"], "ОРИЕНТИР")
        self.assertEqual(hat["status_note"], "в работе: макет и передний CAD готовы")


if __name__ == "__main__":
    unittest.main()
