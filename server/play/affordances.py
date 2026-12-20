"""Modular ActionRegistry for compositional resident-play steps."""

from collections.abc import Callable
from dataclasses import dataclass

from ..life.rules import check_norm_rule

ActionFn = Callable[..., tuple[dict | None, str | None]]


@dataclass(frozen=True)
class ActionSpec:
    kind: str
    handler: ActionFn
    norm_keys: Callable[[dict], set[str]] | None = None


class ActionRegistry:
    def __init__(self):
        self._specs: dict[str, ActionSpec] = {}

    def register(
        self,
        kind: str | tuple[str, ...],
        handler: ActionFn,
        *,
        norm_keys: Callable[[dict], set[str]] | None = None,
    ) -> None:
        kinds = (kind,) if isinstance(kind, str) else kind
        for k in kinds:
            self._specs[k] = ActionSpec(kind=k, handler=handler, norm_keys=norm_keys)

    def lookup(self, kind: str) -> ActionSpec | None:
        return self._specs.get(kind)

    def check_norms(self, world, step: dict) -> str | None:
        if not world.package.norm_rules:
            return None
        site_id = world.me.get("place")
        if not site_id:
            return None
        from . import space

        zone_id = space.zone(world, world.actor, site_id)
        spec = self._specs.get(step["kind"])
        keys = {step["kind"]}
        if spec and spec.norm_keys:
            keys |= spec.norm_keys(step)
        if step["kind"] == "use_affordance" and step.get("affordance_id"):
            keys.add(step["affordance_id"])
        return check_norm_rule(
            world.people[world.actor],
            site_id,
            zone_id,
            keys,
            world.package.norm_rules,
        )
