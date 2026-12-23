"""How strong is a competitor? Judged by its number of branches and its website."""

from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum

from geo_advisor.domain.chains import CHAINS, ChainInfo
from geo_advisor.domain.models import Category, Place

LARGE_CHAIN = 5
"""A chain with at least this many branches in the city is strong even without a known website."""

GENERIC_NAMES = frozenset(
    [
        "аптека",
        "дәріхана",
        "магазин",
        "продукты",
        "продуктовый",
        "минимаркет",
        "супермаркет",
        "кафе",
        "кофейня",
        "столовая",
        "стоматология",
        "парикмахерская",
    ]
) | {"продуктовый магазин", "салон красоты", "азық түлік"}
"""Signs that only say what the place is, so equal names do not mean the same owner."""

ALIASES = {
    "аптекаплюс": "аптека плюс",
    "дринкит": "drinkit",
    "рауза аде": "рауза",
    "со склада": "аптека со склада",
}

KNOWN_STRONG = frozenset({(Category.PHARMACY, "аптека плюс")})
"""Businesses that locals know as strong although the map shows few branches and no website."""


class Strength(StrEnum):
    STRONG = "strong"
    MEDIUM = "medium"
    WEAK = "weak"
    UNKNOWN = "unknown"
    """The map does not say whose place it is."""


@dataclass(frozen=True, slots=True)
class CompetitorProfile:
    branches: int | None
    """Places of the same business in the city: 1 is a single outlet, None is unknown."""
    has_website: bool
    known_as_strong: bool = False
    chain: ChainInfo | None = None
    """Delivery, assortment and prices, for the few chains that were researched."""

    @property
    def strength(self) -> Strength:
        if self.branches is None:
            return Strength.UNKNOWN
        if self.known_as_strong:
            return Strength.STRONG
        if self.branches >= LARGE_CHAIN or (self.branches > 1 and self.has_website):
            return Strength.STRONG
        if self.branches > 1 or self.has_website:
            return Strength.MEDIUM
        return Strength.WEAK


class CompetitorProfiles:
    def __init__(self, places: Iterable[Place]) -> None:
        self._branches = Counter(key for place in places if (key := business_key(place)))

    def of(self, place: Place) -> CompetitorProfile:
        key = business_key(place)
        return CompetitorProfile(
            branches=self._branches[key] if key else None,
            has_website=place.website is not None,
            known_as_strong=key in KNOWN_STRONG,
            chain=CHAINS.get(key) if key else None,
        )


def business_key(place: Place) -> tuple[Category, str] | None:
    """The same key means the same business. None when the name is missing or generic."""
    name = " ".join((place.brand or place.name or "").casefold().replace("-", " ").split())
    if not name or name in GENERIC_NAMES:
        return None
    # Grocery chains run both formats under one name.
    is_grocery = place.category in (Category.SUPERMARKET, Category.CONVENIENCE)
    return Category.SUPERMARKET if is_grocery else place.category, ALIASES.get(name, name)
