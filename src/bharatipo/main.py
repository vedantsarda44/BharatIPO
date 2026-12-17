from __future__ import annotations

from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from jinja2 import TemplateNotFound

from .config import ROOT, Settings
from .models import AskRequest, AskResponse
from .provider import ParamClient
from .retrieval import AnswerService, SearchUnavailable, display_money
from .store import CorpusStore


def create_app(settings: Settings | None = None, store: CorpusStore | None = None, provider: ParamClient | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    store = store or CorpusStore(settings.data_path, settings.db_path, settings.data_path.parent / "manifest.json")
    provider = provider or ParamClient(settings)
    semantic_service: AnswerService | None = None
    semantic_error: str | None = None
    semantic_service = AnswerService(settings, store, provider)
    if semantic_service.index is None:
        semantic_error = "index_mismatch_or_unreadable"
    templates = Jinja2Templates(directory=str(ROOT / "templates"))

    app = FastAPI(title="BharatIPO", version="0.1.0", docs_url=None, redoc_url=None, openapi_url=None)
    app.state.settings = settings
    app.state.store = store
    app.state.provider = provider
    app.state.answer_service = semantic_service
    app.state.semantic_error = semantic_error
    app.mount("/static", StaticFiles(directory=str(ROOT / "static"), check_dir=False), name="static")

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
            "connect-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'"
        )
        if request.url.path.startswith("/api/") or request.url.path.startswith("/health/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(SearchUnavailable)
    async def search_unavailable(_: Request, exc: SearchUnavailable):
        messages = {
            "ipo_not_found": "This IPO is not in the selected research set.",
            "semantic_index_not_ready": "Search by meaning is not ready. You can choose keyword search.",
            "invalid_or_cross_ipo_history": "The earlier context does not belong to this IPO. Ask again without it.",
        }
        status = exc.status
        return JSONResponse(
            status_code=status,
            content={"error": {"code": exc.code, "message": messages.get(exc.code, "This search is unavailable. Please try an available search mode."), "retryable": status in (429, 503)}},
        )

    @app.exception_handler(RequestValidationError)
    async def invalid_request(_: Request, __: RequestValidationError):
        return JSONResponse(status_code=422, content={"error": {"code": "invalid_request", "message": "Check the question and selected language, then try again.", "retryable": False}})

    @app.exception_handler(HTTPException)
    async def http_error(_: Request, exc: HTTPException):
        if exc.status_code == 404:
            code, message = "not_found", "The requested resource was not found."
        elif exc.status_code == 422 and exc.detail == "Unsupported locale":
            code, message = "invalid_locale", "Choose English, Hindi, or Hinglish."
        elif exc.status_code == 422:
            code, message = "invalid_request", "Check the request details and try again."
        else:
            code, message = "request_failed", "The request could not be completed."
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": {"code": code, "message": message, "retryable": exc.status_code >= 500}},
            headers=exc.headers,
        )

    @app.get("/health/live")
    def live() -> dict[str, bool]:
        return {"alive": True}

    @app.get("/health/ready")
    def ready() -> dict[str, Any]:
        configured, reason = provider.ready()
        service = app.state.answer_service
        has_index = bool(service and service.index and service.index.vectors is not None)
        calibrated = bool(service and service.policy)
        reader = bool(store.ipos())
        semantic = reader and configured and has_index
        if semantic and not calibrated:
            mode, public_reason = "semantic_evidence_only", "thresholds_not_calibrated"
        elif semantic:
            mode, public_reason = "semantic", None
        elif reader:
            mode, public_reason = "keyword", reason or semantic_error or ("index_not_ready" if not has_index else "reader_not_ready")
        else:
            mode, public_reason = "unavailable", "no_reviewed_release"
        return {"reader": reader, "semantic": semantic, "calibrated_answers": bool(semantic and calibrated), "mode": mode, "reason": public_reason, "release_id": store.release_id}

    @app.get("/api/ipos")
    def api_ipos() -> dict[str, Any]:
        return {"release_id": store.release_id, "items": store.ipos()}

    @app.get("/api/ipos/{ipo_id}")
    def api_ipo(ipo_id: str, locale: str = "en") -> dict[str, Any]:
        if locale not in {"en", "hi", "hinglish"}:
            raise HTTPException(status_code=422, detail="Unsupported locale")
        ipo = store.ipo(ipo_id)
        if not ipo:
            raise SearchUnavailable("ipo_not_found", 404)
        facts = [display_money(fact) for fact in store.facts(ipo_id)]
        return {
            "release_id": store.release_id,
            "ipo": ipo,
            "documents": store.documents(ipo_id),
            "summaries": store.summaries(ipo_id, locale),
            "facts": facts,
            "terms": store.terms(locale),
            "coverage": ipo.get("coverage", []),
        }

    @app.post("/api/ipos/{ipo_id}/ask", response_model=AskResponse)
    def api_ask(ipo_id: str, body: AskRequest) -> AskResponse:
        service: AnswerService | None = app.state.answer_service
        if service is None:
            raise SearchUnavailable("semantic_index_invalid")
        return service.ask(ipo_id, body)

    @app.get("/api/evidence/{passage_id}")
    def api_evidence(passage_id: str) -> dict[str, Any]:
        passage = store.passage(passage_id)
        if passage is None:
            raise HTTPException(status_code=404, detail="Evidence not found")
        document = next((item for item in store.documents(passage["ipo_id"]) if item["id"] == passage["document_id"]), None)
        if document is None:
            raise HTTPException(status_code=404, detail="Source document not found")
        return {"passage": passage, "document": document}

    @app.get("/api/terms/{term_id}")
    def api_term(term_id: str, locale: str = "en") -> dict[str, Any]:
        if locale not in {"en", "hi", "hinglish"}:
            raise HTTPException(status_code=422, detail="Unsupported locale")
        term = store.term(term_id, locale)
        if term is None:
            raise HTTPException(status_code=404, detail="Reviewed definition not found in this language")
        return {"term": term}

    @app.get("/", response_class=HTMLResponse)
    def home(request: Request):
        context = {"request": request, "release_id": store.release_id, "ipos": store.ipos()}
        try:
            return templates.TemplateResponse(name="index.html", context=context)
        except (OSError, TemplateNotFound):
            return HTMLResponse("<!doctype html><title>BharatIPO</title><main><h1>Understand before you apply.</h1><p>The research reader is starting. No IPO is shown as covered until its evidence is reviewed.</p></main>")

    @app.get("/ipo/{ipo_id}", response_class=HTMLResponse)
    def workspace(request: Request, ipo_id: str, locale: str = "en"):
        if locale not in {"en", "hi", "hinglish"}:
            locale = "en"
        ipo = store.ipo(ipo_id)
        if ipo is None:
            raise HTTPException(status_code=404, detail="IPO not found")
        service = app.state.answer_service
        context = {
            "request": request,
            "release_id": store.release_id,
            "ipo_id": ipo_id,
            "ipo": ipo,
            "documents": store.documents(ipo_id),
            "summaries": store.summaries(ipo_id, locale),
            "facts": [display_money(fact) for fact in store.facts(ipo_id)],
            "terms": store.terms(locale),
            "locale": locale,
            "readiness": ready(),
        }
        try:
            return templates.TemplateResponse(name="workspace.html", context=context)
        except (OSError, TemplateNotFound):
            return HTMLResponse("<!doctype html><title>BharatIPO</title><main><h1>" + str(ipo.get("name", "IPO")) + "</h1><p>Historical research workspace. Reviewed content will appear here.</p></main>")

    return app


app = create_app()
