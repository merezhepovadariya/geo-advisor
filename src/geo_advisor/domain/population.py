"""Estimates where people live from the size of residential buildings."""

from collections import defaultdict
from collections.abc import Callable, Iterable, Mapping

from geo_advisor.domain.geometry import Point
from geo_advisor.domain.models import GroundKind, PopulationCell, ResidentialBuilding


def distribute_population(
    buildings: Iterable[ResidentialBuilding],
    total_residents: int,
    cell_of: Callable[[Point], str],
    center_of: Callable[[str], Point],
    ground_shares: Mapping[str, Mapping[GroundKind, float]],
) -> tuple[PopulationCell, ...]:
    """Splits the known city population between cells in proportion to living area."""
    area_by_cell: dict[str, float] = defaultdict(float)
    for building in buildings:
        area_by_cell[cell_of(building.point)] += building.living_area_m2

    total_area = sum(area_by_cell.values())
    if total_area == 0:
        return ()
    return tuple(
        PopulationCell(
            id=cell_id,
            center=center_of(cell_id),
            residents=total_residents * area / total_area,
            ground_shares=ground_shares.get(cell_id, {}),
        )
        for cell_id, area in area_by_cell.items()
    )
