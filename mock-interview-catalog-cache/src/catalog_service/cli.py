"""Local adapter for isolated quotes and a multi-request scenario."""

import argparse
import json
import sys

from .bootstrap import demo_application
from .config import Config
from .errors import CatalogError
from .models import QuoteRequest, QuoteResponse


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(prog="catalog-demo")
    commands = result.add_subparsers(dest="command", required=True)
    quote = commands.add_parser("quote", help="quote a product in a fresh application")
    quote.add_argument("sku")
    quote.add_argument("--customer", default="guest")
    quote.add_argument("--quantity", type=int, default=1)
    quote.add_argument("--currency", default="USD")
    quote.add_argument("--coupon")
    quote.add_argument("--json", action="store_true", dest="as_json")
    scenario = commands.add_parser("scenario", help="run storefront requests in one process")
    scenario.add_argument("--json", action="store_true", dest="as_json")
    return result


def print_quote(response: QuoteResponse, as_json: bool):
    if as_json:
        print(json.dumps(response.to_dict()))
        return
    print(f"{response.customer_id}: {response.sku} x {response.quantity}")
    print(f"  Catalog: {response.catalog_cents} {response.currency} cents")
    print(f"  Unit: {response.unit_cents}; total: {response.total_cents}")
    for adjustment in response.adjustments:
        print(f"  {adjustment.code}: {adjustment.percent}%")


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        app = demo_application(Config.from_env())
        if args.command == "quote":
            requests = [QuoteRequest(args.sku, args.customer, args.quantity,args.currency, args.coupon)]
        else:
            requests = [
                QuoteRequest("NOTEBOOK", "guest"),
                QuoteRequest("NOTEBOOK", "member"),
                QuoteRequest("MUG", "guest"),
                QuoteRequest("NOTEBOOK", "guest"),
                QuoteRequest("NOTEBOOK", "member"),
                QuoteRequest("NOTEBOOK", "guest", quantity=3),
            ]
        for request in requests:
            print_quote(app.service.quote(request), args.as_json)
        return 0
    except (CatalogError, ValueError) as error:
        print(str(error), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
