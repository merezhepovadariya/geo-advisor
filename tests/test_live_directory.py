import urllib.error
from urllib.parse import parse_qs, urlsplit

import pytest

from geo_advisor.application.city_service import CityService
from geo_advisor.application.find_competitors import FindCompetitors
from geo_advisor.application.ports import LiveDirectoryError
from geo_advisor.config import read_secret
from geo_advisor.domain.competitors import Strength
from geo_advisor.domain.geometry import Point
from geo_advisor.domain.models import Category, CityData, Place, PopulationCell
from geo_advisor.infrastructure import twogis_directory
from geo_advisor.infrastructure.twogis_directory import RUBRICS, TwoGisDirectory, parse_answer

POINT = Point(43.24, 76.91)
CITY = CityService(
    CityData(
        places=(Place("n1", Category.PHARMACY, "Старая", POINT),),
        population=(PopulationCell("a", POINT, 1000),),
    )
)


def item(name, branches=1, rating=4.0, count=10):
    return {
        "name": name,
        "address_name": "Абая, 1",
        "point": {"lat": POINT.lat, "lon": POINT.lon},
        "org": {"branch_count": branches},
        "reviews": {"general_rating": rating, "general_review_count_with_stars": count},
    }


def reply_with(monkeypatch, answers):
    """Makes 2GIS answer by rubric; returns the directory under test."""

    def fake_fetch(url):
        rubrics = parse_qs(urlsplit(url).query)["rubric_id"][0]
        return answers[rubrics]

    monkeypatch.setattr(twogis_directory, "fetch", fake_fetch)
    return TwoGisDirectory("key")


def found(total, *items):
    return {"meta": {"code": 200}, "result": {"total": total, "items": list(items)}}


def test_answer_is_parsed_and_rated(monkeypatch):
    items = [item("Сеть", branches=30), item("Любимая", rating=4.9, count=700), item("Тихая")]
    directory = reply_with(monkeypatch, {"207": found(22, *items)})
    total, nearest = directory.search(Category.PHARMACY, POINT, 800)
    assert total == 22
    assert [c.profile.strength for c in nearest] == [
        Strength.STRONG,
        Strength.STRONG,
        Strength.WEAK,
    ]
    assert (nearest[0].address, nearest[0].distance_m) == ("Абая, 1", 0)


def test_coffee_houses_are_not_counted_as_cafes(monkeypatch):
    coffee = item("Red Barista") | {"rubrics": [{"short_id": 162}, {"short_id": 112658}]}
    grill = item("Шашлычная") | {"rubrics": [{"short_id": 161}]}
    answers = {"161,112658,162": found(93, coffee, grill), "162": found(48, coffee)}
    total, nearest = reply_with(monkeypatch, answers).search(Category.CAFE, POINT, 800)
    assert (total, [c.name for c in nearest]) == (45, ["Шашлычная"])


def test_nothing_found_is_not_an_error():
    assert parse_answer({"meta": {"code": 404}}) == (0, [])


def test_every_category_can_be_searched():
    assert set(RUBRICS) == set(Category)


def test_total_from_the_directory_drives_the_estimate():
    class Directory:
        def search(self, category, center, radius_m):
            return 9, ()

    found = FindCompetitors(CITY, Directory()).around(Category.PHARMACY, POINT)
    assert (found.is_live, found.residents_per_outlet) == (True, 100)


def test_stored_map_is_used_when_the_directory_fails():
    class Broken:
        def search(self, category, center, radius_m):
            raise LiveDirectoryError("2ГИС не отвечает")

    found = FindCompetitors(CITY, Broken()).around(Category.PHARMACY, POINT)
    assert (found.is_live, found.total, found.warning) == (False, 1, "2ГИС не отвечает")


def test_key_never_leaks_into_errors(monkeypatch):
    def fail(url, timeout):
        raise urllib.error.URLError(f"cannot open {url}")

    monkeypatch.setattr(twogis_directory.urllib.request, "urlopen", fail)
    with pytest.raises(LiveDirectoryError) as caught:
        TwoGisDirectory("secret-key").search(Category.CAFE, POINT, 800)
    assert "secret-key" not in str(caught.value)
    assert caught.value.__suppress_context__


def test_secret_is_read_from_env_file(tmp_path, monkeypatch):
    monkeypatch.delenv("TWOGIS_API_KEY", raising=False)
    file = tmp_path / ".env"
    assert read_secret("TWOGIS_API_KEY", file) is None
    file.write_text("OTHER=1\nTWOGIS_API_KEY=abc\n", encoding="utf-8")
    assert read_secret("TWOGIS_API_KEY", file) == "abc"
