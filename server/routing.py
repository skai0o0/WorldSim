"""Task-level routing across self-hosted chat/logic/writer models and Decision APIs."""

import itertools
import os
import threading
from dataclasses import dataclass
from hashlib import sha256
from typing import Literal
from uuid import UUID

from .config import Settings
from .decisions import DecisionProfile

Sensitivity = Literal["standard", "adult_private"]
ChatTask = Literal["writer", "logic", "interpreter", "chat"]
DecisionStrategy = Literal["pinned", "round_robin", "ab_session", "local_only"]


def route_usable(
    route: Settings | None, *, sensitivity: Sensitivity = "standard"
) -> tuple[bool, str | None]:
    if route is None or not route.key:
        return False, "local_unavailable"
    if (
        route.endpoint not in ("owner_inference", "custom")
        and os.getenv("WORLDSIM_ENABLE_HOSTED") != "1"
    ):
        return False, "local_unavailable"
    if sensitivity == "adult_private" and not route.allows_adult:
        return False, "adult_route_unavailable"
    return True, None


@dataclass(frozen=True)
class RoutePolicy:
    writer_profile: str
    logic_profile: str
    decision_profiles: tuple[str, ...] = ()
    decision_strategy: DecisionStrategy = "round_robin"
    adult_decision_profile: str = ""
    explicit_decisions: bool = False

    @classmethod
    def from_env(cls, default_id: str) -> "RoutePolicy":
        writer = os.getenv("WORLDSIM_WRITER_PROFILE", "").strip() or default_id
        logic = os.getenv("WORLDSIM_LOGIC_PROFILE", "").strip() or default_id
        raw_decisions = os.getenv("WORLDSIM_DECISION_PROFILES", "").strip()
        decisions = tuple(p.strip() for p in raw_decisions.split(",") if p.strip())
        strategy = os.getenv("WORLDSIM_DECISION_STRATEGY", "round_robin").strip()
        if strategy not in ("pinned", "round_robin", "ab_session", "local_only"):
            strategy = "round_robin"
        adult_decision = os.getenv("WORLDSIM_ADULT_DECISION_PROFILE", "").strip() or logic
        return cls(
            writer_profile=writer,
            logic_profile=logic,
            decision_profiles=decisions,
            decision_strategy=strategy,  # type: ignore[arg-type]
            adult_decision_profile=adult_decision,
            explicit_decisions=bool(decisions),
        )


class TaskRouter:
    """Resolve one deterministic route per task without silent cross-provider fallback."""

    def __init__(
        self,
        owner: Settings,
        *,
        chat_routes: dict[str, Settings] | None = None,
        decision_routes: dict[str, DecisionProfile] | None = None,
        policy: RoutePolicy | None = None,
    ):
        self.owner = owner
        self.chat_routes: dict[str, Settings] = (
            dict(chat_routes) if chat_routes is not None else {owner.id: owner}
        )
        self.decision_routes: dict[str, DecisionProfile] = (
            dict(decision_routes) if decision_routes is not None else {}
        )
        self.policy = policy or RoutePolicy.from_env(owner.id)
        self._lock = threading.Lock()
        self._counter = itertools.count()

    @classmethod
    def ensure(cls, target: "TaskRouter | Settings") -> "TaskRouter":
        if isinstance(target, cls):
            return target
        return cls(target)

    def configure(
        self,
        chat_routes: dict[str, Settings],
        decision_routes: dict[str, DecisionProfile] | None = None,
    ) -> None:
        self.chat_routes = dict(chat_routes)
        self.decision_routes = dict(decision_routes) if decision_routes is not None else {}

    def _active_decision_ids(self) -> tuple[str, ...]:
        if self.policy.decision_profiles:
            return self.policy.decision_profiles
        return tuple(self.decision_routes.keys())

    def _pick(self, candidates: list[DecisionProfile], session_id: UUID | str | None) -> DecisionProfile:
        strategy = self.policy.decision_strategy
        if strategy == "pinned" or len(candidates) == 1:
            return candidates[0]
        if strategy == "ab_session":
            seed = str(session_id or "")
            idx = int(sha256(seed.encode()).hexdigest()[:8], 16) % len(candidates)
            return candidates[idx]
        with self._lock:
            idx = next(self._counter) % len(candidates)
        return candidates[idx]

    def resolve_chat(
        self, task: ChatTask, *, sensitivity: Sensitivity = "standard"
    ) -> tuple[Settings | None, str | None]:
        if task == "writer":
            profile_id = self.policy.writer_profile
        elif task in ("logic", "interpreter"):
            profile_id = self.policy.logic_profile
        else:
            profile_id = self.owner.id
        route = self.chat_routes.get(profile_id)
        if route is None:
            return None, "profile_unavailable"
        ok, err = route_usable(route, sensitivity=sensitivity)
        if not ok:
            return None, err
        return route, None

    def resolve_decision(
        self,
        *,
        session_id: UUID | str | None = None,
        sensitivity: Sensitivity = "standard",
    ) -> dict:
        if sensitivity != "adult_private" and (
            explicit_model := os.getenv("WORLDSIM_PLAY_DECISION_MODEL", "").strip()
        ):
            return {
                "mode": "openrouter_decisions",
                "model": explicit_model,
                "profile_id": "env_decision",
                "verified_models": None,
                "key": None,
                "policy": "pinned_env",
            }
        strategy = self.policy.decision_strategy
        ids = self._active_decision_ids()
        if sensitivity == "adult_private":
            if strategy != "local_only" and ids:
                adult_candidates = [
                    self.decision_routes[pid]
                    for pid in ids
                    if pid in self.decision_routes and self.decision_routes[pid].allow_adult
                ]
                if adult_candidates and os.getenv("WORLDSIM_ENABLE_HOSTED") == "1":
                    chosen = self._pick(adult_candidates, session_id)
                    return {
                        "mode": "openrouter_decisions",
                        "model": chosen.model,
                        "profile_id": chosen.id,
                        "verified_models": frozenset(
                            p.model for p in self.decision_routes.values() if p.verified
                        ),
                        "key": chosen.key,
                        "policy": strategy,
                    }
            adult_id = self.policy.adult_decision_profile or self.policy.logic_profile
            route = self.chat_routes.get(adult_id)
            if route is None:
                return {"mode": "unavailable", "error": "adult_route_unavailable"}
            ok, err = route_usable(route, sensitivity="adult_private")
            if not ok:
                return {"mode": "unavailable", "error": err or "adult_route_unavailable"}
            return {
                "mode": "structured_chat",
                "route": route,
                "profile_id": route.id,
                "policy": "adult_private",
            }
        if strategy != "local_only" and ids:
            if os.getenv("WORLDSIM_ENABLE_HOSTED") != "1":
                return {"mode": "unavailable", "error": "decision_unavailable"}
            candidates = [self.decision_routes[pid] for pid in ids if pid in self.decision_routes]
            if self.policy.explicit_decisions and len(candidates) != len(ids):
                return {"mode": "unavailable", "error": "decision_unavailable"}
            if candidates:
                chosen = self._pick(candidates, session_id)
                return {
                    "mode": "openrouter_decisions",
                    "model": chosen.model,
                    "profile_id": chosen.id,
                    "verified_models": frozenset(
                        p.model for p in self.decision_routes.values() if p.verified
                    ),
                    "key": chosen.key,
                    "policy": strategy,
                }
        route, err = self.resolve_chat("logic", sensitivity=sensitivity)
        if err or route is None:
            return {"mode": "unavailable", "error": err or "local_unavailable"}
        return {
            "mode": "structured_chat",
            "route": route,
            "profile_id": route.id,
            "policy": "self_hosted",
        }

    def summary(self) -> dict:
        return {
            "writer_profile": self.policy.writer_profile,
            "logic_profile": self.policy.logic_profile,
            "adult_decision_profile": self.policy.adult_decision_profile,
            "decision_strategy": self.policy.decision_strategy,
            "decision_profiles": [
                self.decision_routes[pid].public
                for pid in self._active_decision_ids()
                if pid in self.decision_routes
            ],
            "chat_profiles": [
                {
                    "id": r.id,
                    "model": r.model,
                    "endpoint": r.endpoint,
                    "codec": r.codec,
                    "allow_adult": r.allows_adult,
                    "configured": bool(r.key),
                    "tasks": list(r.tasks),
                }
                for r in self.chat_routes.values()
            ],
        }
