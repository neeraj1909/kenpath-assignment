"""FastAPI delivery boundary for the fictional mutation-review workflow."""

import hmac
import json
import os
import secrets
import sqlite3
import time
from collections import deque
from contextlib import asynccontextmanager, closing
from datetime import date
from pathlib import Path
from typing import Annotated

import uvicorn
from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi import Path as PathParam
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from starlette.concurrency import run_in_threadpool

from . import ai, db, google_auth, workflow

load_dotenv(Path(__file__).resolve().parent.parent / ".env", override=False)

STATIC = Path(__file__).resolve().parent.parent / "static"
templates = Jinja2Templates(directory=STATIC)
SESSIONS = {}
SESSION_ACTORS = {}
LOGIN_FAILURES = {}
ASSIST_REQUESTS = deque()
ASSIST_ACTIVE = 0
SESSION_SECONDS = 8 * 60 * 60
SESSION_LIMIT = 256
LOGIN_WINDOW_SECONDS = 5 * 60
LOGIN_FAILURE_LIMIT = 5
LOGIN_PEER_LIMIT = 1024
ASSIST_WINDOW_SECONDS = 5 * 60
ASSIST_LIMIT = 30
ASSIST_CONCURRENCY = 2
SESSION_COOKIE = "namantaran_session"
# Notes and reasons permit 7,000 characters combined. JSON can encode a
# non-BMP character as two six-byte escapes, plus a small envelope.
MAX_JSON_BYTES = 96 * 1024
MAX_JSON_DEPTH = 100
CaseId = Annotated[int, PathParam(ge=1, le=2**63 - 1)]


@asynccontextmanager
async def lifespan(app):
    global ASSIST_ACTIVE
    username, password = os.getenv("APP_USERNAME"), os.getenv("APP_PASSWORD")
    if not username or not password:
        raise RuntimeError(
            "Set APP_USERNAME and APP_PASSWORD before starting the demo."
        )
    app.state.username, app.state.password = username, password
    app.state.db_path = os.getenv("APP_DB_PATH", "data/cases.sqlite3")
    db.initialize(app.state.db_path)
    yield
    SESSIONS.clear()
    SESSION_ACTORS.clear()
    google_auth.TRANSACTIONS.clear()
    LOGIN_FAILURES.clear()
    ASSIST_REQUESTS.clear()
    ASSIST_ACTIVE = 0


app = FastAPI(title="नामांतरण सहायक", docs_url=None, redoc_url=None, lifespan=lifespan)


def error(status, message):
    return JSONResponse(
        {"error": message}, status_code=status, headers={"Cache-Control": "no-store"}
    )


def session(request):
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        return None
    expiry = SESSIONS.get(token, 0)
    if expiry <= time.monotonic():
        SESSIONS.pop(token, None)
        SESSION_ACTORS.pop(token, None)
        return None
    return token


def actor_for(request):
    return SESSION_ACTORS.get(session(request), app.state.username)


def create_session(request, actor, response):
    now = time.monotonic()
    old = session(request)
    for token, expiry in list(SESSIONS.items()):
        if expiry <= now:
            SESSIONS.pop(token, None)
            SESSION_ACTORS.pop(token, None)
    if not old and len(SESSIONS) >= SESSION_LIMIT:
        return error(429, "अभी बहुत से उपयोगकर्ता लॉग इन हैं। कुछ समय बाद कोशिश करें।")
    if old:
        SESSIONS.pop(old, None)
        SESSION_ACTORS.pop(old, None)
    token = secrets.token_urlsafe(32)
    SESSIONS[token] = now + SESSION_SECONDS
    SESSION_ACTORS[token] = actor
    response.set_cookie(
        SESSION_COOKIE,
        token,
        httponly=True,
        samesite="strict",
        secure=os.getenv("APP_COOKIE_SECURE") == "1",
        path="/",
        max_age=SESSION_SECONDS,
    )
    return response


def same_origin(request):
    origin = request.headers.get("origin")
    if not origin:
        return True
    allowed = os.getenv("APP_ALLOWED_ORIGIN", "").rstrip("/")
    # Origin never contains the ASGI root path, even behind a prefix proxy.
    request_origin = f"{request.url.scheme}://{request.url.netloc}"
    return origin.rstrip("/") in {request_origin, allowed}


@app.middleware("http")
async def protections(request, call_next):
    if request.method == "POST":
        if not same_origin(request):
            return error(403, "अनुरोध का स्रोत स्वीकार नहीं है।")
        try:
            length = int(request.headers.get("content-length", "0"))
        except ValueError:
            return error(400, "अनुरोध सही नहीं है।")
        if (
            length < 1
            or length > MAX_JSON_BYTES
            or request.headers.get("content-type", "").split(";")[0]
            != "application/json"
        ):
            return error(400, "अनुरोध सही नहीं है।")
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Cache-Control"] = "no-store"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; style-src 'self'; script-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
    )
    return response


@app.exception_handler(workflow.WorkflowError)
async def workflow_error(request, exc):
    return error(exc.status, str(exc))


@app.exception_handler(RequestValidationError)
async def request_validation_error(request, exc):
    return error(422, "अनुरोध सही नहीं है।")


@app.exception_handler(sqlite3.OperationalError)
async def database_error(request, exc):
    return error(503, "रिकॉर्ड अभी उपलब्ध नहीं है। थोड़ी देर बाद फिर कोशिश करें।")


async def json_body(request):
    try:
        raw = await request.body()
        if len(raw) > MAX_JSON_BYTES:
            raise ValueError()
        result = json.loads(raw)
        if not isinstance(result, dict):
            raise ValueError()
        # Validate all strings, including keys nested in arrays/objects, before
        # authentication or persistence can attempt UTF-8 encoding. Iterative
        # traversal also bounds nesting without relying on Python recursion.
        pending = [(result, 0)]
        while pending:
            value, depth = pending.pop()
            if depth > MAX_JSON_DEPTH:
                raise ValueError()
            if isinstance(value, str):
                value.encode("utf-8")
            elif isinstance(value, dict):
                pending.extend(
                    (item, depth + 1) for pair in value.items() for item in pair
                )
            elif isinstance(value, list):
                pending.extend((item, depth + 1) for item in value)
        return result
    except (ValueError, UnicodeError, RecursionError):
        raise workflow.WorkflowError("अनुरोध सही नहीं है।")


@app.post("/api/login")
async def login(request: Request):
    data = await json_body(request)
    peer = request.client.host if request.client else "unknown"
    now = time.monotonic()
    failures = [
        stamp
        for stamp in LOGIN_FAILURES.get(peer, [])
        if now - stamp < LOGIN_WINDOW_SECONDS
    ]
    if peer not in LOGIN_FAILURES and len(LOGIN_FAILURES) >= LOGIN_PEER_LIMIT:
        for old_peer, stamps in list(LOGIN_FAILURES.items()):
            if not any(now - stamp < LOGIN_WINDOW_SECONDS for stamp in stamps):
                del LOGIN_FAILURES[old_peer]
        if len(LOGIN_FAILURES) >= LOGIN_PEER_LIMIT:
            return error(429, "अभी बहुत से लॉग इन प्रयास हो रहे हैं। कुछ समय बाद कोशिश करें।")
    if len(failures) >= LOGIN_FAILURE_LIMIT:
        LOGIN_FAILURES[peer] = failures
        return error(429, "कई असफल प्रयास हुए हैं। कुछ समय बाद फिर कोशिश करें।")
    username, password = data.get("username"), data.get("password")
    if (
        not isinstance(username, str)
        or not isinstance(password, str)
        or not (
            hmac.compare_digest(username.encode(), app.state.username.encode())
            and hmac.compare_digest(password.encode(), app.state.password.encode())
        )
    ):
        LOGIN_FAILURES[peer] = [*failures, now]
        return error(401, "लॉग इन जानकारी सही नहीं है।")
    LOGIN_FAILURES.pop(peer, None)
    return create_session(request, app.state.username, JSONResponse({"ok": True}))


@app.get("/api/auth/config")
def auth_config():
    return {"google_enabled": google_auth.config() is not None}


@app.get("/auth/google/start")
def google_start():
    result = google_auth.start()
    if not result:
        return error(503, "Google लॉग इन अभी उपलब्ध नहीं है। पासवर्ड का उपयोग करें।")
    browser, url = result
    response = RedirectResponse(url, status_code=302)
    response.set_cookie(
        google_auth.COOKIE,
        browser,
        httponly=True,
        samesite="lax",
        secure=os.getenv("APP_COOKIE_SECURE") == "1",
        path="/auth/google/callback",
        max_age=google_auth.LIFETIME,
    )
    return response


@app.get("/auth/google/callback")
async def google_callback(request: Request):
    entry = google_auth.consume(
        request.cookies.get(google_auth.COOKIE), request.query_params.get("state")
    )
    if (
        not entry
        or request.query_params.get("error")
        or not request.query_params.get("code")
    ):
        response = error(
            400, "Google लॉग इन पूरा नहीं हुआ। फिर प्रयास करें या पासवर्ड का उपयोग करें।"
        )
    else:
        verified = await google_auth.exchange(request.query_params["code"], entry)
        # A session-scoped label avoids exposing a stable Google ID in the
        # shared demo's case history.
        actor = "Google-" + secrets.token_hex(4)
        response = (
            create_session(request, actor, RedirectResponse("/", status_code=303))
            if verified
            else error(401, "Google लॉग इन सत्यापित नहीं हुआ। पासवर्ड का उपयोग करें।")
        )
    response.delete_cookie(
        google_auth.COOKIE,
        path="/auth/google/callback",
        httponly=True,
        samesite="lax",
        secure=os.getenv("APP_COOKIE_SECURE") == "1",
    )
    return response


@app.post("/api/logout")
async def logout(request: Request):
    await json_body(request)
    token = session(request)
    if not token:
        return error(401, "पहले लॉग इन करें।")
    SESSIONS.pop(token, None)
    SESSION_ACTORS.pop(token, None)
    response = JSONResponse({"ok": True})
    response.delete_cookie(
        SESSION_COOKIE,
        path="/",
        httponly=True,
        samesite="strict",
        secure=os.getenv("APP_COOKIE_SECURE") == "1",
    )
    return response


def require_session(request):
    if not session(request):
        raise workflow.WorkflowError("पहले लॉग इन करें।", 401)


@app.post("/api/demo/cases", status_code=201)
async def new_demo_case(request: Request):
    require_session(request)
    if await json_body(request):
        return error(400, "केवल काल्पनिक उदाहरण बनाया जा सकता है।")

    def create():
        with closing(db.connect(app.state.db_path)) as conn:
            return db.create_demo_case(conn, actor_for(request))

    result = await run_in_threadpool(create)
    if result is None:
        return error(429, "डेमो प्रकरणों की सीमा पूरी हो गई है।")
    return result


@app.get("/api/cases")
def cases(request: Request):
    require_session(request)
    with closing(db.connect(app.state.db_path)) as conn:
        rows = [
            db.case_dict(row) for row in conn.execute("SELECT * FROM cases").fetchall()
        ]
        rows.sort(key=lambda case: (case["priority_rank"], case["id"]))
        return {"cases": rows}


@app.post("/api/cases", status_code=201)
async def new_case(request: Request):
    require_session(request)
    data = await json_body(request)
    fields = {
        "applicant",
        "village",
        "deed_plot",
        "record_plot",
        "seller",
        "buyer",
        "registration_reference",
        "registration_date",
    }
    if (
        set(data) - fields - {"fictional_acknowledged"}
        or data.get("fictional_acknowledged") is not True
    ):
        return error(400, "केवल काल्पनिक प्रकरण की जानकारी भरें।")
    values = {}
    for field in fields:
        value = data.get(field, "")
        if (
            not isinstance(value, str)
            or len(value) > 200
            or any(ord(char) < 32 for char in value)
        ):
            return error(400, "प्रकरण की जानकारी सही नहीं है।")
        values[field] = value.strip()
    if (
        not values["applicant"]
        or not values["village"]
        or not (values["deed_plot"] or values["record_plot"])
    ):
        return error(400, "आवेदक, गाँव और कम से कम एक गाटा संख्या भरें।")
    if values["registration_date"]:
        try:
            if (
                date.fromisoformat(values["registration_date"]).isoformat()
                != values["registration_date"]
            ):
                raise ValueError()
        except ValueError:
            return error(400, "पंजीकरण की तारीख सही नहीं है।")

    def create():
        with closing(db.connect(app.state.db_path)) as conn:
            return db.create_case(conn, actor_for(request), values)

    result = await run_in_threadpool(create)
    if result is None:
        return error(429, "डेमो प्रकरणों की सीमा पूरी हो गई है।")
    return result


@app.get("/api/cases/{case_id}")
def case_detail(case_id: CaseId, request: Request):
    require_session(request)
    with closing(db.connect(app.state.db_path)) as conn:
        result = db.detail(conn, case_id)
    return result if result else error(404, "प्रकरण नहीं मिला।")


@app.post("/api/cases/{case_id}/transition")
async def transition(case_id: CaseId, request: Request):
    require_session(request)
    data = await json_body(request)

    def apply_transition():
        with closing(db.connect(app.state.db_path)) as conn:
            return workflow.transition(conn, case_id, data, actor_for(request))

    return await run_in_threadpool(apply_transition)


@app.post("/api/cases/{case_id}/assist")
async def assistance(case_id: CaseId, request: Request):
    global ASSIST_ACTIVE
    require_session(request)
    data = await json_body(request)
    with closing(db.connect(app.state.db_path)) as conn:
        result = db.detail(conn, case_id)
    if not result:
        return error(404, "प्रकरण नहीं मिला।")
    stage = data.get("stage")
    if stage != result["case"]["status"] or stage not in (
        "intake",
        "inquiry",
        "review",
    ):
        return error(400, "वर्तमान चरण चुनें।")
    question = data.get("question", "")
    history = data.get("history", [])
    if (
        set(data) - {"stage", "question", "history"}
        or not isinstance(question, str)
        or len(question) > 1500
        or not isinstance(history, list)
        or len(history) > 6
        or (not question.strip() and ("question" in data or history))
    ):
        return error(400, "प्रश्न या बातचीत सही नहीं है।")
    for index, message in enumerate(history):
        if (
            not isinstance(message, dict)
            or set(message) != {"role", "text"}
            or message["role"] != ("user" if index % 2 == 0 else "assistant")
            or not isinstance(message["text"], str)
            or not message["text"].strip()
            or len(message["text"]) > 1500
        ):
            return error(400, "प्रश्न या बातचीत सही नहीं है।")
    if len(history) % 2:
        return error(400, "प्रश्न या बातचीत सही नहीं है।")
    now = time.monotonic()
    while ASSIST_REQUESTS and now - ASSIST_REQUESTS[0] >= ASSIST_WINDOW_SECONDS:
        ASSIST_REQUESTS.popleft()
    if len(ASSIST_REQUESTS) >= ASSIST_LIMIT or ASSIST_ACTIVE >= ASSIST_CONCURRENCY:
        return error(429, "AI सहायता अभी व्यस्त है। कुछ समय बाद फिर कोशिश करें।")
    ASSIST_REQUESTS.append(now)
    ASSIST_ACTIVE += 1
    try:
        if question:
            draft = await run_in_threadpool(
                ai.assist, result["case"], stage, question.strip(), history
            )
        else:
            draft = await run_in_threadpool(ai.assist, result["case"], stage)
        with closing(db.connect(app.state.db_path)) as conn:
            current = conn.execute(
                "SELECT version FROM cases WHERE id=?", (case_id,)
            ).fetchone()
        if current is None or current["version"] != result["case"]["version"]:
            return error(409, "प्रकरण बदल गया है। ताज़ा जानकारी खोलकर AI सहायता फिर लें।")
        return draft
    finally:
        ASSIST_ACTIVE -= 1


@app.get("/")
@app.get("/index.html")
def index(request: Request):
    root_path = request.scope.get("root_path", "").rstrip("/")
    return templates.TemplateResponse(
        request=request, name="index.html", context={"root_path": root_path}
    )


@app.get("/{path:path}")
def assets(path: str):
    names = {
        "app.js": "app.js",
        "style.css": "style.css",
        "privacy.html": "privacy.html",
    }
    filename = names.get(path)
    if not filename or not (STATIC / filename).is_file():
        return error(404, "पृष्ठ नहीं मिला।")
    return FileResponse(STATIC / filename)


def main():
    uvicorn.run(
        "app.server:app",
        host=os.getenv("APP_HOST", "127.0.0.1"),
        port=int(os.getenv("APP_PORT", os.getenv("PORT", "8000"))),
        workers=1,
        proxy_headers=False,
        access_log=False,
    )


if __name__ == "__main__":
    main()
