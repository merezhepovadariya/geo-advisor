"""Composition root: the only place where concrete implementations are chosen."""

from geo_advisor.application.city_service import CityService
from geo_advisor.application.import_city import ImportCity
from geo_advisor.application.ports import Advisor, HexGrid
from geo_advisor.config import Config
from geo_advisor.infrastructure.claude_advisor import ClaudeAdvisor
from geo_advisor.infrastructure.h3_grid import H3Grid
from geo_advisor.infrastructure.known_places_source import KnownPlacesSource
from geo_advisor.infrastructure.osm_source import OsmFileSource
from geo_advisor.infrastructure.sqlite_repository import SqliteCityRepository
from geo_advisor.infrastructure.store_list_source import StoreListSource


def build_import(config: Config) -> ImportCity:
    return ImportCity(
        source=OsmFileSource(config.osm_url, config.osm_file, config.city_relation_id),
        repository=SqliteCityRepository(config.database),
        grid=H3Grid(),
        total_residents=config.total_residents,
        better_places=[
            StoreListSource(config.store_list_url, config.store_list_file),
            KnownPlacesSource(),
        ],
    )


def build_city_service(config: Config) -> CityService:
    return CityService(SqliteCityRepository(config.database).load())


def build_grid() -> HexGrid:
    return H3Grid()


def build_advisor(city: CityService) -> Advisor:
    return ClaudeAdvisor(city)
