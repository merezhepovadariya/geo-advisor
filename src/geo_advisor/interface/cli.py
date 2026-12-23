import argparse
from collections import Counter

import uvicorn

from geo_advisor.bootstrap import (
    build_advisor,
    build_city_service,
    build_find_competitors,
    build_grid,
    build_import,
)
from geo_advisor.config import Config
from geo_advisor.domain.models import Category
from geo_advisor.interface.api import create_app


def main() -> None:
    parser = argparse.ArgumentParser(prog="geo-advisor")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("import", help="download OpenStreetMap data and prepare the database")
    gaps = commands.add_parser("gaps", help="show where a business is missing")
    gaps.add_argument("category", type=Category, choices=list(Category))
    gaps.add_argument("--limit", type=int, default=5)
    serve = commands.add_parser("serve", help="start the map and the chat")
    serve.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()

    config = Config()
    if args.command == "import":
        run_import(config)
    elif args.command == "gaps":
        show_gaps(config, args.category, args.limit)
    else:
        city = build_city_service(config)
        app = create_app(city, build_find_competitors(city), build_grid(), build_advisor(city))
        uvicorn.run(app, host="127.0.0.1", port=args.port)


def run_import(config: Config) -> None:
    city = build_import(config).run()
    for category, count in Counter(place.category for place in city.places).most_common():
        print(f"{category:<12} {count}")
    print(f"populated cells: {len(city.population)}")


def show_gaps(config: Config, category: Category, limit: int) -> None:
    for report in build_city_service(config).find_gaps(category, limit):
        print(
            f"{report.point.lat:.5f}, {report.point.lon:.5f}  "
            f"residents ~{report.residents}, competitors {report.competitors}, "
            f"residents per outlet ~{report.residents_per_outlet}, "
            f"nearby: {', '.join(m.name or m.kind for m in report.attractions) or '-'}"
        )
