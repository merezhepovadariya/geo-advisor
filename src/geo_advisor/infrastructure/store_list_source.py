"""Reads outlets that a chain publishes on its own site as schema.org markup."""

import json
import re
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from geo_advisor.domain.geometry import Point
from geo_advisor.domain.models import Category, Place
from geo_advisor.infrastructure.download import download_once

JSON_LD = re.compile(r"<script[^>]*application/ld\+json[^>]*>(.*?)</script>", re.DOTALL)
CATEGORY_BY_TYPE = {"Pharmacy": Category.PHARMACY}


class StoreListSource:
    def __init__(self, url: str, file: Path) -> None:
        self._url = url
        self._file = file

    def load(self) -> tuple[Place, ...]:
        download_once(self._url, self._file)
        places = parse_stores(self._file.read_text(encoding="utf-8"))
        if not places:
            raise ValueError(f"No stores found at {self._url}: the page may have changed")
        return places


def parse_stores(page: str) -> tuple[Place, ...]:
    stores = (store for block in JSON_LD.findall(page) for store in find_stores(json.loads(block)))
    return tuple(
        Place(
            id=store["url"],
            category=CATEGORY_BY_TYPE[store["@type"]],
            name=store["name"],
            point=Point(float(store["geo"]["latitude"]), float(store["geo"]["longitude"])),
            website=store["url"],
        )
        for store in stores
    )


def find_stores(node: Any) -> Iterator[dict[str, Any]]:
    if isinstance(node, dict):
        if node.get("@type") in CATEGORY_BY_TYPE and "geo" in node:
            yield node
        node = list(node.values())
    if isinstance(node, list):
        for child in node:
            yield from find_stores(child)
