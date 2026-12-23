from dataclasses import dataclass

from geo_advisor.application.city_service import CityService
from geo_advisor.application.ports import LiveDirectory, LiveDirectoryError
from geo_advisor.domain.competitors import Competitor
from geo_advisor.domain.gap_analysis import WALKING_RADIUS_M
from geo_advisor.domain.geometry import Point
from geo_advisor.domain.models import Category


@dataclass(frozen=True, slots=True)
class CompetitorsAround:
    total: int
    nearest: tuple[Competitor, ...]
    """May be shorter than total: a live directory returns only the closest ones."""
    residents: int
    is_live: bool
    warning: str | None = None

    @property
    def residents_per_outlet(self) -> int:
        return round(self.residents / (self.total + 1))


class FindCompetitors:
    """Checks one point against a live directory, or against the stored map without one."""

    def __init__(self, city: CityService, directory: LiveDirectory | None) -> None:
        self._city = city
        self._directory = directory

    def around(self, category: Category, point: Point) -> CompetitorsAround:
        residents = self._city.analyze_location(category, point).residents
        warning = None
        if self._directory:
            try:
                total, nearest = self._directory.search(category, point, WALKING_RADIUS_M)
                return CompetitorsAround(total, nearest, residents, is_live=True)
            except LiveDirectoryError as error:
                warning = str(error)
        stored = self._stored(category, point)
        return CompetitorsAround(len(stored), stored, residents, is_live=False, warning=warning)

    def _stored(self, category: Category, point: Point) -> tuple[Competitor, ...]:
        return tuple(
            Competitor(place.name, place.point, round(distance), self._city.profile_of(place))
            for distance, place in self._city.places_nearby(category, point, WALKING_RADIUS_M)
        )
