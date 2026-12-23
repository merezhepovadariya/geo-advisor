"""Where is a business missing?

For every populated cell we ask: if a new outlet opened here, how many residents
within walking distance would it get if they were shared equally with competitors?

    residents_per_outlet = residents nearby / (competitors nearby + 1)

Locations are ranked by score: the same number, raised when a landmark next door is known to
attract customers of this category (see location_rules).
"""

from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from geo_advisor.domain.competitors import CompetitorProfiles, Strength
from geo_advisor.domain.geometry import Point, SpatialIndex
from geo_advisor.domain.location_rules import ATTRACTION, ATTRACTION_RADIUS_M, attraction
from geo_advisor.domain.models import Category, CityData, Landmark, Place

WALKING_RADIUS_M = 800

RESIDENTS_PER_MAPPED_PLACE = 1500
"""An area with more residents than this per known place is treated as poorly mapped."""


@dataclass(frozen=True, slots=True)
class LocationReport:
    point: Point
    category: Category
    radius_m: float
    residents: int
    competitors: int
    nearest_competitor_m: int | None
    """None when there is no competitor inside the radius."""
    mapped_places: int
    """Known places of every category nearby. Few of them among many residents means the area
    is poorly mapped, so missing competitors prove nothing."""

    competitors_by_strength: Mapping[Strength, int]
    attractions: tuple[Landmark, ...] = ()
    """Landmarks next door that attract customers of this category, nearest first."""

    @property
    def score(self) -> int:
        factor = attraction(self.category, (landmark.kind for landmark in self.attractions))
        return round(self.residents_per_outlet * factor)

    @property
    def is_well_mapped(self) -> bool:
        return self.mapped_places * RESIDENTS_PER_MAPPED_PLACE >= self.residents

    @property
    def residents_per_outlet(self) -> int:
        return round(self.residents / (self.competitors + 1))


class GapAnalysis:
    def __init__(self, city: CityData) -> None:
        self._cells = city.population
        self._profiles = CompetitorProfiles(city.places)
        self._population = SpatialIndex(city.population, lambda cell: cell.center)
        self._all_places = SpatialIndex(city.places, lambda place: place.point)
        self._landmarks = SpatialIndex(city.landmarks, lambda landmark: landmark.point)
        self._places: dict[Category, SpatialIndex[Place]] = {
            category: SpatialIndex(
                (place for place in city.places if place.category is category),
                lambda place: place.point,
            )
            for category in Category
        }

    def report(
        self, category: Category, point: Point, radius_m: float = WALKING_RADIUS_M
    ) -> LocationReport:
        competitors = self._places[category].within(point, radius_m)
        residents = sum(cell.residents for _, cell in self._population.within(point, radius_m))
        return LocationReport(
            point=point,
            category=category,
            radius_m=radius_m,
            residents=round(residents),
            competitors=len(competitors),
            nearest_competitor_m=round(competitors[0][0]) if competitors else None,
            mapped_places=len(self._all_places.within(point, radius_m)),
            competitors_by_strength=Counter(
                self._profiles.of(place).strength for _, place in competitors
            ),
            attractions=self._attractions(category, point),
        )

    def _attractions(self, category: Category, point: Point) -> tuple[Landmark, ...]:
        useful = ATTRACTION.get(category, {})
        nearest: dict[tuple[str, str | None], Landmark] = {}
        for _, landmark in self._landmarks.within(point, ATTRACTION_RADIUS_M):
            if landmark.kind in useful:
                nearest.setdefault((landmark.kind, landmark.name), landmark)
        return tuple(nearest.values())

    def report_all(self, category: Category) -> dict[str, LocationReport]:
        """A report for every populated cell, keyed by cell id."""
        return {cell.id: self.report(category, cell.center) for cell in self._cells}


def best_locations(reports: Iterable[LocationReport], limit: int) -> list[LocationReport]:
    """The strongest locations, skipping ones that share a walking area with a better one."""
    chosen: list[LocationReport] = []
    for report in sorted(reports, key=lambda r: r.score, reverse=True):
        if len(chosen) == limit:
            break
        if all(report.point.distance_to(c.point) >= report.radius_m for c in chosen):
            chosen.append(report)
    return chosen
