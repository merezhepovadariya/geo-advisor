"""Places that people know but the map lacks. Add a line to known_places.csv to report one."""

import csv
from pathlib import Path

from geo_advisor.domain.geometry import Point
from geo_advisor.domain.models import Category, Place

FILE = Path(__file__).with_name("known_places.csv")


class KnownPlacesSource:
    def __init__(self, file: Path = FILE) -> None:
        self._file = file

    def load(self) -> tuple[Place, ...]:
        with self._file.open(encoding="utf-8", newline="") as file:
            return tuple(
                Place(
                    id=f"known:{row['name']}, {row['address']}",
                    category=Category(row["category"]),
                    name=row["name"],
                    point=Point(float(row["lat"]), float(row["lon"])),
                )
                for row in csv.DictReader(file)
            )
