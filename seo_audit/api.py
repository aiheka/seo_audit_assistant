"""Flask API + web UI.  POST /api/audit {"url": "...", "max_pages": 20, "use_llm": true}"""
from __future__ import annotations

import logging
import threading
from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory

from .audit import run_audit
from .config import AuditConfig, LLMConfig
from .crawler import CrawlError
from .urls import InvalidURL, clean_user_url

log = logging.getLogger("seo_audit")
MAX_CONCURRENT_AUDITS = 2


def _error(code: str, message: str, status: int):
    return jsonify({"error": {"code": code, "message": message}}), status


def create_app(cfg: AuditConfig | None = None, llm_cfg: LLMConfig | None = None, llm_client=None) -> Flask:
    base_cfg = cfg or AuditConfig.from_env()
    app = Flask(__name__, static_folder=str(Path(__file__).parent / "static"), static_url_path="/static")
    slots = threading.BoundedSemaphore(MAX_CONCURRENT_AUDITS)

    @app.get("/")
    def index():
        return send_from_directory(app.static_folder, "index.html")

    @app.get("/api/health")
    def health():
        llm = llm_cfg if llm_cfg is not None else LLMConfig.from_env()
        return jsonify({"status": "ok", "llm_configured": llm.configured,
                        "max_pages_limit": base_cfg.hard_max_pages})

    @app.post("/api/audit")
    def audit():
        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            return _error("invalid_request", 'Send a JSON body like {"url": "https://example.com"}.', 400)
        if "url" not in body:
            return _error("missing_url", 'The "url" field is required.', 400)

        max_pages = body.get("max_pages", base_cfg.max_pages)
        if isinstance(max_pages, bool) or not isinstance(max_pages, int) or not 1 <= max_pages <= base_cfg.hard_max_pages:
            return _error("invalid_max_pages",
                          f'"max_pages" must be a whole number from 1 to {base_cfg.hard_max_pages}.', 400)
        use_llm = body.get("use_llm", True)
        if not isinstance(use_llm, bool):
            return _error("invalid_use_llm", '"use_llm" must be true or false.', 400)
        try:
            url = clean_user_url(body["url"], base_cfg.allow_private)
        except InvalidURL as exc:
            return _error(exc.code, exc.message, 400)

        if not slots.acquire(blocking=False):
            return _error("busy", "The server is already running audits. Please retry in a minute.", 429)
        try:
            run_cfg = AuditConfig(**{**base_cfg.__dict__, "max_pages": max_pages})
            return jsonify(run_audit(url, run_cfg, use_llm, llm_cfg, llm_client))
        except CrawlError as exc:
            return _error(exc.code, exc.message, exc.status)
        except Exception:
            log.exception("Audit failed unexpectedly")
            return _error("internal_error", "Something went wrong while auditing this site.", 500)
        finally:
            slots.release()

    @app.errorhandler(404)
    def not_found(_):
        return _error("not_found", "No such endpoint.", 404)

    @app.errorhandler(405)
    def wrong_method(_):
        return _error("method_not_allowed", "Use POST for /api/audit.", 405)

    @app.errorhandler(413)
    def too_big(_):
        return _error("invalid_request", "Request body too large.", 413)

    app.config["MAX_CONTENT_LENGTH"] = 16 * 1024
    return app
