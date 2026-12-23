from collections import Counter
from collections.abc import Iterable

import h3

from geo_advisor.domain.geometry import Point

TILE_RESOLUTION = 11
"""Tiles of about 0.2 ha, small enough to follow the outline of a school yard."""


def tile_at(point: Point) -> str:
    return str(h3.latlng_to_cell(point.lat, point.lon, TILE_RESOLUTION))


def tiles_inside(outline: list[Point]) -> set[str]:
    polygon = h3.LatLngPoly([(p.lat, p.lon) for p in outline])
    return set(h3.h3shape_to_cells(polygon, TILE_RESOLUTION))


class H3Grid:
    """Uber's H3 hexagons. Resolution 9 is roughly a city block (about 0.1 km²)."""

    def __init__(self, resolution: int = 9) -> None:
        self._resolution = resolution

    def cell_of(self, point: Point) -> str:
        return str(h3.latlng_to_cell(point.lat, point.lon, self._resolution))

    def center_of(self, cell_id: str) -> Point:
        return Point(*h3.cell_to_latlng(cell_id))

    def boundary_of(self, cell_id: str) -> list[Point]:
        return [Point(lat, lon) for lat, lon in h3.cell_to_boundary(cell_id)]

    def covered_share(self, areas: Iterable[list[Point]]) -> dict[str, float]:
        tiles = {tile for area in areas for tile in tiles_inside(area)}  # areas may overlap
        covered = Counter(h3.cell_to_parent(tile, self._resolution) for tile in tiles)
        return {
            cell: count / h3.cell_to_children_size(cell, TILE_RESOLUTION)
            for cell, count in covered.items()
        }
