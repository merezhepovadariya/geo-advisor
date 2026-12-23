import pytest

from geo_advisor.domain.competitors import CompetitorProfile, CompetitorProfiles, Strength
from geo_advisor.domain.geometry import Point
from geo_advisor.domain.models import Category, Place

POINT = Point(43.24, 76.91)


def place(name, category=Category.PHARMACY, **details):
    return Place("id", category, name, POINT, **details)


@pytest.mark.parametrize(
    ("branches", "has_website", "expected"),
    [
        (5, False, Strength.STRONG),
        (2, True, Strength.STRONG),
        (2, False, Strength.MEDIUM),
        (1, True, Strength.MEDIUM),
        (1, False, Strength.WEAK),
        (None, True, Strength.UNKNOWN),
    ],
)
def test_strength(branches, has_website, expected):
    assert CompetitorProfile(branches, has_website).strength is expected


def test_spelling_variants_are_one_chain():
    chain = [place("Рауза-Аде"), place("РАУЗА  аде"), place("Рауза"), place("X", brand="Рауза")]
    assert CompetitorProfiles(chain).of(chain[0]).branches == 4


def test_generic_and_missing_names_say_nothing_about_the_owner():
    places = [place("Аптека"), place("Аптека"), place(None)]
    profiles = CompetitorProfiles(places)
    assert [profiles.of(p).branches for p in places] == [None, None, None]


def test_same_name_in_another_business_is_another_company():
    dentist, pharmacy = place("Рахат", Category.DENTIST), place("Рахат")
    assert CompetitorProfiles([dentist, pharmacy]).of(dentist).branches == 1


def test_grocery_chain_counts_both_formats():
    big, small = place("Magnum", Category.SUPERMARKET), place("Magnum", Category.CONVENIENCE)
    assert CompetitorProfiles([big, small]).of(small).branches == 2


def test_locally_known_business_is_strong_with_a_single_outlet():
    famous = place("АПТЕКАПЛЮС")
    assert CompetitorProfiles([famous]).of(famous).strength is Strength.STRONG
