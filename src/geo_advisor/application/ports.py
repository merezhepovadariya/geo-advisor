"""What the application needs from the outside world.

Infrastructure implements these protocols; the application never imports it.
"""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Literal, Protocol

from geo_advisor.domain.geometry import Point
from geo_advisor.domain.models import CityData, Ground, Place, ResidentialBuilding


@dataclass(frozen=True, slots=True)
class RawCity:
    places: tuple[Place, ...]
    buildings: tuple[ResidentialBuilding, ...]
    grounds: tuple[Ground, ...]


@dataclass(frozen=True, slots=True)
class ChatTurn:
    role: Literal["user", "assistant"]
    text: str


class AdvisorUnavailable(Exception):
    """The AI advisor cannot answer right now. The message is safe to show to the user."""


class CitySource(Protocol):
    """Where raw city data comes from (OpenStreetMap today)."""

    def load(self) -> RawCity: ...


class PlaceSource(Protocol):
    """A more reliable list of some places, used to fill the holes in the city data."""

    def load(self) -> tuple[Place, ...]: ...


class CityRepository(Protocol):
    """Where prepared city data is stored."""

    def save(self, city: CityData) -> None: ...

    def load(self) -> CityData: ...


class HexGrid(Protocol):
    def cell_of(self, point: Point) -> str: ...

    def center_of(self, cell_id: str) -> Point: ...

    def boundary_of(self, cell_id: str) -> list[Point]: ...

    def covered_share(self, areas: Iterable[list[Point]]) -> dict[str, float]:
        """Which part of each cell the areas cover, from 0 to 1. Untouched cells are omitted."""
        ...


class Advisor(Protocol):
    """Answers free-form questions about the city."""

    def answer(self, conversation: Sequence[ChatTurn], selected: Point | None) -> str: ...
