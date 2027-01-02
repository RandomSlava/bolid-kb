"""Быстрые тесты FastAPI-портала (TestClient, без запуска фоновых серверов)."""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

PROJECT_ROOT = Path(__file__).resolve().parents[1]
TOOLS_DIR = PROJECT_ROOT / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from portal_app import _parse_rate_limit_per_10s, create_app  # noqa: E402


class TestPortalApp(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = create_app(rate_limit_per_10s=200)
        cls.client = TestClient(cls.app)

    def test_static_pages_and_assets(self) -> None:
        index_resp = self.client.get("/")
        self.assertEqual(index_resp.status_code, 200)
        self.assertIn("text/html", index_resp.headers.get("content-type", ""))
        self.assertIn("bolid-kb", index_resp.text)
        self.assertIn("AP Racing Pro 5000 R", index_resp.text)
        self.assertIn("BRAID Forged GT", index_resp.text)
        self.assertIn("OZ Racing R13", index_resp.text)
        self.assertIn('data-tab="archive_r1"', index_resp.text)
        self.assertIn("Архив R1", index_resp.text)
        self.assertIn("Куда и как присылать вклад", index_resp.text)
        self.assertIn("Что уже есть и что делать прямо сейчас", index_resp.text)
        self.assertNotIn("Срочно нужно из роликов R1", index_resp.text)
        self.assertIn("Аудит роликов R1 (остатки и перепроверка)", index_resp.text)
        self.assertIn("Перепроверка всей собранной информации", index_resp.text)
        self.assertIn("требует перепроверки", index_resp.text)
        self.assertIn("02i8UZHIhQ4", index_resp.text)
        self.assertIn("3,41 с", index_resp.text)
        self.assertIn("Wilwood", index_resp.text)
        self.assertIn("Sadev SL82LW", index_resp.text)
        self.assertIn("SKF BAH-0144A", index_resp.text)
        self.assertIn("Dailey Engineering SP", index_resp.text)
        self.assertIn("CP3580-2898GA", index_resp.text)
        self.assertIn("https://github.com/RandomSlava/bolid-kb/issues/new/choose", index_resp.text)
        self.assertIn('property="og:title"', index_resp.text)
        self.assertIn('href="/favicon.svg"', index_resp.text)
        self.assertIn('href="/favicon.ico"', index_resp.text)
        self.assertIn('href="/apple-touch-icon.png"', index_resp.text)
        self.assertIn("1 030 строк", index_resp.text)
        self.assertNotIn("Загрузка данных портала…", index_resp.text)

        robots = self.client.get("/robots.txt")
        self.assertEqual(robots.status_code, 200)
        self.assertIn("text/plain", robots.headers.get("content-type", ""))
        self.assertIn("Allow: /", robots.text)
        self.assertIn("/llms.txt", robots.text)
        self.assertIn("/llms-full.txt", robots.text)

        css_resp = self.client.get("/css/style.css")
        self.assertEqual(css_resp.status_code, 200)
        self.assertIn("css", css_resp.headers.get("content-type", ""))

        js_resp = self.client.get("/js/app.js")
        self.assertEqual(js_resp.status_code, 200)
        self.assertIn("javascript", js_resp.headers.get("content-type", ""))

        archive_js = self.client.get("/js/tab_archive_r1.js")
        self.assertEqual(archive_js.status_code, 200)
        self.assertIn("javascript", archive_js.headers.get("content-type", ""))

        contrib_js = self.client.get("/js/contribute_guide.js")
        self.assertEqual(contrib_js.status_code, 200)
        self.assertIn("javascript", contrib_js.headers.get("content-type", ""))

        labels_js = self.client.get("/js/labels.js")
        self.assertEqual(labels_js.status_code, 200)
        self.assertIn("javascript", labels_js.headers.get("content-type", ""))
        self.assertIn("https://github.com/RandomSlava/bolid-kb/issues/new/choose", labels_js.text)
        self.assertIn("Что уже есть и что делать прямо сейчас", labels_js.text)
        self.assertNotIn("Срочно нужно из роликов R1", labels_js.text)
        self.assertIn("Аудит роликов R1 (остатки и перепроверка)", labels_js.text)
        self.assertIn("Перепроверка всей собранной информации", labels_js.text)
        self.assertIn("02i8UZHIhQ4", labels_js.text)
        self.assertIn("28/28", labels_js.text)
        self.assertIn("1 030 строк", labels_js.text)
        self.assertIn("разделять «Кадр» и «Со слов»", labels_js.text)
        self.assertNotIn("TAS510, 02i8UZHIhQ4", labels_js.text)
        self.assertNotIn("[ВИДНО В КАДРЕ]", labels_js.text)
        self.assertIn("data/r1_audit/COMMUNITY_TASKS.md", labels_js.text)

    def test_api_endpoints(self) -> None:
        health = self.client.get("/api/health")
        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.json()["status"], "ok")
        self.assertEqual(health.json()["stats"]["canon_count"], 73)
        self.assertIn("max-age=60", health.headers.get("cache-control", ""))

        portal = self.client.get("/api/portal")
        self.assertEqual(portal.status_code, 200)
        data = portal.json()
        self.assertEqual(len(data["subsystems"]), 9)
        self.assertIn("dossier", data)
        self.assertGreaterEqual(len(data["dossier"]["r1_specs"]), 4)
        self.assertEqual(data["stats"]["status_counts"]["ОРИЕНТИР"], 14)
        self.assertEqual(data["stats"]["status_counts"]["РАЗМЫШЛЕНИЕ"], 3)
        self.assertEqual(data["stats"]["scope_counts"]["r1_lesson"], 14)
        self.assertIn("portal_copy", data)
        self.assertEqual(data["r1_audit_stats"]["total"], 1030)
        self.assertEqual(data["r1_audit_stats"]["val_q"], 85)

        copy_resp = self.client.get("/data/portal_copy.json")
        self.assertEqual(copy_resp.status_code, 200)
        copy_json = copy_resp.json()
        self.assertEqual(copy_json["r1_audit_stats"]["total"], 1030)
        self.assertIn("1 030 строк", copy_json["portal_copy"]["start_here"]["have"])

        subs = self.client.get("/api/subsystems")
        self.assertEqual(subs.status_code, 200)
        self.assertEqual(len(subs.json()["subsystems"]), 9)

        detail = self.client.get("/api/subsystems/suspension")
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.json()["id"], "suspension")
        self.assertEqual(len(detail.json()["variants"]), 6)

        missing = self.client.get("/api/subsystems/nonexistent_id")
        self.assertEqual(missing.status_code, 404)

    def test_ai_export_endpoints(self) -> None:
        llms = self.client.get("/llms.txt")
        self.assertEqual(llms.status_code, 200)
        self.assertIn("text/plain", llms.headers.get("content-type", ""))
        self.assertIn("charset=utf-8", llms.headers.get("content-type", "").lower())
        self.assertIn("AP Racing Pro 5000 R", llms.text)

        llms_full = self.client.get("/llms-full.txt")
        self.assertEqual(llms_full.status_code, 200)
        self.assertIn("text/plain", llms_full.headers.get("content-type", ""))
        self.assertIn("charset=utf-8", llms_full.headers.get("content-type", "").lower())
        self.assertIn("OZ Racing R13", llms_full.text)
        for needle in ("Sadev SL82LW", "SKF BAH-0144A", "Dailey Engineering SP", "CP3580-2898GA", "Wilwood", "Hoosier"):
            self.assertIn(needle, llms_full.text)
        self.assertNotIn("<tr>", llms_full.text)

        spec = self.client.get("/spec.json")
        self.assertEqual(spec.status_code, 200)
        self.assertIn("application/json", spec.headers.get("content-type", ""))
        self.assertEqual(spec.json()["stats"]["unique_sources_count"], 301)

        skill = self.client.get("/SKILL.md")
        self.assertEqual(skill.status_code, 200)
        self.assertIn("text/markdown", skill.headers.get("content-type", ""))
        self.assertIn("bolid-kb-engineer", skill.text)

    def test_hardening_rate_limit_docs_disabled_and_public_base_url(self) -> None:
        hardened = create_app(
            rate_limit_per_10s=2,
            disable_docs=True,
            public_base_url="https://kb.lovesnov.ru",
        )
        client = TestClient(hardened)

        r1 = client.get("/llms.txt")
        self.assertEqual(r1.status_code, 200)
        self.assertIn("https://kb.lovesnov.ru/spec.json", r1.text)
        self.assertIn("max-age=60", r1.headers.get("cache-control", ""))

        r2 = client.get("/api/health")
        self.assertEqual(r2.status_code, 200)

        r3 = client.get("/api/health")
        self.assertEqual(r3.status_code, 429)
        self.assertIn("retry-after", {k.lower() for k in r3.headers.keys()})

        docs_client = TestClient(
            create_app(rate_limit_per_10s=20, disable_docs=True)
        )
        self.assertEqual(docs_client.get("/docs").status_code, 404)
        self.assertEqual(docs_client.get("/redoc").status_code, 404)
        self.assertEqual(docs_client.get("/openapi.json").status_code, 404)
        fav_ico = docs_client.get("/favicon.ico")
        self.assertEqual(fav_ico.status_code, 200)
        self.assertIn("icon", fav_ico.headers.get("content-type", ""))
        self.assertGreater(len(fav_ico.content), 0)
        fav_svg = docs_client.get("/favicon.svg")
        self.assertEqual(fav_svg.status_code, 200)
        self.assertIn("image/svg+xml", fav_svg.headers.get("content-type", ""))
        self.assertIn("<svg", fav_svg.text)
        touch_icon = docs_client.get("/apple-touch-icon.png")
        self.assertEqual(touch_icon.status_code, 200)
        self.assertIn("image/png", touch_icon.headers.get("content-type", ""))
        self.assertGreater(len(touch_icon.content), 0)
        self.assertEqual(r1.headers.get("x-content-type-options"), "nosniff")
        self.assertEqual(r1.headers.get("x-frame-options"), "DENY")

        # Vary: Host выставляется, если public_base_url не задан
        llms_vary = docs_client.get("/llms.txt")
        self.assertEqual(llms_vary.headers.get("vary"), "Host")

        # X-Real-IP разделяет бакеты через доверенный Docker-прокси 172.18.0.2
        proxy_client = TestClient(
            create_app(rate_limit_per_10s=1, trusted_proxies="127.0.0.1,172.18.0.0/16"),
            client=("172.18.0.2", 50000),
        )
        self.assertEqual(proxy_client.get("/api/health", headers={"X-Real-IP": "203.0.113.1"}).status_code, 200)
        self.assertEqual(proxy_client.get("/api/health", headers={"X-Real-IP": "203.0.113.1"}).status_code, 429)
        self.assertEqual(proxy_client.get("/api/health", headers={"X-Real-IP": "203.0.113.2"}).status_code, 200)

    def test_rate_limit_env_parsing_and_override(self) -> None:
        self.assertEqual(_parse_rate_limit_per_10s(None), 80)
        self.assertEqual(_parse_rate_limit_per_10s(""), 80)
        self.assertEqual(_parse_rate_limit_per_10s("abc"), 80)
        self.assertEqual(_parse_rate_limit_per_10s("0"), 80)
        self.assertEqual(_parse_rate_limit_per_10s("-5"), 80)
        self.assertEqual(_parse_rate_limit_per_10s("250"), 250)

        env_without = {k: v for k, v in os.environ.items() if k != "BOLID_KB_RATE_LIMIT_PER_10S"}
        with patch.dict(os.environ, env_without, clear=True):
            self.assertEqual(_parse_rate_limit_per_10s(os.environ.get("BOLID_KB_RATE_LIMIT_PER_10S")), 80)

        with patch.dict(os.environ, {"BOLID_KB_RATE_LIMIT_PER_10S": "2"}):
            env_client = TestClient(create_app())
            self.assertEqual(env_client.get("/api/health").status_code, 200)
            self.assertEqual(env_client.get("/api/health").status_code, 200)
            self.assertEqual(env_client.get("/api/health").status_code, 429)

            override_client = TestClient(create_app(rate_limit_per_10s=5))
            for _ in range(5):
                self.assertEqual(override_client.get("/api/health").status_code, 200)
            self.assertEqual(override_client.get("/api/health").status_code, 429)


if __name__ == "__main__":
    unittest.main()
