"""The things the application talks about."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum

from geo_advisor.domain.geometry import Point


class Category(StrEnum):
    PHARMACY = "pharmacy"
    COFFEE = "coffee"
    """Coffee houses and coffee points."""
    CAFE = "cafe"
    """Places to eat: canteens, grills, bakeries with tables. Not coffee houses."""
    SUPERMARKET = "supermarket"
    CONVENIENCE = "convenience"
    DENTIST = "dentist"
    HAIRDRESSER = "hairdresser"


class GroundKind(StrEnum):
    HOSPITAL = "hospital"
    CLINIC = "clinic"
    SCHOOL = "school"
    UNIVERSITY = "university"
    PARK = "park"
    OFFICE = "office"
    """Business centres and other office buildings."""
    COWORKING = "coworking"
    RESTRICTED = "restricted"
    """Cemeteries, military sites, prisons, nature reserves."""


@dataclass(frozen=True, slots=True)
class Ground:
    """The territory of a school, a hospital, a park and so on."""

    kind: GroundKind
    name: str | None
    outline: list[Point]

    @property
    def is_area(self) -> bool:
        """False when only a single point or an open line is known."""
        return len(self.outline) >= 4 and self.outline[0] == self.outline[-1]


@dataclass(frozen=True, slots=True)
class Landmark:
    """One point on the edge of a ground. A large park is many landmarks."""

    kind: GroundKind
    name: str | None
    point: Point


@dataclass(frozen=True, slots=True)
class Place:
    id: str
    category: Category
    name: str | None
    point: Point
    cuisine: str | None = None
    opening_hours: str | None = None
    brand: str | None = None
    website: str | None = None
    """Own site or, failing that, an Instagram page."""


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
    ground_shares: Mapping[GroundKind, float] = field(default_factory=dict)
    """Which part of the cell each kind of ground takes, from 0 to 1."""


@dataclass(frozen=True, slots=True)
class CityData:
    """Everything the analysis needs to know about one city."""

    places: tuple[Place, ...]
    population: tuple[PopulationCell, ...]
    landmarks: tuple[Landmark, ...] = ()
