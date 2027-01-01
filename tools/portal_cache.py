"""Потокобезопасный byte-кэш данных портала и SSR HTML (с троттлингом stat)."""

from __future__ import annotations

import json
import threading
import time
from pathlib import Path
from typing import Any

from ai_exports_core import (
    render_llms_full_txt,
    render_llms_txt,
    render_skill_md,
    render_spec_json,
)
from kb_parser_core import build_portal_payload
from ssr_html_core import render_ssr_index_html

_MAX_LLMS_CACHE_KEYS = 8


def _json_bytes(obj: Any) -> bytes:
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


class PortalDataCache:
    """Кэш данных, JSON-ответов, ИИ-экспортов и предрендеренного index.html."""

    def __init__(
        self,
        data_dir: Path,
        web_dir: Path | None = None,
        stat_interval_sec: float = 5.0,
    ) -> None:
        self._subsystems_path = data_dir / "subsystems.json"
        self._dossier_path = data_dir / "dossier.md"
        self._index_path = (web_dir / "index.html") if web_dir is not None else None
        self._stat_interval = stat_interval_sec
        self._last_check = 0.0
        self._stamp: tuple[int, ...] | None = None
        self._bundle: dict[str, Any] | None = None
        self._lock = threading.Lock()

    def get_bundle(self) -> dict[str, Any]:
        now = time.monotonic()
        cached = self._bundle
        if cached is not None and (now - self._last_check) < self._stat_interval:
            return cached

        with self._lock:
            now = time.monotonic()
            if self._bundle is not None and (now - self._last_check) < self._stat_interval:
                return self._bundle
            self._last_check = now
            sub_st = self._subsystems_path.stat()
            dos_st = self._dossier_path.stat()
            idx_exists = self._index_path is not None and self._index_path.is_file()
            idx_st = (
                self._index_path.stat()
                if idx_exists and self._index_path is not None
                else None
            )
            stamp: tuple[int, ...] = (
                sub_st.st_mtime_ns,
                sub_st.st_size,
                dos_st.st_mtime_ns,
                dos_st.st_size,
                idx_st.st_mtime_ns if idx_st is not None else 0,
                idx_st.st_size if idx_st is not None else 0,
            )
            if self._bundle is None or self._stamp != stamp:
                sub_raw = json.loads(self._subsystems_path.read_text(encoding="utf-8"))
                dos_raw = self._dossier_path.read_text(encoding="utf-8")
                payload = build_portal_payload(sub_raw, dos_raw)
                sub_bytes = {
                    str(sub.get("id", "")): _json_bytes(sub)
                    for sub in payload["subsystems"]
                }
                index_bytes: bytes | None = None
                if idx_exists and self._index_path is not None:
                    template_html = self._index_path.read_text(encoding="utf-8")
                    index_bytes = render_ssr_index_html(template_html, payload).encode("utf-8")
                self._bundle = {
                    "payload": payload,
                    "index_bytes": index_bytes,
                    "health_bytes": _json_bytes({"status": "ok", "stats": payload["stats"]}),
                    "portal_bytes": _json_bytes(payload),
                    "subsystems_bytes": _json_bytes(
                        {
                            "meta": payload["meta"],
                            "stats": payload["stats"],
                            "matrix_schema": payload["matrix_schema"],
                            "subsystems": payload["subsystems"],
                        }
                    ),
                    "subsystem_detail_bytes": sub_bytes,
                    "spec_bytes": render_spec_json(payload).encode("utf-8"),
                    "skill_bytes": render_skill_md(payload).encode("utf-8"),
                    "llms_cache": {},
                    "llms_full_cache": {},
                }
                self._stamp = stamp
            return self._bundle

    def get_llms_bytes(self, base_url: str) -> bytes:
        bundle = self.get_bundle()
        clean = (base_url or "").rstrip("/")
        with self._lock:
            llms_cache: dict[str, bytes] = bundle["llms_cache"]
            cached = llms_cache.get(clean)
            if cached is not None:
                return cached
            rendered = render_llms_txt(bundle["payload"], base_url=clean).encode("utf-8")
            if len(llms_cache) < _MAX_LLMS_CACHE_KEYS:
                llms_cache[clean] = rendered
            return rendered

    def get_llms_full_bytes(self, base_url: str) -> bytes:
        bundle = self.get_bundle()
        clean = (base_url or "").rstrip("/")
        with self._lock:
            llms_cache: dict[str, bytes] = bundle["llms_full_cache"]
            cached = llms_cache.get(clean)
            if cached is not None:
                return cached
            rendered = render_llms_full_txt(bundle["payload"], base_url=clean).encode("utf-8")
            if len(llms_cache) < _MAX_LLMS_CACHE_KEYS:
                llms_cache[clean] = rendered
            return rendered
