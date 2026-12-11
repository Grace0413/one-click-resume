import pytest

from dispatch_service import create_application


@pytest.fixture
def app():
    return create_application()


def payload(service="standard", weight=1000, **extra):
    return {"service": service, "weight_grams": weight, **extra}


@pytest.mark.parametrize("weight,total", [(1,700), (1000,700), (1001,900), (30000,6500)])
def test_standard_weight_brackets(app, weight, total):
    result = app.handle_quote(payload(weight=weight))
    assert result["status"] == 200
    assert result["quote"]["total_cents"] == total


def test_express_handling(app):
    quote = app.handle_quote(payload(service="express"))["quote"]
    assert quote["subtotal_cents"] == 1200
    assert quote["total_cents"] == 1350
    assert quote["adjustments"] == [{"code": "handling", "amount_cents": 150}]


def test_credit(app):
    quote = app.handle_quote(payload(credit_cents=200))["quote"]
    assert quote["total_cents"] == 500
    assert quote["adjustments"] == [{"code": "delivery_credit", "amount_cents": -200}]


def test_credit_floor(app):
    assert app.handle_quote(payload(credit_cents=2000))["quote"]["total_cents"] == 0


@pytest.mark.parametrize("fields", [
    {"weight_grams": 0}, {"weight_grams": True},
    {"credit_cents": -1}, {"credit_cents": None}, {"service": ""},
])
def test_invalid_request(app, fields):
    result = app.handle_quote({**payload(), **fields})
    assert result["status"] == 400
    assert result["error"]


def test_unknown_service(app):
    assert app.handle_quote(payload(service="overnight")) == {
        "status": 400, "error": "Unknown service: overnight"
    }


def test_ordinary_checkouts(app):
    first = app.handle_quote(payload())
    assert app.handle_quote(payload()) == first


def test_reported_checkout_sequence(app):
    first = app.handle_quote(payload())
    discounted = app.handle_quote(payload(credit_cents=200))
    last = app.handle_quote(payload())
    assert first["quote"]["total_cents"] == 700
    assert discounted["quote"]["total_cents"] == 500
    assert last == first
