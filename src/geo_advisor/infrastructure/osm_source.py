"""Reads places and residential buildings of one city from an OpenStreetMap extract."""

import re
from collections.abc import Iterator, Mapping
from math import cos, radians
from pathlib import Path

import h3
import osmium
from osmium.filter import IdFilter, KeyFilter

from geo_advisor.application.ports import RawCity
from geo_advisor.domain.geometry import METERS_PER_DEGREE, Point
from geo_advisor.domain.models import Category, Ground, GroundKind, Place, ResidentialBuilding
from geo_advisor.infrastructure.download import download_once
from geo_advisor.infrastructure.h3_grid import tile_at, tiles_inside

CATEGORY_BY_TAG = {
    ("amenity", "pharmacy"): Category.PHARMACY,
    ("amenity", "cafe"): Category.CAFE,
    ("amenity", "dentist"): Category.DENTIST,
    ("shop", "supermarket"): Category.SUPERMARKET,
    ("shop", "convenience"): Category.CONVENIENCE,
    ("shop", "hairdresser"): Category.HAIRDRESSER,
}

COFFEE_NAME = re.compile(
    "cof+e|kofe|кофе|espresso|эспрессо|starbucks|drinkit|дринкит|barista|бариста|roaster",
    re.IGNORECASE,
)
PHARMACY_NAME = re.compile("аптека|дәріхана|apteka|pharm", re.IGNORECASE)

OFFICE_NAME = re.compile(r"бизнес.?центр|бизнес орталы|business.?cent|\bБЦ\b", re.IGNORECASE)

GROUND_BY_TAG = {
    ("amenity", "hospital"): GroundKind.HOSPITAL,
    ("amenity", "clinic"): GroundKind.CLINIC,
    ("amenity", "school"): GroundKind.SCHOOL,
    ("amenity", "kindergarten"): GroundKind.SCHOOL,
    ("amenity", "university"): GroundKind.UNIVERSITY,
    ("amenity", "college"): GroundKind.UNIVERSITY,
    ("amenity", "coworking_space"): GroundKind.COWORKING,
    ("office", "coworking"): GroundKind.COWORKING,
    ("building", "office"): GroundKind.OFFICE,
    ("amenity", "prison"): GroundKind.RESTRICTED,
    ("leisure", "park"): GroundKind.PARK,
    ("leisure", "nature_reserve"): GroundKind.RESTRICTED,
    ("landuse", "cemetery"): GroundKind.RESTRICTED,
    ("landuse", "military"): GroundKind.RESTRICTED,
}

WEBSITE_KEYS = ("website", "contact:website", "contact:instagram")

DEFAULT_FLOORS = {"apartments": 5, "residential": 2, "house": 1, "detached": 1}
NON_RESIDENTIAL_KEYS = ("amenity", "shop", "office", "tourism", "leisure", "man_made", "industrial")
HOUSE_FOOTPRINT_M2 = (40, 400)
"""An untyped building of this size is assumed to be a private house, not a shed or a mall."""
APARTMENT_FLOORS = 4
"""An untyped building with at least this many floors is assumed to be an apartment block."""

BOUNDARY_RESOLUTION = 10
"""H3 cells of about 65 m approximate the city boundary, which makes the check instant."""


class OsmFileSource:
    def __init__(self, url: str, file: Path, city_relation_id: int) -> None:
        self._url = url
        self._file = file
        self._city_relation_id = city_relation_id

    def load(self) -> RawCity:
        download_once(self._url, self._file)
        places: list[Place] = []
        homes: list[ResidentialBuilding] = []
        assumed_homes: list[ResidentialBuilding] = []
        grounds: list[Ground] = []
        for osm_id, tags, outline in self._city_objects():
            point = center(outline)
            if category := category_of(tags):
                places.append(
                    Place(
                        id=osm_id,
                        category=category,
                        name=tags.get("name"),
                        point=point,
                        cuisine=tags.get("cuisine"),
                        opening_hours=tags.get("opening_hours"),
                        brand=tags.get("brand"),
                        website=next((tags[k] for k in WEBSITE_KEYS if k in tags), None),
                    )
                )
            if living_area := living_area_m2(tags, outline):
                buildings = assumed_homes if tags["building"] == "yes" else homes
                buildings.append(ResidentialBuilding(point, living_area))
            if kind := ground_kind_of(tags):
                grounds.append(Ground(kind, tags.get("name"), outline))

        # An untyped building in a school yard is part of the school, not somebody's home.
        ground_tiles = {tile for g in grounds if g.is_area for tile in tiles_inside(g.outline)}
        homes += [home for home in assumed_homes if tile_at(home.point) not in ground_tiles]
        return RawCity(tuple(places), tuple(homes), tuple(grounds))

    def _city_objects(self) -> Iterator[tuple[str, Mapping[str, str], list[Point]]]:
        """Tagged nodes and ways inside the city as (id, tags, outline)."""
        city = self._city_cells()
        entities = osmium.osm.NODE | osmium.osm.WAY
        objects = (
            osmium.FileProcessor(self._file, entities)
            .with_locations()
            .with_filter(KeyFilter("amenity", "shop", "building", "leisure", "landuse", "office"))
        )
        for obj in objects:
            # The file covers the whole country, so check one corner before reading the rest.
            if isinstance(obj, osmium.osm.Node):
                if cell_at(obj.location) in city:
                    yield f"n{obj.id}", dict(obj.tags), [Point(obj.lat, obj.lon)]
            elif isinstance(obj, osmium.osm.Way) and cell_at(obj.nodes[0].location) in city:
                outline = [Point(n.lat, n.lon) for n in obj.nodes if n.location.valid()]
                yield f"w{obj.id}", dict(obj.tags), outline

    def _city_cells(self) -> set[str]:
        boundary = IdFilter([self._city_relation_id])
        way_ids: list[int] = []
        for relation in osmium.FileProcessor(self._file, osmium.osm.RELATION).with_filter(boundary):
            if isinstance(relation, osmium.osm.Relation):
                way_ids = [m.ref for m in relation.members if m.type == "w" and m.role == "outer"]
        if not way_ids:
            raise ValueError(f"City boundary {self._city_relation_id} not found in {self._file}")

        ways: list[list[int]] = []
        for way in osmium.FileProcessor(self._file, osmium.osm.WAY).with_filter(IdFilter(way_ids)):
            if isinstance(way, osmium.osm.Way):
                ways.append([node.ref for node in way.nodes])

        corners: dict[int, tuple[float, float]] = {}
        node_ids = IdFilter({node for way in ways for node in way})
        for node in osmium.FileProcessor(self._file, osmium.osm.NODE).with_filter(node_ids):
            if isinstance(node, osmium.osm.Node):
                corners[node.id] = (node.lat, node.lon)

        cells: set[str] = set()
        for ring in join_rings(ways):
            polygon = h3.LatLngPoly([corners[node] for node in ring])
            cells.update(h3.h3shape_to_cells(polygon, BOUNDARY_RESOLUTION))
        return cells


def cell_at(location: osmium.osm.Location) -> str | None:
    if not location.valid():
        return None
    return str(h3.latlng_to_cell(location.lat, location.lon, BOUNDARY_RESOLUTION))


def join_rings(ways: list[list[int]]) -> list[list[int]]:
    """Joins boundary pieces, given as node ids in any order and direction, into closed rings."""
    pieces = [list(way) for way in ways]
    rings: list[list[int]] = []
    while pieces:
        ring = pieces.pop()
        while ring[0] != ring[-1]:
            following = next((p for p in pieces if ring[-1] in (p[0], p[-1])), None)
            if following is None:
                raise ValueError("The city boundary is not closed")
            pieces.remove(following)
            ring += following[1:] if following[0] == ring[-1] else following[-2::-1]
        rings.append(ring)
    return rings


def category_of(tags: Mapping[str, str]) -> Category | None:
    # shop=chemist means household goods, but some mappers use it for real pharmacies.
    if tags.get("shop") == "chemist" and PHARMACY_NAME.search(tags.get("name", "")):
        return Category.PHARMACY
    category = find_by_tag(CATEGORY_BY_TAG, tags)
    # OpenStreetMap has one tag for all cafes, so coffee houses are told by cuisine or name.
    if category is Category.CAFE:
        names = " ".join(tags.get(key, "") for key in ("name", "name:en", "name:ru", "brand"))
        if "coffee" in tags.get("cuisine", "") or COFFEE_NAME.search(names):
            return Category.COFFEE
    return category


def ground_kind_of(tags: Mapping[str, str]) -> GroundKind | None:
    if kind := find_by_tag(GROUND_BY_TAG, tags):
        return kind
    # Many business centres are drawn as plain buildings and only the name tells what they are.
    if "building" in tags and OFFICE_NAME.search(tags.get("name", "")):
        return GroundKind.OFFICE
    return None


def find_by_tag[T](mapping: Mapping[tuple[str, str], T], tags: Mapping[str, str]) -> T | None:
    return next((mapping[tag] for tag in mapping if tags.get(tag[0]) == tag[1]), None)


def living_area_m2(tags: Mapping[str, str], outline: list[Point]) -> float:
    """Footprint times floors, or 0 when nobody is assumed to live in the building."""
    kind = tags.get("building")
    if kind is None:
        return 0
    footprint = footprint_m2(outline)
    floors = parse_floors(tags.get("building:levels"))
    if kind in DEFAULT_FLOORS:
        return footprint * (floors or DEFAULT_FLOORS[kind])
    if kind != "yes" or any(key in tags for key in NON_RESIDENTIAL_KEYS):
        return 0
    smallest, largest = HOUSE_FOOTPRINT_M2
    if (floors or 1) >= APARTMENT_FLOORS or smallest <= footprint <= largest:
        return footprint * (floors or 1)
    return 0


def parse_floors(value: str | None) -> int | None:
    return int(value) if value and value.isdecimal() and 0 < int(value) <= 100 else None


def footprint_m2(outline: list[Point]) -> float:
    """Polygon area by the shoelace formula on a locally flat map."""
    if len(outline) < 4:
        return 0
    origin = outline[0]
    lon_scale = METERS_PER_DEGREE * cos(radians(origin.lat))
    xy = [
        ((p.lon - origin.lon) * lon_scale, (p.lat - origin.lat) * METERS_PER_DEGREE)
        for p in outline
    ]
    pairs = zip(xy, xy[1:] + xy[:1], strict=True)
    return abs(sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in pairs)) / 2


def center(outline: list[Point]) -> Point:
    """Middle of the bounding box: exact enough for a single building."""
    lats = [p.lat for p in outline]
    lons = [p.lon for p in outline]
    return Point((min(lats) + max(lats)) / 2, (min(lons) + max(lons)) / 2)
