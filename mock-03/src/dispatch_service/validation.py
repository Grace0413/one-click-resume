from .models import QuoteRequest


def parse_request(payload: dict) -> QuoteRequest:
    service = payload.get("service")
    if not isinstance(service, str) or not service.strip():
        raise ValueError("service must be a nonempty string")
    weight = payload.get("weight_grams")
    if type(weight) is not int or not 0 < weight <= 30000:
        raise ValueError("weight_grams must be an integer between 1 and 30000")
    credit = payload.get("credit_cents", 0)
    if type(credit) is not int or credit < 0:
        raise ValueError("credit_cents must be a nonnegative integer")
    return QuoteRequest(service.strip(), weight, credit)
