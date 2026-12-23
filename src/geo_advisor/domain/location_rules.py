"""How the surroundings help or prevent a particular kind of business."""

from collections.abc import Iterable

from geo_advisor.domain.models import Category, GroundKind, PopulationCell

ATTRACTION_RADIUS_M = 200

ATTRACTION: dict[Category, dict[GroundKind, float]] = {
    Category.PHARMACY: {GroundKind.HOSPITAL: 1.3, GroundKind.CLINIC: 1.3},
    Category.CAFE: {
        GroundKind.PARK: 1.3,
        GroundKind.OFFICE: 1.3,
        GroundKind.COWORKING: 1.3,
        GroundKind.UNIVERSITY: 1.2,
    },
}
"""How many times more customers a landmark next door is assumed to bring.

Measured in Almaty: how much more common the category is among places within 200 m of such
landmarks than among all other places. Shops near schools were checked too: no difference.
Coworkings measured 1.4, but there are only 10 of them, so the factor is kept cautious.
"""

CLOSED_GROUNDS = frozenset(
    {
        GroundKind.HOSPITAL,
        GroundKind.SCHOOL,
        GroundKind.UNIVERSITY,
        GroundKind.PARK,
        GroundKind.RESTRICTED,
    }
)
"""A business cannot open on these grounds. Clinics and offices are ordinary street buildings."""

EXCEPTIONS: dict[Category, frozenset[GroundKind]] = {
    Category.CAFE: frozenset({GroundKind.PARK}),
}
"""Closed grounds where a category is welcome after all."""


def attraction(category: Category, nearby: Iterable[GroundKind]) -> float:
    """The strongest landmark counts; several of them do not multiply."""
    factors = ATTRACTION.get(category, {})
    return max((factors.get(kind, 1.0) for kind in nearby), default=1.0)


def can_open(category: Category, cell: PopulationCell) -> bool:
    """Whether at least half of the cell is available for this category."""
    closed = CLOSED_GROUNDS - EXCEPTIONS.get(category, frozenset())
    return sum(cell.ground_shares.get(kind, 0) for kind in closed) <= 0.5
