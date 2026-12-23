from contextlib import closing
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import access, sessions


class Login(BaseModel):
    username: str = Field(max_length=30)
    password: str = Field(min_length=1, max_length=128)


class Submission(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    resource: str
    reason: str = Field(min_length=10, max_length=300)


class Decision(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    status: Literal["approved", "declined", "cancelled"]
    note: str = Field(min_length=5, max_length=240)


def create_app(database: Path, passwords: dict[str, str], *, examples: bool = False) -> FastAPI:
    access.initialize(database, examples=examples)
    hashes = {name: sessions.hasher.hash(password) for name, password in passwords.items()}
    app = FastAPI(title="Grantdesk", docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def browser_policy(request: Request, call_next):
        # Only our same-origin UI sends this header. Do not enable cross-origin requests.
        if request.method == "POST":
            origin = request.headers.get("origin")
            expected = str(request.base_url).rstrip("/")
            if request.headers.get("x-grantdesk") != "web" or (origin and origin != expected):
                return JSONResponse({"detail": "Open Grantdesk in its own tab."}, status_code=403)
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; "
            "object-src 'none'; form-action 'self'"
        )
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        return response

    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])

    @app.exception_handler(RequestValidationError)
    async def invalid_form(request: Request, exc: RequestValidationError):
        # Avoid echoing form contents (including passwords) back to the browser.
        return JSONResponse({"detail": "Check the required fields and their length."}, status_code=422)

    @app.get("/api/directory")
    def directory():
        return {"people": access.PEOPLE, "resources": access.RESOURCES}

    @app.post("/api/login")
    def login(form: Login, request: Request, response: Response):
        stored = hashes.get(form.username)
        if not stored or not sessions.matches(stored, form.password):
            raise HTTPException(401, "Check the account and the password for this run.")
        with closing(access.connect(database)) as db:
            token = sessions.start(db, form.username, request.cookies.get(sessions.COOKIE))
        # The demo runs over HTTP on loopback only.
        response.set_cookie(sessions.COOKIE, token, httponly=True, samesite="strict",
                            max_age=sessions.LIFETIME, path="/")
        return {"username": form.username}

    @app.post("/api/logout")
    def logout(request: Request, response: Response):
        with closing(access.connect(database)) as db:
            sessions.end(db, request.cookies.get(sessions.COOKIE))
        response.delete_cookie(sessions.COOKIE, path="/")
        return {"signed_out": True}

    def signed_in(request: Request, db) -> str:
        username = sessions.current_user(db, request.cookies.get(sessions.COOKIE))
        if username is None:
            raise HTTPException(401, "Please sign in again.")
        # A different tab may have switched accounts while this form was open.
        if request.method == "POST" and request.headers.get("x-viewer") != username:
            raise HTTPException(409, "Account changed. Refresh the page before continuing.")
        return username

    @app.get("/api/requests")
    def inbox(request: Request):
        with closing(access.connect(database)) as db:
            username = signed_in(request, db)
            return {"username": username, "items": access.visible_requests(db, username)}

    @app.post("/api/requests", status_code=201)
    def submit(form: Submission, request: Request):
        with closing(access.connect(database)) as db:
            owner = signed_in(request, db)
            if form.resource not in access.RESOURCES:
                raise HTTPException(422, "Choose a resource from the list.")
            try:
                return {"id": access.submit(db, owner, form.resource, form.reason)}
            except access.DuplicateRequest as conflict:
                raise HTTPException(409, f"Your request for this resource is already {conflict}.")

    @app.post("/api/requests/{request_id}/outcome")
    def decide(request_id: int, form: Decision, request: Request):
        with closing(access.connect(database)) as db:
            username = signed_in(request, db)
            if not 0 < request_id < 2**63:
                raise HTTPException(404, "Request unavailable.")
            try:
                access.finish(db, username, request_id, form.status, form.note)
            except (LookupError, PermissionError):
                raise HTTPException(403, "This action is unavailable for your account.")
            except access.AlreadyDecided:
                raise HTTPException(409, "This request is already closed. Refresh to see the result.")
        return {"id": request_id, "status": form.status}

    app.mount("/", StaticFiles(directory=Path(__file__).parent / "static", html=True))
    return app
