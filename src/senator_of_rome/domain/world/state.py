"""Objective world state available only to the simulation."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from senator_of_rome.core.ids import require_id


@dataclass(slots=True)
class WorldState:
    """Province controllers and contested flags.

    This is objective truth. The UI must receive perceived owners through
    :class:`~senator_of_rome.domain.information.state.KnowledgeState` instead.
    """

    controllers: dict[str, str]
    contested: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not isinstance(self.controllers, Mapping):
            raise TypeError("world.controllers must be a mapping")
        controllers: dict[str, str] = {}
        for province_id, controller_id in self.controllers.items():
            province = require_id(province_id, field="world.controllers.key")
            controller = require_id(controller_id, field=f"world.controllers[{province}]")
            controllers[province] = controller
        if not controllers:
            raise ValueError("world.controllers must not be empty")
        contested = tuple(sorted(set(self.contested)))
        for province_id in contested:
            require_id(province_id, field="world.contested")
            if province_id not in controllers:
                raise ValueError(f"contested province is not controlled: {province_id}")
        self.controllers = controllers
        self.contested = contested
