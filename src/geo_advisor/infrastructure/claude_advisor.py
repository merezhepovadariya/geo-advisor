import json
from collections.abc import Sequence
from dataclasses import asdict
from typing import Any

import anthropic
from anthropic import beta_tool

from geo_advisor.application.city_service import CityService
from geo_advisor.application.ports import AdvisorUnavailable, ChatTurn
from geo_advisor.domain.chains import CHECKED_ON
from geo_advisor.domain.gap_analysis import LocationReport
from geo_advisor.domain.geometry import Point
from geo_advisor.domain.models import Category

MODEL = "claude-opus-5-6"
MAX_PLACES = 20

SYSTEM_PROMPT = f"""\
You are a city advisor for Almaty, Kazakhstan. You help residents find places nearby and help
business owners see where a type of business is missing. Reply in the user's language, briefly.

Every number and every place name must come from a tool result. Available categories:
{", ".join(Category)}. If asked about another one, say that it is not supported yet.

The user can click a point on the map; its coordinates are given with their message. If the
question depends on a location and there is no point, ask them to click one.

What the data can and cannot tell you:
- Places come from OpenStreetMap, which is incomplete. find_gaps skips poorly mapped areas and
  cells mostly taken by schools, hospitals, parks and similar grounds (coffee houses
  and cafes may open in parks).
  If is_well_mapped is false for a location, say that its competitor count cannot be trusted and
  do not recommend opening there on this data.
- There are no ratings or reviews. Never imply that a place is good; say what is known about it.
- Residents are estimated from the size of residential buildings, so treat them as approximate.
- residents_per_outlet is how many residents within the radius a new outlet would get if they
  were shared equally with existing competitors. Higher means a bigger gap.
- score is residents_per_outlet raised by up to 50% when a landmark in attractions is within 200 m:
  hospitals and clinics help pharmacies; universities, parks, offices and coworkings help coffee
  houses. find_gaps ranks by it. Only residents are counted, so demand from office workers is
  understated.
- coffee means coffee houses and coffee points; cafe means places to eat. They serve different
  customers, so do not count one as a competitor of the other.
- A competitor's strength comes only from its number of branches in the city (1 is a single
  outlet) and whether a website is known. unknown means the map has no name for it, not that it
  is weak.
- Delivery, assortment and price segment are known only for places with a chain field, checked on
  {CHECKED_ON}. An empty value there means not confirmed. Never guess these from the brand. When you
  mention a price segment, give its price_evidence. Do not compare assortment sizes between
  chains: they come from different years and are counted differently.
- Distances are straight-line, not walking routes.

When you recommend where to open a business, name the main reason and say what to check on site
(real competitors, foot traffic, rent). Mention only the limitations that matter for the answer.
"""


class ClaudeAdvisor:
    def __init__(self, city: CityService, client: anthropic.Anthropic | None = None) -> None:
        self._client = client or anthropic.Anthropic()
        self._tools = build_tools(city)

    def answer(self, conversation: Sequence[ChatTurn], selected: Point | None) -> str:
        if not has_credentials(self._client):
            raise AdvisorUnavailable("Не настроен доступ к Claude API, см. README.")
        messages: list[Any] = [{"role": turn.role, "content": turn.text} for turn in conversation]
        if selected is not None:
            messages[-1]["content"] += f"\n\n[Map point: {selected.lat:.5f}, {selected.lon:.5f}]"
        try:
            reply = self._client.beta.messages.tool_runner(
                model=MODEL,
                max_tokens=16000,
                system=SYSTEM_PROMPT,
                tools=self._tools,
                messages=messages,
                max_iterations=10,
                output_config={"effort": "medium"},
                cache_control={"type": "ephemeral"},
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
            ).until_done()
        except anthropic.AuthenticationError as error:
            raise AdvisorUnavailable("Claude API отклонил ключ. Проверьте доступ.") from error
        except anthropic.RateLimitError as error:
            raise AdvisorUnavailable("Слишком много запросов, попробуйте позже.") from error
        except anthropic.APIStatusError as error:
            raise AdvisorUnavailable(f"Claude API вернул ошибку {error.status_code}.") from error
        except anthropic.APIConnectionError as error:
            raise AdvisorUnavailable("Нет связи с Claude API.") from error

        if reply.stop_reason != "end_turn":
            raise AdvisorUnavailable(f"Ответ не завершён ({reply.stop_reason}).")
        return "".join(block.text for block in reply.content if block.type == "text")


def has_credentials(client: anthropic.Anthropic) -> bool:
    return any((client.api_key, client.auth_token, client.credentials))


def build_tools(city: CityService) -> list[Any]:
    """The only ways the model can get facts about the city."""

    @beta_tool
    def find_places(category: Category, lat: float, lon: float, radius_m: int = 1000) -> str:
        """List places of one category around a point, nearest first.

        Args:
            category: Type of place.
            lat: Latitude of the centre.
            lon: Longitude of the centre.
            radius_m: Search radius in metres.
        """
        found = city.places_nearby(Category(category), Point(lat, lon), radius_m)
        places = [
            {
                "name": place.name,
                "distance_m": round(distance),
                "cuisine": place.cuisine,
                "opening_hours": place.opening_hours,
                "website": place.website,
                "branches": city.profile_of(place).branches,
                "strength": city.profile_of(place).strength,
                "chain": asdict(chain) if (chain := city.profile_of(place).chain) else None,
                "lat": place.point.lat,
                "lon": place.point.lon,
            }
            for distance, place in found[:MAX_PLACES]
        ]
        return to_json({"total_found": len(found), "nearest": places})

    @beta_tool
    def analyze_location(category: Category, lat: float, lon: float) -> str:
        """Assess one point for opening a business: residents and competitors in walking distance.

        Args:
            category: Type of business.
            lat: Latitude.
            lon: Longitude.
        """
        return to_json(describe(city.analyze_location(Category(category), Point(lat, lon))))

    @beta_tool
    def find_gaps(
        category: Category, limit: int = 5, lat: float | None = None, lon: float | None = None
    ) -> str:
        """Find the areas where a business is missing most, best first.

        Args:
            category: Type of business.
            limit: How many areas to return.
            lat: Latitude, to search only within 3 km of a point. Omit for the whole city.
            lon: Longitude, given together with lat.
        """
        near = Point(lat, lon) if lat is not None and lon is not None else None
        return to_json([describe(r) for r in city.find_gaps(Category(category), limit, near)])

    return [find_places, analyze_location, find_gaps]


def describe(report: LocationReport) -> dict[str, Any]:
    return {
        "lat": round(report.point.lat, 5),
        "lon": round(report.point.lon, 5),
        "radius_m": report.radius_m,
        "residents": report.residents,
        "competitors": report.competitors,
        "competitors_by_strength": report.competitors_by_strength,
        "nearest_competitor_m": report.nearest_competitor_m,
        "residents_per_outlet": report.residents_per_outlet,
        "score": report.score,
        "attractions": [{"kind": m.kind, "name": m.name} for m in report.attractions],
        "mapped_places": report.mapped_places,
        "is_well_mapped": report.is_well_mapped,
    }


def to_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False)
