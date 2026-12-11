from .service import QuoteService
from .validation import parse_request


class Application:
    def __init__(self, service: QuoteService):
        self._service = service

    def handle_quote(self, payload: dict) -> dict:
        try:
            request = parse_request(payload)
            quote = self._service.quote(request)
        except ValueError as error:
            return {"status": 400, "error": str(error)}
        return {
            "status": 200,
            "quote": {
                "service": quote.service,
                "subtotal_cents": quote.subtotal_cents,
                "total_cents": quote.total_cents,
                "adjustments": [
                    {"code": item.code, "amount_cents": item.amount_cents}
                    for item in quote.adjustments
                ],
            },
        }
