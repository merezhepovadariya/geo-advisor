import json

import pytest
from fastapi.testclient import TestClient

from geo_advisor.application.city_service import CityService
from geo_advisor.application.find_competitors import FindCompetitors
from geo_advisor.application.ports import AdvisorUnavailable
from geo_advisor.domain.geometry import Point
from geo_advisor.domain.models import Category, CityData, Place, PopulationCell
from geo_advisor.infrastructure.claude_advisor import build_tools
from geo_advisor.infrastructure.h3_grid import H3Grid
from geo_advisor.interface.api import create_app

POINT = Point(43.24, 76.91)


class FakeAdvisor:
    def answer(self, conversation, selected):
        if conversation[-1].text == "fail":
            raise AdvisorUnavailable("нет доступа")
        return f"{conversation[-1].text} @ {selected}"


@pytest.fixture
def city():
    cell = H3Grid().cell_of(POINT)
    return CityService(
        CityData(
            places=(Place("n1", Category.CAFE, "Кофе", POINT, "coffee_shop"),),
            population=(PopulationCell(cell, POINT, 1000),),
        )
    )


@pytest.fixture
def client(city):
    return TestClient(create_app(city, FindCompetitors(city, None), H3Grid(), FakeAdvisor()))


def test_page_and_heatmap(client):
    assert "leaflet" in client.get("/").text
    (feature,) = client.get("/api/heatmap/cafe").json()["features"]
    ring = feature["geometry"]["coordinates"][0]
    assert ring[0] == ring[-1] and len(ring) == 7
    assert feature["properties"]["residents_per_outlet"] == 500


def test_competitors_around_a_point(client):
    where = {"lat": POINT.lat, "lon": POINT.lon}
    answer = client.get("/api/competitors/cafe", params=where).json()
    (found,) = answer["nearest"]
    assert (answer["total"], answer["is_live"]) == (1, False)
    assert (found["name"], found["branches"], found["strength"]) == ("Кофе", 1, "weak")
    assert client.get("/api/competitors/pharmacy", params=where).json()["total"] == 0


def test_unknown_category_is_rejected(client):
    assert client.get("/api/heatmap/casino").status_code == 422


def test_chat(client):
    def ask(text):
        return client.post("/api/chat", json={"conversation": [{"role": "user", "text": text}]})

    assert ask("привет").json()["answer"] == "привет @ None"
    failed = ask("fail")
    assert (failed.status_code, failed.json()["detail"]) == (503, "нет доступа")


def test_advisor_tools_accept_input_from_the_model(city):
    find_places, analyze_location, find_gaps = build_tools(city)
    where = {"category": "cafe", "lat": POINT.lat, "lon": POINT.lon}
    assert json.loads(find_places.call(where))["nearest"][0]["name"] == "Кофе"
    assert json.loads(analyze_location.call(where))["competitors"] == 1
    (gap,) = json.loads(find_gaps.call({"category": "pharmacy"}))
    assert gap["is_well_mapped"]
