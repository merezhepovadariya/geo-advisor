"""Coordinates, distances and a small spatial index."""

from collections import defaultdict
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from math import asin, ceil, cos, floor, radians, sin, sqrt

EARTH_RADIUS_M = 6_371_000
METERS_PER_DEGREE = 111_195


@dataclass(frozen=True, slots=True)
class Point:
    lat: float
    lon: float

    def distance_to(self, other: "Point") -> float:
        """Straight-line (great-circle) distance in metres."""
        lat1, lat2 = radians(self.lat), radians(other.lat)
        half_dlat = (lat2 - lat1) / 2
        half_dlon = radians(other.lon - self.lon) / 2
        a = sin(half_dlat) ** 2 + cos(lat1) * cos(lat2) * sin(half_dlon) ** 2
        return 2 * EARTH_RADIUS_M * asin(sqrt(a))


def points_along(outline: list[Point], step_m: float = 50) -> list[Point]:
    """Points on the outline no further than step_m apart, so distance to its edge is accurate."""
    points = outline[:1]
    for start, end in zip(outline, outline[1:], strict=False):
        parts = ceil(start.distance_to(end) / step_m)
        for i in range(1, parts + 1):
            lat = start.lat + (end.lat - start.lat) * i / parts
            lon = start.lon + (end.lon - start.lon) * i / parts
            points.append(Point(lat, lon))
    return points


class SpatialIndex[T]:
    """Groups items into square buckets so a radius search checks only nearby ones."""

    BUCKET_DEGREES = 0.01

    def __init__(self, items: Iterable[T], position: Callable[[T], Point]) -> None:
        self._position = position
        self._buckets: dict[tuple[int, int], list[T]] = defaultdict(list)
        for item in items:
            self._buckets[self._bucket(position(item))].append(item)

    def within(self, center: Point, radius_m: float) -> list[tuple[float, T]]:
        """Items inside the radius as (distance, item), nearest first."""
        row, column = self._bucket(center)
        bucket_m = self.BUCKET_DEGREES * METERS_PER_DEGREE
        rows = ceil(radius_m / bucket_m)
        columns = ceil(radius_m / (bucket_m * cos(radians(center.lat)))) + 1
        found = [
            (distance, item)
            for r in range(row - rows, row + rows + 1)
            for c in range(column - columns, column + columns + 1)
            for item in self._buckets.get((r, c), ())
            if (distance := center.distance_to(self._position(item))) <= radius_m
        ]
        return sorted(found, key=lambda pair: pair[0])

    def _bucket(self, point: Point) -> tuple[int, int]:
        return floor(point.lat / self.BUCKET_DEGREES), floor(point.lon / self.BUCKET_DEGREES)
