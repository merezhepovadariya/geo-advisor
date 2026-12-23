import sqlite3
from contextlib import closing
from pathlib import Path

from geo_advisor.domain.geometry import Point
from geo_advisor.domain.models import Category, CityData, Place, PopulationCell

SCHEMA = """
DROP TABLE IF EXISTS places;
DROP TABLE IF EXISTS population;
CREATE TABLE places (
    id TEXT PRIMARY KEY, category TEXT NOT NULL, name TEXT,
    lat REAL NOT NULL, lon REAL NOT NULL, cuisine TEXT, opening_hours TEXT
);
CREATE TABLE population (
    id TEXT PRIMARY KEY, lat REAL NOT NULL, lon REAL NOT NULL, residents REAL NOT NULL,
    non_commercial_share REAL NOT NULL
);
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
                "INSERT INTO places VALUES (?, ?, ?, ?, ?, ?, ?)",
                [
                    (p.id, p.category, p.name, p.point.lat, p.point.lon, p.cuisine, p.opening_hours)
                    for p in city.places
                ],
            )
            db.executemany(
                "INSERT INTO population VALUES (?, ?, ?, ?, ?)",
                [
                    (c.id, c.center.lat, c.center.lon, c.residents, c.non_commercial_share)
                    for c in city.population
                ],
            )

    def load(self) -> CityData:
        if not self._path.exists():
            raise FileNotFoundError(f"No city data at {self._path}. Run: geo-advisor import")
        with closing(sqlite3.connect(self._path)) as db:
            places = tuple(
                Place(id_, Category(category), name, Point(lat, lon), cuisine, hours)
                for id_, category, name, lat, lon, cuisine, hours in db.execute(
                    "SELECT id, category, name, lat, lon, cuisine, opening_hours FROM places"
                )
            )
            population = tuple(
                PopulationCell(id_, Point(lat, lon), residents, share)
                for id_, lat, lon, residents, share in db.execute(
                    "SELECT id, lat, lon, residents, non_commercial_share FROM population"
                )
            )
        return CityData(places, population)
