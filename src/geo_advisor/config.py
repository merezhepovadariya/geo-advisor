"""Settings of the city being analysed."""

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
