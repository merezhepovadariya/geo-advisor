from functools import cache

from geo_advisor.domain.competitors import CompetitorProfiles
from geo_advisor.domain.gap_analysis import (
    WALKING_RADIUS_M,
    GapAnalysis,
    LocationReport,
    best_locations,
)
from geo_advisor.domain.geometry import Point, SpatialIndex
from geo_advisor.domain.location_rules import can_open
from geo_advisor.domain.models import Category, CityData, Place


class CityService:
    """Every question the map, the CLI and the AI advisor can ask about the city."""

    def __init__(self, city: CityData) -> None:
        self._places = SpatialIndex(city.places, lambda place: place.point)
        self.profile_of = CompetitorProfiles(city.places).of
        self._cells = {cell.id: cell for cell in city.population}
        self._analysis = GapAnalysis(city)
        # The city does not change while the app runs, so each category is analysed once.
        self.reports_by_cell = cache(self._analysis.report_all)

    def places_nearby(
        self, category: Category, center: Point, radius_m: float
    ) -> list[tuple[float, Place]]:
        found = self._places.within(center, radius_m)
        return [(distance, place) for distance, place in found if place.category is category]

    def analyze_location(
        self, category: Category, point: Point, radius_m: float = WALKING_RADIUS_M
    ) -> LocationReport:
        return self._analysis.report(category, point, radius_m)

    def can_open(self, category: Category, cell_id: str) -> bool:
        return can_open(category, self._cells[cell_id])

    def find_gaps(
        self,
        category: Category,
        limit: int,
        near: Point | None = None,
        within_m: float = 3000,
    ) -> list[LocationReport]:
        """Best places for a new outlet, in the whole city or around one point.

        Poorly mapped areas are left out: there a gap says more about the map than the city.
        So are cells mostly taken by grounds where this category cannot open.
        """
        reports = [
            report
            for cell_id, report in self.reports_by_cell(category).items()
            if report.is_well_mapped and self.can_open(category, cell_id)
        ]
        if near is not None:
            reports = [r for r in reports if near.distance_to(r.point) <= within_m]
        return best_locations(reports, limit)
