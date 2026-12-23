import json
import sqlite3
from contextlib import closing
from pathlib import Path

from geo_advisor.domain.geometry import Point
from geo_advisor.domain.models import (
    Category,
    CityData,
    GroundKind,
    Landmark,
    Place,
    PopulationCell,
)

SCHEMA = """
DROP TABLE IF EXISTS places;
DROP TABLE IF EXISTS population;
DROP TABLE IF EXISTS landmarks;
CREATE TABLE places (
    id TEXT PRIMARY KEY, category TEXT NOT NULL, name TEXT,
    lat REAL NOT NULL, lon REAL NOT NULL, cuisine TEXT, opening_hours TEXT,
    brand TEXT, website TEXT
);
CREATE TABLE population (
    id TEXT PRIMARY KEY, lat REAL NOT NULL, lon REAL NOT NULL, residents REAL NOT NULL,
    ground_shares TEXT NOT NULL
);
CREATE TABLE landmarks (kind TEXT NOT NULL, name TEXT, lat REAL NOT NULL, lon REAL NOT NULL);
"""


class SqliteCityRepository:
    def __init__(self, path: Path) -> None:
        self._path = path

    def save(self, city: CityData) -> None:
        """Replaces the stored city with a new one."""
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self._path)) as db, db:
            db.executescript(SCHEMA)
            db.executemany(
                "INSERT INTO places VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                [
                    (
                        p.id,
                        p.category,
                        p.name,
                        p.point.lat,
                        p.point.lon,
                        p.cuisine,
                        p.opening_hours,
                        p.brand,
                        p.website,
                    )
                    for p in city.places
                ],
            )
            db.executemany(
                "INSERT INTO population VALUES (?, ?, ?, ?, ?)",
                [
                    (c.id, c.center.lat, c.center.lon, c.residents, json.dumps(c.ground_shares))
                    for c in city.population
                ],
            )
            db.executemany(
                "INSERT INTO landmarks VALUES (?, ?, ?, ?)",
                [(m.kind, m.name, m.point.lat, m.point.lon) for m in city.landmarks],
            )

    def load(self) -> CityData:
        if not self._path.exists():
            raise FileNotFoundError(f"No city data at {self._path}. Run: geo-advisor import")
        with closing(sqlite3.connect(self._path)) as db:
            places = tuple(
                Place(id_, Category(category), name, Point(lat, lon), *details)
                for id_, category, name, lat, lon, *details in db.execute(
                    "SELECT id, category, name, lat, lon, cuisine, opening_hours, brand, website "
                    "FROM places"
                )
            )
            population = tuple(
                PopulationCell(id_, Point(lat, lon), residents, parse_shares(shares))
                for id_, lat, lon, residents, shares in db.execute(
                    "SELECT id, lat, lon, residents, ground_shares FROM population"
                )
            )
            landmarks = tuple(
                Landmark(GroundKind(kind), name, Point(lat, lon))
                for kind, name, lat, lon in db.execute("SELECT kind, name, lat, lon FROM landmarks")
            )
        return CityData(places, population, landmarks)


def parse_shares(text: str) -> dict[GroundKind, float]:
    return {GroundKind(kind): share for kind, share in json.loads(text).items()}
