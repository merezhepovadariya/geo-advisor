"""Runs the whole advisor against a fake Claude API, so no key or money is needed."""

import json

import anthropic
import httpx2
import pytest

from geo_advisor.application.city_service import CityService
from geo_advisor.application.ports import AdvisorUnavailable, ChatTurn
from geo_advisor.domain.geometry import Point
from geo_advisor.domain.models import Category, CityData, Place
from geo_advisor.infrastructure.claude_advisor import ClaudeAdvisor

POINT = Point(43.24, 76.91)
QUESTION = [ChatTurn("user", "Где кофе?")]


def message(stop_reason, *content):
    return {
        "id": "msg_1",
        "type": "message",
        "role": "assistant",
        "model": "claude-opus-5-6",
        "content": list(content),
        "stop_reason": stop_reason,
        "stop_sequence": None,
        "usage": {"input_tokens": 1, "output_tokens": 1},
    }


def advisor_with(replies, requests):
    def handle(request):
        requests.append(json.loads(request.content))
        return httpx2.Response(200, json=replies[len(requests) - 1])

    client = anthropic.Anthropic(
        api_key="test",
        http_client=anthropic.DefaultHttpxClient(transport=httpx2.MockTransport(handle)),
    )
    city = CityService(CityData((Place("n1", Category.CAFE, "Кофе", POINT),), ()))
    return ClaudeAdvisor(city, client)


def test_answer_is_built_from_tool_results():
    call = {
        "type": "tool_use",
        "id": "toolu_1",
        "name": "find_places",
        "input": {"category": "cafe", "lat": POINT.lat, "lon": POINT.lon},
    }
    requests = []
    advisor = advisor_with(
        [message("tool_use", call), message("end_turn", {"type": "text", "text": "Рядом «Кофе»."})],
        requests,
    )
    assert advisor.answer(QUESTION, POINT) == "Рядом «Кофе»."
    assert "43.24000, 76.91000" in json.dumps(requests[0]["messages"])
    tool_result = requests[1]["messages"][-1]["content"][0]
    assert tool_result["tool_use_id"] == "toolu_1"
    assert "Кофе" in json.dumps(tool_result, ensure_ascii=False)


def test_unfinished_answer_is_not_shown():
    advisor = advisor_with([message("refusal")], [])
    with pytest.raises(AdvisorUnavailable, match="refusal"):
        advisor.answer(QUESTION, None)


def test_missing_credentials_are_explained():
    client = anthropic.Anthropic(api_key="test")
    client.api_key = None
    client.auth_token = None
    client.credentials = None
    with pytest.raises(AdvisorUnavailable, match="README"):
        ClaudeAdvisor(CityService(CityData((), ())), client).answer(QUESTION, None)
