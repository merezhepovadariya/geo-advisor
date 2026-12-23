from geo_advisor.application.ports import CityRepository, CitySource, HexGrid
from geo_advisor.domain.models import CityData
from geo_advisor.domain.population import distribute_population


class ImportCity:
    """Loads raw data, estimates population and stores the result."""

    def __init__(
        self, source: CitySource, repository: CityRepository, grid: HexGrid, total_residents: int
    ) -> None:
        self._source = source
        self._repository = repository
        self._grid = grid
        self._total_residents = total_residents

    def run(self) -> CityData:
        raw = self._source.load()
        population = distribute_population(
            raw.buildings,
            self._total_residents,
            self._grid.cell_of,
            self._grid.center_of,
            self._grid.covered_share(raw.non_commercial_areas),
        )
        city = CityData(places=raw.places, population=population)
        self._repository.save(city)
        return city
