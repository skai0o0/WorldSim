import asyncio
from contextlib import asynccontextmanager
from uuid import UUID

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import create_engine
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .config import ROOT, Settings, database_url
from .contracts import Chat, Command, History, Profile, Receipt, Snapshot, Trace
from .encounters.api import encounter_router
from .inference import generate
from .life.api import life_router
from .play.api import play_router
from .profiles import load_all_routes
from .routing import RoutePolicy, TaskRouter
from .runtime import Runtime
from .scene.api import scene_router
from .sessions import active, identity, issue
from .sessions import require as require_session
from .store import Store

COOKIE = "worldsim_session"


def owner(request: Request):
    value = request.cookies.get(COOKIE)
    if not value:
        raise HTTPException(401, "session_required")
    return identity(value)


def create_app(settings=None, url=None, generator=generate, *, task_router=None):
    discover = settings is None
    settings = settings or Settings.load()
    router = task_router or (
        TaskRouter(settings)
        if discover
        else TaskRouter(
            settings,
            policy=RoutePolicy(
                writer_profile=settings.id,
                logic_profile=settings.id,
                adult_decision_profile=settings.id,
            ),
        )
    )
    store = Store(create_engine(url or database_url(), pool_pre_ping=True, hide_parameters=True))
    runtime = Runtime(store, settings, generator)

    @asynccontextmanager
    async def lifespan(app):
        if discover:
            chat_routes, decision_routes = await load_all_routes(settings)
            runtime.routes = chat_routes
            router.configure(chat_routes, decision_routes)
        await runtime.start()
        try:
            yield
        finally:
            await runtime.stop()

    app = FastAPI(title="WorldSim", lifespan=lifespan)
    app.include_router(scene_router(store.engine, owner, router, generator))
    app.include_router(life_router(store.engine, owner))
    app.include_router(play_router(store.engine, owner, router, generator))
    app.include_router(encounter_router(store.engine, owner, router, generator))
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

    @app.get("/api/routing")
    def routing(request: Request) -> dict:
        owner(request)
        return router.summary()

    @app.get("/api/sessions/age-gate")
    def age_gate_status(request: Request) -> dict:
        from .play.consent_gate import is_age_verified

        user = owner(request)
        with store.engine.begin() as conn:
            require_session(conn, user)
            return {"age_verified": is_age_verified(conn, user)}

    @app.post("/api/sessions/verify-age")
    def confirm_age_gate(request: Request, body: dict) -> dict:
        from .play.consent_gate import verify_age

        if body.get("confirmed_adult") is not True:
            raise HTTPException(422, "age_confirmation_required")
        user = owner(request)
        with store.engine.begin() as conn:
            verify_age(conn, user)
        return {"age_verified": True}

    @app.get("/api/profiles")
    def profiles(request: Request, response: Response) -> list[Profile]:
        token = request.cookies.get(COOKIE)
        with store.engine.begin() as conn:
            new_session = not token or not active(conn, identity(token))
            if new_session:
                token = issue(conn)
        if new_session:
            response.set_cookie(
                COOKIE,
                token,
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
