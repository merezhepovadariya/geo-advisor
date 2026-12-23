import h3

from geo_advisor.domain.geometry import Point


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
