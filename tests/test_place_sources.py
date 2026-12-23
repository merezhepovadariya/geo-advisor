import json

from geo_advisor.domain.geometry import Point
from geo_advisor.domain.merging import merge_places
from geo_advisor.domain.models import Category, Place
from geo_advisor.infrastructure.known_places_source import KnownPlacesSource
from geo_advisor.infrastructure.store_list_source import parse_stores


def pharmacy(id_, name, meters=0):
    return Place(id_, Category.PHARMACY, name, Point(43.24 + meters / 111_195, 76.91))


def test_official_outlet_replaces_its_duplicates_only():
    base = [
        pharmacy("same chain", "Со склада", 100),
        pharmacy("same chain, other outlet", "Со склада", 300),
        pharmacy("nameless, same door", None, 20),
        pharmacy("nameless, next house", None, 80),
        pharmacy("rival next door", "Рауза", 10),
        Place("cafe", Category.CAFE, None, Point(43.24, 76.91)),
    ]
    merged = merge_places(base, [pharmacy("official", "Аптека со склада")])
    assert [p.id for p in merged] == [
        "same chain, other outlet",
        "nameless, next house",
        "rival next door",
        "cafe",
        "official",
    ]


def test_stores_are_read_from_schema_org_markup():
    store = {
        "@type": "Pharmacy",
        "name": "Аптека со склада",
        "url": "https://example.com/1",
        "geo": {"latitude": 43.27, "longitude": "76.93"},
    }
    markup = {"@type": "CollectionPage", "mainEntity": {"itemListElement": [{"item": store}]}}
    page = f'<script type="application/ld+json">{json.dumps(markup)}</script>'
    (place,) = parse_stores(page)
    assert (place.name, place.point) == ("Аптека со склада", Point(43.27, 76.93))
    assert parse_stores("<html></html>") == ()


def test_known_places_file_is_valid():
    places = KnownPlacesSource().load()
    assert "Рауза" in {p.name for p in places}
    assert all(43 < p.point.lat < 43.5 and 76.7 < p.point.lon < 77.2 for p in places)
    assert len({p.id for p in places}) == len(places)
