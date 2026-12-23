"""How the surroundings help or prevent a particular kind of business."""

from collections.abc import Iterable

from geo_advisor.domain.models import Category, GroundKind, PopulationCell

ATTRACTION_RADIUS_M = 200

ATTRACTION: dict[Category, dict[GroundKind, float]] = {
    Category.PHARMACY: {GroundKind.HOSPITAL: 1.3, GroundKind.CLINIC: 1.3},
    Category.COFFEE: {
        GroundKind.UNIVERSITY: 1.5,
        GroundKind.PARK: 1.5,
        GroundKind.OFFICE: 1.5,
        GroundKind.COWORKING: 1.3,
    },
}
"""How many times more customers a landmark next door is assumed to bring.

Based on Almaty: how much more common the category is among places within 200 m of such landmarks
than among all other places. Coffee houses measured 2.4 near universities, 2.0 near parks and 1.7
near offices. Being common there is not the same as earning more, so factors are capped at 1.5.
There are only 10 coworkings, too few to be sure, so their factor is lower.

Checked and left out, no difference: shops near schools, ordinary cafes near any of these.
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
    Category.COFFEE: frozenset({GroundKind.PARK}),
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
