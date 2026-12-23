from functools import cache

from geo_advisor.domain.gap_analysis import (
    WALKING_RADIUS_M,
    GapAnalysis,
    LocationReport,
    best_locations,
)
from geo_advisor.domain.geometry import Point, SpatialIndex
from geo_advisor.domain.models import Category, CityData, Place


class CityService:
    """Every question the map, the CLI and the AI advisor can ask about the city."""

    def __init__(self, city: CityData) -> None:
        self._places = SpatialIndex(city.places, lambda place: place.point)
        self._analysis = GapAnalysis(city)
        self.non_commercial_cells = {c.id for c in city.population if not c.is_commercial}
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

    def find_gaps(
        self,
        category: Category,
        limit: int,
        near: Point | None = None,
        within_m: float = 3000,
    ) -> list[LocationReport]:
        """Best places for a new outlet, in the whole city or around one point.

        Poorly mapped areas are left out: there a gap says more about the map than the city.
        So are cells mostly taken by schools, parks and other non-commercial grounds.
        """
        reports = [
            report
            for cell_id, report in self.reports_by_cell(category).items()
            if report.is_well_mapped and cell_id not in self.non_commercial_cells
        ]
        if near is not None:
            reports = [r for r in reports if near.distance_to(r.point) <= within_m]
        return best_locations(reports, limit)
