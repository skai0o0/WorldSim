from uuid import UUID

from fastapi import APIRouter, Request

from .contracts import Branch, Evidence, Person, Scene, SceneCommand, Variant
from .store import SceneStore
from .writer import LocalWriter


def scene_router(engine, owner, settings, generator):
    router = APIRouter(prefix="/api/scenes", tags=["scenes"])
    store = SceneStore(engine)

    @router.post("", status_code=201)
    def create_scene(request: Request, variant: Variant = "standard") -> Scene:
        return store.create(owner(request), variant)

    @router.get("")
    def scenes(request: Request) -> list[Branch]:
        return store.branches(owner(request))

    @router.get("/{sid}")
    def scene(sid: UUID, request: Request) -> Scene:
        return store.view(owner(request), sid)

    @router.post("/{sid}/turns")
    def play(sid: UUID, command: SceneCommand, request: Request) -> Scene:
        return store.submit(
            owner(request), sid, command, LocalWriter(settings, generator)
        )

    @router.get("/{sid}/observations/{viewer}")
    def observations(sid: UUID, viewer: Person, request: Request) -> list[Evidence]:
        return store.observations(owner(request), sid, viewer)

    return router
