import asyncio
import hashlib
import secrets
from contextlib import asynccontextmanager
from uuid import UUID

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import create_engine
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .config import ROOT, Settings, database_url
from .contracts import Chat, Command, History, Profile, Receipt, Snapshot, Trace
from .inference import generate
from .profiles import load_routes
from .runtime import Runtime
from .scene.api import scene_router
from .store import Store

COOKIE = "worldsim_session"


def owner(request: Request):
    value = request.cookies.get(COOKIE)
    if not value:
        raise HTTPException(401, "session_required")
    return hashlib.sha256(value.encode()).hexdigest()


def create_app(settings=None, url=None, generator=generate):
    discover = settings is None
    settings = settings or Settings.load()
    store = Store(create_engine(url or database_url(), pool_pre_ping=True, hide_parameters=True))
    runtime = Runtime(store, settings, generator)

    @asynccontextmanager
    async def lifespan(app):
        if discover:
            runtime.routes = await load_routes(settings)
        await runtime.start()
        try:
            yield
        finally:
            await runtime.stop()

    app = FastAPI(title="WorldSim", lifespan=lifespan)
    app.include_router(scene_router(store.engine, owner, settings, generator))
    app.add_middleware(
        TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"]
    )

    @app.middleware("http")
    async def check_origin(request: Request, call_next):
        if request.method == "POST" and request.headers.get("origin") not in {
            None,
            "http://127.0.0.1:8781",
            "http://127.0.0.1:5187",
            "http://localhost:8781",
            "http://localhost:5187",
        }:
            return Response(status_code=403)
        response = await call_next(request)
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/api/profiles")
    def profiles(request: Request, response: Response) -> list[Profile]:
        if not request.cookies.get(COOKIE):
            response.set_cookie(
                COOKIE,
                secrets.token_urlsafe(32),
                httponly=True,
                samesite="strict",
                max_age=365 * 86400,
            )
        return [route.profile for route in runtime.routes.values()]

    @app.get("/api/conversations")
    def conversations(request: Request) -> list[Chat]:
        return store.chats(owner(request))

    @app.post("/api/conversations", status_code=201)
    def create(request: Request) -> Chat:
        return store.create(owner(request))

    @app.get("/api/conversations/{cid}")
    def history(cid: UUID, request: Request) -> History:
        return store.history(owner(request), cid)

    @app.post("/api/conversations/{cid}/turns", status_code=202)
    async def submit(cid: UUID, command: Command, request: Request) -> Receipt:
        tid, status = await asyncio.shield(runtime.submit(owner(request), cid, command))
        return Receipt(turn_id=tid, status=status, events_url=f"/api/turns/{tid}/events")

    @app.get("/api/turns/{tid}/trace")
    def trace(tid: UUID, request: Request) -> Trace:
        return store.trace(owner(request), tid)

    @app.get(
        "/api/turns/{tid}/events",
        responses={
            200: {"model": Snapshot, "description": "Server-sent snapshot and terminal events"}
        },
    )
    async def events(tid: UUID, request: Request):
        user = owner(request)
        await asyncio.to_thread(store.trace, user, tid)
        return StreamingResponse(
            runtime.events(user, tid),
            media_type="text/event-stream",
            headers={"X-Accel-Buffering": "no"},
        )

    @app.post("/api/turns/{tid}/cancel")
    async def cancel(tid: UUID, request: Request) -> Receipt:
        status = await runtime.cancel(owner(request), tid)
        return Receipt(turn_id=tid, status=status, events_url=f"/api/turns/{tid}/events")

    if (ROOT / "client/dist/index.html").is_file():
        app.mount("/", StaticFiles(directory=ROOT / "client/dist", html=True))
    return app
