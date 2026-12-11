"""Local command-line adapter."""

import argparse
import json
import sys

from .bootstrap import demo_application
from .config import Config
from .errors import ActivityError
from .models import ListRequest, ListResponse


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(prog="activity-demo")
    commands = result.add_subparsers(dest="command", required=True)
    listing = commands.add_parser("list", help="list account activity")
    listing.add_argument("--account", default="north")
    listing.add_argument("--limit", type=int)
    listing.add_argument("--kind", action="append", default=[])
    listing.add_argument("--include-internal", action="store_true")
    listing.add_argument("--since", type=int)
    listing.add_argument("--all-pages", action="store_true")
    listing.add_argument("--json", action="store_true", dest="as_json")
    return result


def print_page(page: ListResponse, number: int, as_json: bool) -> None:
    if as_json:
        print(json.dumps({"page": number, **page.to_dict()}))
        return
    print(f"Page {number}")
    for item in page.items:
        print(f"  {item.id} | {item.occurred_at} | {item.actor}: {item.summary}")
    if not page.items:
        print("  No activity")
    print("  More activity available" if page.next_token else "  End of history")


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        app = demo_application(Config.from_env())
        token = None
        for page_number in range(1, 101):
            request = ListRequest(args.account, args.limit, token, tuple(args.kind),
                                  args.include_internal, args.since)
            page = app.service.list_activity(request)
            print_page(page, page_number, args.as_json)
            if not args.all_pages or page.next_token is None:
                return 0
            token = page.next_token
        print("demo traversal exceeded 100 pages", file=sys.stderr)
        return 2
    except (ActivityError, ValueError) as error:
        print(str(error), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
