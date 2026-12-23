import pytest

from geo_advisor.application.city_service import CityService
from geo_advisor.domain.gap_analysis import GapAnalysis, best_locations
from geo_advisor.domain.geometry import Point, SpatialIndex, points_along
from geo_advisor.domain.location_rules import can_open
from geo_advisor.domain.models import (
    Category,
    CityData,
    GroundKind,
    Landmark,
    Place,
    PopulationCell,
    ResidentialBuilding,
)
from geo_advisor.domain.population import distribute_population

CENTER = Point(43.24, 76.91)


def north(meters: float) -> Point:
    return Point(CENTER.lat + meters / 111_195, CENTER.lon)


def pharmacy(meters: float) -> Place:
    return Place(f"p{meters}", Category.PHARMACY, None, north(meters))


def test_distance_is_in_metres():
    assert CENTER.distance_to(north(500)) == pytest.approx(500, abs=1)


def test_index_agrees_with_checking_every_point():
    points = [Point(43.2 + i * 0.0031, 76.85 + j * 0.0043) for i in range(25) for j in range(25)]
    index = SpatialIndex(points, lambda p: p)
    for radius in (300, 1200, 2500):
        expected = {p for p in points if CENTER.distance_to(p) <= radius}
        assert {p for _, p in index.within(CENTER, radius)} == expected


def test_report_counts_only_what_is_within_walking_distance():
    city = CityData(
        places=(
            pharmacy(300),
            pharmacy(600),
            pharmacy(900),
            Place("cafe", Category.CAFE, None, CENTER),
        ),
        population=(PopulationCell("a", CENTER, 3000), PopulationCell("b", north(5000), 9000)),
    )
    report = GapAnalysis(city).report(Category.PHARMACY, CENTER)
    assert (report.residents, report.competitors) == (3000, 2)
    assert report.nearest_competitor_m == 300
    assert report.residents_per_outlet == 1000


def test_empty_houses_do_not_make_a_gap():
    """No pharmacies matters only where people live."""
    city = CityData(
        places=(pharmacy(0),),
        population=(
            PopulationCell("crowded", CENTER, 5000),
            PopulationCell("empty", north(5000), 10),
        ),
    )
    best = best_locations(GapAnalysis(city).report_all(Category.PHARMACY).values(), limit=1)
    assert best[0].point == CENTER


def test_poorly_mapped_area_is_not_recommended():
    """Many residents and nothing at all on the map means missing data, not a gap."""
    far = north(5000)
    cafes = tuple(Place(f"c{i}", Category.CAFE, None, CENTER) for i in range(5))
    city = CityData(
        cafes, (PopulationCell("mapped", CENTER, 5000), PopulationCell("blank", far, 40000))
    )
    gaps = CityService(city).find_gaps(Category.PHARMACY, limit=5)
    assert [gap.point for gap in gaps] == [CENTER]


def test_school_yard_is_not_recommended():
    school = PopulationCell("school", CENTER, 900, {GroundKind.SCHOOL: 0.8})
    street = PopulationCell("street", north(5000), 500)
    places = tuple(Place(f"c{m}", Category.CAFE, None, north(m)) for m in (0, 5000))
    gaps = CityService(CityData(places, (school, street))).find_gaps(Category.PHARMACY, limit=5)
    assert [gap.point for gap in gaps] == [street.center]


def test_office_building_does_not_block_a_business():
    assert can_open(Category.CAFE, PopulationCell("a", CENTER, 100, {GroundKind.OFFICE: 0.9}))


def test_cafe_may_open_in_a_park_but_a_supermarket_may_not():
    park = PopulationCell("park", CENTER, 100, {GroundKind.PARK: 0.9})
    assert can_open(Category.CAFE, park)
    assert can_open(Category.COFFEE, park)
    assert not can_open(Category.SUPERMARKET, park)


@pytest.mark.parametrize(
    ("category", "kind", "distance_m", "expected"),
    [
        (Category.PHARMACY, GroundKind.HOSPITAL, 150, 1300),
        (Category.PHARMACY, GroundKind.HOSPITAL, 250, 1000),
        (Category.PHARMACY, GroundKind.PARK, 150, 1000),
        (Category.COFFEE, GroundKind.PARK, 150, 1500),
        (Category.CAFE, GroundKind.PARK, 150, 1000),
        (Category.COFFEE, GroundKind.OFFICE, 150, 1500),
        (Category.SUPERMARKET, GroundKind.PARK, 150, 1000),
    ],
)
def test_landmark_next_door_raises_the_score(category, kind, distance_m, expected):
    city = CityData(
        places=(),
        population=(PopulationCell("a", CENTER, 1000),),
        landmarks=(Landmark(kind, None, north(distance_m)),),
    )
    assert GapAnalysis(city).report(category, CENTER).score == expected


def test_several_landmarks_do_not_multiply():
    landmarks = tuple(
        Landmark(kind, kind, CENTER) for kind in (GroundKind.PARK, GroundKind.COWORKING)
    )
    city = CityData((), (PopulationCell("a", CENTER, 1000),), landmarks)
    report = GapAnalysis(city).report(Category.COFFEE, CENTER)
    assert (report.score, len(report.attractions)) == (1500, 2)


def test_long_edges_get_intermediate_points():
    points = points_along([CENTER, north(120), north(120)])
    assert len(points) == 4
    assert points_along([CENTER]) == [CENTER]


def test_best_locations_do_not_overlap():
    cells = tuple(PopulationCell(str(m), north(m), 1000 + m) for m in (0, 200, 400, 2000))
    reports = GapAnalysis(CityData((), cells)).report_all(Category.PHARMACY).values()
    chosen = best_locations(reports, limit=10)
    assert len(chosen) == 2
    assert chosen[0].point.distance_to(chosen[1].point) >= 800


def test_population_is_split_by_living_area():
    buildings = [ResidentialBuilding(CENTER, 300), ResidentialBuilding(north(5000), 100)]
    cells = distribute_population(
        buildings,
        total_residents=1000,
        cell_of=lambda p: "near" if p == CENTER else "far",
        center_of=lambda _: CENTER,
        ground_shares={"far": {GroundKind.SCHOOL: 0.7}},
    )
    assert {c.id: c.residents for c in cells} == {"near": 750, "far": 250}
    assert {c.id: c.ground_shares for c in cells} == {"near": {}, "far": {"school": 0.7}}
