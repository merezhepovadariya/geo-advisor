from pathlib import Path
from typing import Annotated, Any, Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from geo_advisor.application.city_service import CityService
from geo_advisor.application.find_competitors import FindCompetitors
from geo_advisor.application.ports import Advisor, AdvisorUnavailable, ChatTurn, HexGrid
from geo_advisor.domain.competitors import Competitor
from geo_advisor.domain.gap_analysis import LocationReport
from geo_advisor.domain.geometry import Point
from geo_advisor.domain.models import Category

INDEX_PAGE = Path(__file__).parent / "web" / "index.html"


class PointBody(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)


class TurnBody(BaseModel):
    role: Literal["user", "assistant"]
    text: str = Field(min_length=1, max_length=8000)


class ChatBody(BaseModel):
    conversation: list[TurnBody] = Field(min_length=1, max_length=40)
    selected: PointBody | None = None


def create_app(
    city: CityService, find_competitors: FindCompetitors, grid: HexGrid, advisor: Advisor
) -> FastAPI:
    app = FastAPI(title="Geo Advisor")

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(INDEX_PAGE)

    @app.get("/api/heatmap/{category}")
    def heatmap(category: Category) -> dict[str, Any]:
        """Every populated cell as GeoJSON, for colouring the map."""
        return {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "geometry": {
                        "type": "Polygon",
                        "coordinates": [closed_ring(grid.boundary_of(cell_id))],
                    },
                    "properties": report_json(report)
                    | {"can_open": city.can_open(category, cell_id)},
                }
                for cell_id, report in city.reports_by_cell(category).items()
            ],
        }

    @app.get("/api/gaps/{category}")
    def gaps(
        category: Category, limit: Annotated[int, Query(ge=1, le=50)] = 5
    ) -> list[dict[str, Any]]:
        return [report_json(report) for report in city.find_gaps(category, limit)]

    @app.get("/api/competitors/{category}")
    def competitors(
        category: Category,
        lat: Annotated[float, Query(ge=-90, le=90)],
        lon: Annotated[float, Query(ge=-180, le=180)],
    ) -> dict[str, Any]:
        """Existing places in walking distance of a point, nearest first."""
        found = find_competitors.around(category, Point(lat, lon))
        return {
            "total": found.total,
            "residents": found.residents,
            "residents_per_outlet": found.residents_per_outlet,
            "is_live": found.is_live,
            "warning": found.warning,
            "nearest": [competitor_json(competitor) for competitor in found.nearest],
        }

    @app.post("/api/chat")
    def chat(body: ChatBody) -> dict[str, str]:
        conversation = [ChatTurn(turn.role, turn.text) for turn in body.conversation]
        selected = Point(body.selected.lat, body.selected.lon) if body.selected else None
        try:
            return {"answer": advisor.answer(conversation, selected)}
        except AdvisorUnavailable as error:
            raise HTTPException(status_code=503, detail=str(error)) from error

    return app


def competitor_json(competitor: Competitor) -> dict[str, Any]:
    profile = competitor.profile
    return {
        "name": competitor.name,
        "address": competitor.address,
        "lat": competitor.point.lat,
        "lon": competitor.point.lon,
        "distance_m": competitor.distance_m,
        "strength": profile.strength,
        "branches": profile.branches,
        "has_website": profile.has_website,
        "rating": profile.rating,
        "ratings_count": profile.ratings_count,
        "chain": profile.chain,
    }


def report_json(report: LocationReport) -> dict[str, Any]:
    return {
        "lat": report.point.lat,
        "lon": report.point.lon,
        "residents": report.residents,
        "competitors": report.competitors,
        "competitors_by_strength": report.competitors_by_strength,
        "nearest_competitor_m": report.nearest_competitor_m,
        "residents_per_outlet": report.residents_per_outlet,
        "score": report.score,
        "attractions": [{"kind": m.kind, "name": m.name} for m in report.attractions],
        "is_well_mapped": report.is_well_mapped,
    }


def closed_ring(points: list[Point]) -> list[list[float]]:
    """GeoJSON wants [lon, lat] and the first point repeated at the end."""
    return [[p.lon, p.lat] for p in [*points, points[0]]]
