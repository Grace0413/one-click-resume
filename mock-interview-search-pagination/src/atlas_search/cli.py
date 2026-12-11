"""Command-line adapter for the local service."""

import argparse
import json
import sys

from .bootstrap import demo_application
from .config import SearchConfig
from .errors import SearchError
from .models import SearchRequest, SearchResponse


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(prog="atlas-search")
    commands = result.add_subparsers(dest="command", required=True)
    search = commands.add_parser("search", help="search demo workspace articles")
    search.add_argument("query")
    search.add_argument("--user", default="alex", choices=("alex", "sam", "guest"))
    search.add_argument("--workspace", default="acme")
    search.add_argument("--limit", type=int, default=None)
    search.add_argument("--tag", action="append", default=[])
    search.add_argument("--locale", default="en")
    search.add_argument("--all-pages", action="store_true")
    search.add_argument("--json", action="store_true", dest="as_json")
    return result


def print_page(page: SearchResponse, number: int, as_json: bool) -> None:
    if as_json:
        print(json.dumps({"page": number, **page.to_dict()}, ensure_ascii=False))
        return
    print(f"Page {number}")
    for item in page.items:
        print(f"  {item.id}: {item.title} ({item.score:.2f})")
        print(f"    {item.snippet}")
    if not page.items:
        print("  No results")
    print("  More results available" if page.next_cursor else "  End of results")


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        application = demo_application(SearchConfig.from_env())
        cursor = None
        page_number = 1
        while True:
            request = SearchRequest(args.user, args.workspace, args.query,
                                    args.limit, cursor, tuple(args.tag), args.locale)
            page = application.service.search(request)
            print_page(page, page_number, args.as_json)
            if not args.all_pages or page.next_cursor is None:
                return 0
            cursor = page.next_cursor
            page_number += 1
            if page_number > 100:
                print("search traversal exceeded the demo page limit", file=sys.stderr)
                return 2
    except (SearchError, ValueError) as error:
        print(str(error), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
