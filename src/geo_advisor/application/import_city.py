from collections.abc import Sequence

from geo_advisor.application.ports import CityRepository, CitySource, HexGrid, PlaceSource
from geo_advisor.domain.geometry import points_along
from geo_advisor.domain.merging import merge_places
from geo_advisor.domain.models import CityData, Ground, GroundKind, Landmark
from geo_advisor.domain.population import distribute_population


class ImportCity:
    """Loads raw data, estimates population and stores the result."""

    def __init__(
        self,
        source: CitySource,
        repository: CityRepository,
        grid: HexGrid,
        total_residents: int,
        better_places: Sequence[PlaceSource] = (),
    ) -> None:
        self._better_places = better_places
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
            self._ground_shares(raw.grounds),
        )
        places = raw.places
        for source in self._better_places:
            places = merge_places(places, source.load())
        landmarks = tuple(
            Landmark(ground.kind, ground.name, point)
            for ground in raw.grounds
            for point in points_along(ground.outline)
        )
        city = CityData(places=places, population=population, landmarks=landmarks)
        self._repository.save(city)
        return city

    def _ground_shares(self, grounds: tuple[Ground, ...]) -> dict[str, dict[GroundKind, float]]:
        shares: dict[str, dict[GroundKind, float]] = {}
        for kind in GroundKind:
            outlines = [g.outline for g in grounds if g.kind is kind and g.is_area]
            for cell_id, share in self._grid.covered_share(outlines).items():
                shares.setdefault(cell_id, {})[kind] = share
        return shares
