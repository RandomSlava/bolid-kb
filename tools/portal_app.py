"""FastAPI-приложение веб-портала MVP и ИИ-экспортов для bolid-kb."""

from __future__ import annotations

import argparse
import ipaddress
import json
import os
import sys
import threading
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from ai_exports_core import (  # noqa: E402
    render_llms_full_txt,
    render_llms_txt,
    render_skill_md,
    render_spec_json,
)
from portal_cache import PortalDataCache  # noqa: E402
from rate_limit_core import SlidingWindowRateLimiter  # noqa: E402
from research_core import list_research_docs, register_research_routes  # noqa: E402
from ssr_html_core import (  # noqa: E402
    compute_r1_csv_stats,
    render_ssr_index_html,
    resolve_portal_copy,
)

_DEFAULT_TRUSTED_PROXIES = "127.0.0.1,::1,172.18.0.0/16"
_DEFAULT_RATE_LIMIT_PER_10S = 80
_CACHE_HEADER_API = {"Cache-Control": "public, max-age=60"}
_SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "strict-origin-when-cross-origin",
}

IPNetwork = ipaddress.IPv4Network | ipaddress.IPv6Network


def _parse_trusted_proxies(raw: str) -> tuple[IPNetwork, ...]:
    nets: list[IPNetwork] = []
    for part in (raw or "").split(","):
        token = part.strip()
        if not token:
            continue
        try:
            nets.append(ipaddress.ip_network(token, strict=False))
        except ValueError:
            continue
    return tuple(nets)


def _is_trusted_peer(peer: str, networks: tuple[IPNetwork, ...]) -> bool:
    try:
        addr = ipaddress.ip_address(peer)
    except ValueError:
        return False
    return any(addr in net for net in networks)


def _valid_ip_or_none(raw: str) -> str | None:
    candidate = (raw or "").strip()
    if not candidate or len(candidate) > 64:
        return None
    try:
        return str(ipaddress.ip_address(candidate))
    except ValueError:
        return None


def _parse_rate_limit_per_10s(
    raw: str | None,
    default: int = _DEFAULT_RATE_LIMIT_PER_10S,
) -> int:
    token = (raw or "").strip()
    if not token:
        return default
    try:
        value = int(token)
    except ValueError:
        return default
    return value if value >= 1 else default


def _client_ip(request: Request, trusted_nets: tuple[IPNetwork, ...]) -> str:
    peer = request.client.host if request.client else "unknown"
    if _is_trusted_peer(peer, trusted_nets):
        real_ip = _valid_ip_or_none(request.headers.get("x-real-ip") or "")
        if real_ip:
            return real_ip
        xff = request.headers.get("x-forwarded-for") or ""
        if xff:
            first = _valid_ip_or_none(xff.split(",", 1)[0])
            if first:
                return first
    return peer


def _make_copy_provider(data_dir: Path, web_dir: Path, cache: PortalDataCache) -> Any:
    copy_path, csv_path, idx_path = data_dir / "portal_copy.json", data_dir / "r1_audit" / "negoda_r1_db.csv", web_dir / "index.html"
    lock, state = threading.Lock(), {"stamp": None, "bundle": None}

    def get_bundle() -> dict[str, Any]:
        base = cache.get_bundle()
        c_st = copy_path.stat() if copy_path.is_file() else None
        r_st = csv_path.stat() if csv_path.is_file() else None
        i_st = idx_path.stat() if idx_path.is_file() else None
        stamp = (id(base), c_st.st_mtime_ns if c_st else 0, r_st.st_mtime_ns if r_st else 0, i_st.st_mtime_ns if i_st else 0)
        with lock:
            if state["bundle"] is not None and state["stamp"] == stamp:
                return state["bundle"]
            copy_raw = json.loads(copy_path.read_text(encoding="utf-8")) if c_st else {}
            r1_stats = compute_r1_csv_stats(csv_path.read_text(encoding="utf-8-sig")) if r_st else {}
            resolved = resolve_portal_copy(copy_raw, kb_stats=base["payload"].get("stats"), r1_stats=r1_stats) if copy_raw else {}
            payload = {**base["payload"], "portal_copy": resolved, "r1_audit_stats": r1_stats, "research_docs": list_research_docs(data_dir / "research")}
            idx_bytes = render_ssr_index_html(idx_path.read_text(encoding="utf-8"), payload).encode("utf-8") if i_st else None
            bundle = {
                "portal_bytes": json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8"),
                "copy_bytes": json.dumps({"portal_copy": resolved, "r1_audit_stats": r1_stats}, ensure_ascii=False, separators=(",", ":")).encode("utf-8"),
                "index_bytes": idx_bytes,
            }
            state["stamp"], state["bundle"] = stamp, bundle
            return bundle

    return get_bundle


def create_app(
    data_dir: Path | None = None,
    web_dir: Path | None = None,
    rate_limit_per_10s: int | None = None,
    disable_docs: bool | None = None,
    public_base_url: str | None = None,
    trusted_proxies: str | None = None,
) -> FastAPI:
    """Создаёт экземпляр FastAPI с SSR, byte-кэшем, rate-limit и статикой web/."""
    resolved_data = (data_dir or PROJECT_ROOT / "data").resolve()
    resolved_web = (web_dir or PROJECT_ROOT / "web").resolve()
    cache = PortalDataCache(resolved_data, web_dir=resolved_web)
    get_copy_bundle = _make_copy_provider(resolved_data, resolved_web, cache)
    resolved_rate_limit = (
        rate_limit_per_10s
        if rate_limit_per_10s is not None
        else _parse_rate_limit_per_10s(os.environ.get("BOLID_KB_RATE_LIMIT_PER_10S"))
    )
    limiter = SlidingWindowRateLimiter(limit=resolved_rate_limit, window_sec=10.0)

    if disable_docs is None:
        disable_docs = os.environ.get("BOLID_KB_DISABLE_DOCS", "0") == "1"
    env_base_url = (
        public_base_url
        if public_base_url is not None
        else os.environ.get("BOLID_KB_PUBLIC_BASE_URL", "")
    ).strip().rstrip("/")
    raw_proxies = (
        trusted_proxies
        if trusted_proxies is not None
        else os.environ.get("BOLID_KB_TRUSTED_PROXIES", _DEFAULT_TRUSTED_PROXIES)
    )
    trusted_nets = _parse_trusted_proxies(raw_proxies)

    fastapi_app = FastAPI(
        title="bolid-kb — Открытое КБ нового болида Игоря Негоды",
        version="0.1.0",
        docs_url=None if disable_docs else "/docs",
        redoc_url=None if disable_docs else "/redoc",
        openapi_url=None if disable_docs else "/openapi.json",
    )

    @fastapi_app.middleware("http")
    async def rate_limit_and_headers_middleware(request: Request, call_next: Any) -> Response:
        allowed, retry_after = limiter.allow(_client_ip(request, trusted_nets))
        if not allowed:
            resp: Response = JSONResponse(
                status_code=429,
                content={"detail": "Too many requests"},
                headers={"Retry-After": str(retry_after)},
            )
        else:
            resp = await call_next(request)
        for hdr, val in _SECURITY_HEADERS.items():
            if hdr not in resp.headers:
                resp.headers[hdr] = val
        return resp

    @fastapi_app.get("/api/health")
    def api_health() -> Response:
        return Response(
            content=cache.get_bundle()["health_bytes"],
            media_type="application/json; charset=utf-8",
            headers=_CACHE_HEADER_API,
        )

    @fastapi_app.get("/api/portal")
    def api_portal() -> Response:
        return Response(content=get_copy_bundle()["portal_bytes"], media_type="application/json; charset=utf-8", headers=_CACHE_HEADER_API)

    @fastapi_app.get("/data/portal_copy.json")
    def data_portal_copy() -> Response:
        return Response(content=get_copy_bundle()["copy_bytes"], media_type="application/json; charset=utf-8", headers=_CACHE_HEADER_API)

    @fastapi_app.get("/api/subsystems")
    def api_subsystems() -> Response:
        return Response(
            content=cache.get_bundle()["subsystems_bytes"],
            media_type="application/json; charset=utf-8",
            headers=_CACHE_HEADER_API,
        )

    @fastapi_app.get("/api/subsystems/{subsystem_id}")
    def api_subsystem_detail(subsystem_id: str) -> Response:
        raw = cache.get_bundle()["subsystem_detail_bytes"].get(subsystem_id)
        if raw is None:
            raise HTTPException(status_code=404, detail=f"Подсистема '{subsystem_id}' не найдена")
        return Response(
            content=raw,
            media_type="application/json; charset=utf-8",
            headers=_CACHE_HEADER_API,
        )

    @fastapi_app.get("/llms.txt")
    def export_llms_txt(request: Request) -> Response:
        base_url = env_base_url or str(request.base_url).rstrip("/")
        headers = dict(_CACHE_HEADER_API)
        if not env_base_url:
            headers["Vary"] = "Host"
        return Response(
            content=cache.get_llms_bytes(base_url),
            media_type="text/plain; charset=utf-8",
            headers=headers,
        )

    @fastapi_app.get("/llms-full.txt")
    def export_llms_full_txt(request: Request) -> Response:
        base_url = env_base_url or str(request.base_url).rstrip("/")
        headers = dict(_CACHE_HEADER_API)
        if not env_base_url:
            headers["Vary"] = "Host"
        return Response(
            content=cache.get_llms_full_bytes(base_url),
            media_type="text/plain; charset=utf-8",
            headers=headers,
        )

    @fastapi_app.get("/spec.json")
    def export_spec_json() -> Response:
        return Response(
            content=cache.get_bundle()["spec_bytes"],
            media_type="application/json; charset=utf-8",
            headers=_CACHE_HEADER_API,
        )

    @fastapi_app.get("/SKILL.md")
    def export_skill_md() -> Response:
        return Response(
            content=cache.get_bundle()["skill_bytes"],
            media_type="text/markdown; charset=utf-8",
            headers=_CACHE_HEADER_API,
        )

    @fastapi_app.get("/robots.txt")
    def robots_txt() -> Response:
        prefix = env_base_url or ""
        text = (
            "User-agent: *\n"
            "Allow: /\n\n"
            "# AI context exports:\n"
            f"# {prefix}/llms.txt\n"
            f"# {prefix}/llms-full.txt\n"
            f"# {prefix}/spec.json\n"
            f"# {prefix}/SKILL.md\n"
        )
        return Response(
            content=text.encode("utf-8"),
            media_type="text/plain; charset=utf-8",
            headers={"Cache-Control": "public, max-age=3600"},
        )

    @fastapi_app.get("/favicon.ico")
    def favicon_ico() -> Response:
        path = resolved_web / "favicon.ico"
        if path.is_file():
            return Response(
                content=path.read_bytes(),
                media_type="image/x-icon",
                headers={"Cache-Control": "public, max-age=86400"},
            )
        return Response(status_code=204, headers={"Cache-Control": "public, max-age=86400"})

    @fastapi_app.get("/favicon.svg")
    def favicon_svg() -> Response:
        path = resolved_web / "favicon.svg"
        if not path.is_file():
            raise HTTPException(status_code=404, detail="favicon.svg не найден")
        return Response(
            content=path.read_bytes(),
            media_type="image/svg+xml",
            headers={"Cache-Control": "public, max-age=86400"},
        )

    @fastapi_app.get("/apple-touch-icon.png")
    def apple_touch_icon() -> Response:
        path = resolved_web / "apple-touch-icon.png"
        if not path.is_file():
            raise HTTPException(status_code=404, detail="apple-touch-icon.png не найден")
        return Response(
            content=path.read_bytes(),
            media_type="image/png",
            headers={"Cache-Control": "public, max-age=86400"},
        )

    @fastapi_app.get("/")
    def serve_index() -> Response:
        index_bytes = get_copy_bundle()["index_bytes"]
        if index_bytes is None:
            raise HTTPException(status_code=404, detail="web/index.html не найден")
        return Response(content=index_bytes, media_type="text/html; charset=utf-8", headers=_CACHE_HEADER_API)

    css_dir = resolved_web / "css"
    js_dir = resolved_web / "js"
    if css_dir.is_dir():
        fastapi_app.mount("/css", StaticFiles(directory=str(css_dir)), name="css")
    if js_dir.is_dir():
        fastapi_app.mount("/js", StaticFiles(directory=str(js_dir)), name="js")

    register_research_routes(fastapi_app, resolved_data / "research", _CACHE_HEADER_API)
    return fastapi_app


def dump_exports(out_dir: Path, data_dir: Path | None = None, base_url: str = "") -> list[Path]:
    """Сохраняет llms.txt, spec.json и SKILL.md в указанную папку."""
    resolved_data = (data_dir or PROJECT_ROOT / "data").resolve()
    payload = PortalDataCache(resolved_data).get_bundle()["payload"]
    out_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    files = {
        "llms.txt": render_llms_txt(payload, base_url=base_url),
        "llms-full.txt": render_llms_full_txt(payload, base_url=base_url),
        "spec.json": render_spec_json(payload),
        "SKILL.md": render_skill_md(payload),
    }
    for name, content in files.items():
        target = out_dir / name
        target.write_text(content, encoding="utf-8")
        written.append(target)
    return written


app = create_app()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Веб-портал MVP bolid-kb (FastAPI).")
    parser.add_argument("--host", default="127.0.0.1", help="Хост сервера (по умолчанию 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8080, help="Порт сервера (по умолчанию 8080)")
    parser.add_argument("--reload", action="store_true", help="Автоперезагрузка uvicorn")
    parser.add_argument("--dump-exports", default=None, help="Сохранить llms.txt, spec.json, SKILL.md в папку и выйти")
    parser.add_argument("--base-url", default="", help="Базовый URL для ссылок внутри llms.txt")
    args = parser.parse_args(argv)

    if args.dump_exports:
        written = dump_exports(Path(args.dump_exports), base_url=args.base_url)
        for path in written:
            print(f"Saved: {path}")
        return 0

    import uvicorn

    uvicorn.run(
        "portal_app:app" if args.reload else app,
        host=args.host,
        port=args.port,
        reload=args.reload,
        app_dir=str(SCRIPT_DIR) if args.reload else None,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
