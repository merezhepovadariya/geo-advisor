import pytest

from geo_advisor.domain.geometry import Point
from geo_advisor.domain.models import (
    Category,
    CityData,
    Ground,
    GroundKind,
    Landmark,
    Place,
    PopulationCell,
)
from geo_advisor.infrastructure.h3_grid import H3Grid
from geo_advisor.infrastructure.osm_source import (
    category_of,
    footprint_m2,
    ground_kind_of,
    join_rings,
    living_area_m2,
)
from geo_advisor.infrastructure.sqlite_repository import SqliteCityRepository


def square(side_m: float) -> list[Point]:
    lat, lon = side_m / 111_195, side_m / 81_000  # metres per degree at Almaty's latitude
    return [
        Point(43.24 + y, 76.91 + x) for y, x in ((0, 0), (0, lon), (lat, lon), (lat, 0), (0, 0))
    ]


def test_footprint_of_a_square():
    assert footprint_m2(square(10)) == pytest.approx(100, rel=0.01)


@pytest.mark.parametrize(
    ("tags", "side_m", "expected"),
    [
        ({"building": "apartments", "building:levels": "9"}, 20, 3600),
        ({"building": "apartments"}, 20, 2000),
        ({"building": "yes"}, 10, 100),
        ({"building": "yes"}, 4, 0),
        ({"building": "yes"}, 50, 0),
        ({"building": "yes", "building:levels": "9"}, 30, 8100),
        ({"building": "yes", "shop": "mall"}, 10, 0),
        ({"building": "school"}, 10, 0),
        ({"amenity": "pharmacy"}, 10, 0),
    ],
)
def test_living_area(tags, side_m, expected):
    assert living_area_m2(tags, square(side_m)) == pytest.approx(expected, rel=0.01)


def test_only_closed_outlines_are_areas():
    assert Ground(GroundKind.SCHOOL, None, square(100)).is_area
    assert not Ground(GroundKind.SCHOOL, None, square(100)[:1]).is_area


def test_covered_share_counts_overlapping_areas_once():
    grid = H3Grid()
    cell = grid.cell_of(Point(43.24, 76.91))
    whole_cell = grid.boundary_of(cell)
    share = grid.covered_share([whole_cell, whole_cell])[cell]
    assert share == pytest.approx(1, abs=0.15)
    assert grid.covered_share([]) == {}


def test_osm_tags_are_recognised():
    assert category_of({"amenity": "cafe"}) is Category.CAFE
    assert category_of({"amenity": "cafe", "name": "Шашлычный дворик"}) is Category.CAFE
    assert category_of({"amenity": "cafe", "cuisine": "coffee_shop"}) is Category.COFFEE
    assert category_of({"amenity": "cafe", "name": "Zebra Coffee"}) is Category.COFFEE
    assert category_of({"shop": "supermarket"}) is Category.SUPERMARKET
    assert category_of({"amenity": "bank"}) is None
    assert category_of({"shop": "chemist", "name": "АПТЕКАПЛЮС"}) is Category.PHARMACY
    assert category_of({"shop": "chemist", "name": "Хозяюшка"}) is None
    assert ground_kind_of({"leisure": "park"}) is GroundKind.PARK
    assert ground_kind_of({"office": "coworking"}) is GroundKind.COWORKING
    assert ground_kind_of({"building": "yes", "name": "БЦ Лотос"}) is GroundKind.OFFICE
    assert ground_kind_of({"amenity": "cafe", "name": "Кафе в БЦ"}) is None


def test_repository_returns_what_was_saved(tmp_path):
    repository = SqliteCityRepository(tmp_path / "city.sqlite")
    point = Point(43.24, 76.91)
    city = CityData(
        places=(
            Place(
                "n1",
                Category.CAFE,
                "Кофе",
                point,
                "coffee_shop",
                "08:00-22:00",
                "Бренд",
                "https://example.com",
            ),
        ),
        population=(PopulationCell("cell", point, 12.5, {GroundKind.PARK: 0.25}),),
        landmarks=(Landmark(GroundKind.PARK, "Парк", point),),
    )
    repository.save(city)
    repository.save(city)  # a second import replaces the first
    assert repository.load() == city


def test_boundary_pieces_join_in_any_order_and_direction():
    (ring,) = join_rings([[1, 2, 3], [5, 4, 3], [5, 6, 1]])
    assert ring[0] == ring[-1]
    assert sorted(ring[1:]) == [1, 2, 3, 4, 5, 6]


def test_open_boundary_is_an_error():
    with pytest.raises(ValueError, match="not closed"):
        join_rings([[1, 2], [2, 3]])
