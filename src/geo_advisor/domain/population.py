"""Estimates where people live from the size of residential buildings."""

from collections import defaultdict
from collections.abc import Callable, Iterable

from geo_advisor.domain.geometry import Point
from geo_advisor.domain.models import PopulationCell, ResidentialBuilding


def distribute_population(
    buildings: Iterable[ResidentialBuilding],
    total_residents: int,
    cell_of: Callable[[Point], str],
    center_of: Callable[[str], Point],
) -> tuple[PopulationCell, ...]:
    """Splits the known city population between cells in proportion to living area."""
    area_by_cell: dict[str, float] = defaultdict(float)
    for building in buildings:
        area_by_cell[cell_of(building.point)] += building.living_area_m2

    total_area = sum(area_by_cell.values())
    if total_area == 0:
        return ()
    return tuple(
        PopulationCell(cell_id, center_of(cell_id), total_residents * area / total_area)
        for cell_id, area in area_by_cell.items()
    )
