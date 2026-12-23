"""Settings of the city being analysed."""

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class Config:
    osm_url: str = "https://download.geofabrik.de/asia/kazakhstan-latest.osm.pbf"
    osm_file: Path = Path("data/kazakhstan.osm.pbf")
    store_list_url: str = "https://aptekasosklada.kz/pharmacies/almaty"
    store_list_file: Path = Path("data/aptekasosklada.html")
    database: Path = Path("data/city.sqlite")
    city_relation_id: int = 2465058
    """OpenStreetMap relation with the city boundary."""
    total_residents: int = 2_300_000
    """Approximate population of Almaty; only scales the estimate, does not affect ranking."""


def read_secret(name: str, env_file: Path = Path(".env")) -> str | None:
    """A secret from the environment or from the .env file, which is never committed."""
    if value := os.environ.get(name):
        return value
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            key, _, value = line.partition("=")
            if key.strip() == name:
                return value.strip() or None
    return None
