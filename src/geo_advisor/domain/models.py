"""The things the application talks about."""

from dataclasses import dataclass
from enum import StrEnum

from geo_advisor.domain.geometry import Point


class Category(StrEnum):
    PHARMACY = "pharmacy"
    CAFE = "cafe"
    SUPERMARKET = "supermarket"
    CONVENIENCE = "convenience"
    DENTIST = "dentist"
    HAIRDRESSER = "hairdresser"


@dataclass(frozen=True, slots=True)
class Place:
    id: str
    category: Category
    name: str | None
    point: Point
    cuisine: str | None = None
    opening_hours: str | None = None


@dataclass(frozen=True, slots=True)
class ResidentialBuilding:
    point: Point
    living_area_m2: float


@dataclass(frozen=True, slots=True)
class PopulationCell:
    """A small hexagon of the city with an estimated number of residents."""

    id: str
    center: Point
    residents: float
    non_commercial_share: float = 0
    """Part of the cell taken by schools, hospitals, parks and the like, from 0 to 1."""

    @property
    def is_commercial(self) -> bool:
        """Whether a business could open here: at least half of the cell is not off limits."""
        return self.non_commercial_share <= 0.5


@dataclass(frozen=True, slots=True)
class CityData:
    """Everything the analysis needs to know about one city."""

    places: tuple[Place, ...]
    population: tuple[PopulationCell, ...]
