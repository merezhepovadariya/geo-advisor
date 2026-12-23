"""Live search in 2GIS.

The API rules forbid storing or caching the data, so every answer is shown once and forgotten.
Requests are made only when a user selects a point: https://law.2gis.kz/api-rules
"""

import json
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

from geo_advisor.application.ports import LiveDirectoryError
from geo_advisor.domain.competitors import Competitor, CompetitorProfile
from geo_advisor.domain.geometry import Point
from geo_advisor.domain.models import Category

URL = "https://catalog.api.2gis.com/3.0/items"
PAGE_SIZE = 10
"""The most a demo key allows."""
NOT_FOUND = 404

RUBRICS = {
    Category.PHARMACY: "207",
    Category.COFFEE: "162",
    Category.CAFE: "161,112658",  # cafes and patisseries
    Category.SUPERMARKET: "350",
    Category.CONVENIENCE: "373",
    Category.DENTIST: "222",
    Category.HAIRDRESSER: "305",
}


class TwoGisDirectory:
    def __init__(self, api_key: str) -> None:
        self._api_key = api_key

    def search(
        self, category: Category, center: Point, radius_m: int
    ) -> tuple[int, tuple[Competitor, ...]]:
        query = {
            "rubric_id": RUBRICS[category],
            "point": f"{center.lon},{center.lat}",
            "radius": radius_m,
            "sort": "distance",
            "type": "branch",
            "page_size": PAGE_SIZE,
            "fields": "items.point,items.reviews,items.org",
            "key": self._api_key,
        }
        return parse_answer(fetch(f"{URL}?{urllib.parse.urlencode(query)}"), center)


def fetch(url: str) -> dict[str, Any]:
    # Errors are raised "from None" because the original ones may contain the URL with the key.
    try:
        with urllib.request.urlopen(url, timeout=10) as response:
            answer: dict[str, Any] = json.load(response)
            return answer
    except (OSError, ValueError):
        raise LiveDirectoryError("2ГИС не отвечает") from None


def parse_answer(answer: dict[str, Any], center: Point) -> tuple[int, tuple[Competitor, ...]]:
    # 2GIS replies with HTTP 200 and keeps the real status inside.
    code = answer["meta"]["code"]
    if code == NOT_FOUND:
        return 0, ()
    if code != 200:
        raise LiveDirectoryError(f"2ГИС отклонил запрос (код {code}): проверьте ключ и лимит")
    result = answer["result"]
    items = [item for item in result["items"] if "point" in item]
    return result["total"], tuple(to_competitor(item, center) for item in items)


def to_competitor(item: dict[str, Any], center: Point) -> Competitor:
    point = Point(item["point"]["lat"], item["point"]["lon"])
    reviews = item.get("reviews", {})
    rating = reviews.get("general_rating")
    ratings_count = reviews.get("general_review_count_with_stars", 0)
    return Competitor(
        name=item["name"],
        point=point,
        distance_m=round(center.distance_to(point)),
        profile=CompetitorProfile(
            branches=item.get("org", {}).get("branch_count"),
            has_website=False,
            rating=rating,
            ratings_count=ratings_count,
        ),
        address=item.get("address_name"),
    )
