"""How strong is a competitor? Judged by its number of branches and its website."""

from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum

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

ALIASES = {"дринкит": "drinkit", "рауза аде": "рауза", "со склада": "аптека со склада"}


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

    @property
    def strength(self) -> Strength:
        if self.branches is None:
            return Strength.UNKNOWN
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
        )


def business_key(place: Place) -> tuple[Category, str] | None:
    """The same key means the same business. None when the name is missing or generic."""
    name = " ".join((place.brand or place.name or "").casefold().replace("-", " ").split())
    if not name or name in GENERIC_NAMES:
        return None
    # Grocery chains run both formats under one name.
    is_grocery = place.category in (Category.SUPERMARKET, Category.CONVENIENCE)
    return Category.SUPERMARKET if is_grocery else place.category, ALIASES.get(name, name)
