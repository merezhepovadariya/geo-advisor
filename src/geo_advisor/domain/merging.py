"""Joins places from several sources without counting one outlet twice."""

from collections.abc import Iterable

from geo_advisor.domain.competitors import business_key
from geo_advisor.domain.geometry import SpatialIndex
from geo_advisor.domain.models import Place

SAME_BUSINESS_M = 150
"""Two sources may put one outlet on different sides of a building."""
UNNAMED_M = 40
"""A nameless place of the same category this close is assumed to be the same outlet."""


def merge_places(base: Iterable[Place], better: Iterable[Place]) -> tuple[Place, ...]:
    """Adds better-known places to the base, replacing their duplicates."""
    better = tuple(better)
    index = SpatialIndex(better, lambda place: place.point)
    kept = [place for place in base if not _is_duplicate(place, index)]
    return (*kept, *better)


def _is_duplicate(place: Place, better: SpatialIndex[Place]) -> bool:
    key = business_key(place)
    return any(
        business_key(other) == key
        if key
        else other.category is place.category and distance <= UNNAMED_M
        for distance, other in better.within(place.point, SAME_BUSINESS_M)
    )
