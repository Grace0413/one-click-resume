from dataclasses import replace
import pytest
from catalog_service.bootstrap import build_application
from catalog_service.config import Config
from catalog_service.errors import CustomerNotFound, InvalidRequest, ProductNotFound, ProductUnavailable
from catalog_service.models import Customer, Product, QuoteRequest
from catalog_service.promotions import Coupon


def test_guest_quote(app):
    quote = app.service.quote(QuoteRequest('NOTEBOOK', 'guest', quantity=3))
    assert (quote.catalog_cents, quote.unit_cents, quote.total_cents) == (1000, 1000, 3000)
    assert quote.adjustments == ()


def test_member_quote(app):
    quote = app.service.quote(QuoteRequest('NOTEBOOK', 'member', quantity=2))
    assert (quote.unit_cents, quote.total_cents) == (900, 1800)
    assert [value.code for value in quote.adjustments] == ['MEMBER']


def test_guest_quote_after_storefront_activity(app):
    first = app.service.quote(QuoteRequest('NOTEBOOK', 'guest'))
    app.service.quote(QuoteRequest('NOTEBOOK', 'member'))
    app.service.quote(QuoteRequest('MUG', 'guest'))
    last = app.service.quote(QuoteRequest('NOTEBOOK', 'guest'))
    assert (last.unit_cents, last.adjustments) == (first.unit_cents, first.adjustments)


def test_identical_member_requests(app):
    request = QuoteRequest('NOTEBOOK', 'member', coupon='WELCOME')
    first = app.service.quote(request)
    second = app.service.quote(request)
    third = app.service.quote(request)
    first_d = first.to_dict()
    second_d = second.to_dict()
    third_d = third.to_dict()
    # print(first_d)
    # print(second_d)
    for k in first_d:
        if first_d[k] != second_d[k]:
            print(f"key={k} first={first_d[k]} second={second_d[k]} third={third_d[k]}")
    assert second == first


def test_catalog_reads_are_reused(app):
    for _ in range(5):
        assert app.service.quote(QuoteRequest('NOTEBOOK', 'guest')).unit_cents == 1000
    assert app.products.reads == 1
    assert app.cache.stats().hits == 4


def test_normalized_identifiers_share_read(app):
    app.service.quote(QuoteRequest('NOTEBOOK', 'guest'))
    quote = app.service.quote(QuoteRequest(' notebook ', 'guest', currency=' usd '))
    assert (quote.sku, quote.currency) == ('NOTEBOOK', 'USD')
    assert app.products.reads == 1


@pytest.mark.parametrize('customer,coupon,quantity,expected,codes', [
    ('guest', 'WELCOME', 1, 950, ['WELCOME']),
    ('member', 'WELCOME', 1, 850, ['MEMBER', 'WELCOME']),
    ('guest', 'BULK', 4, 1000, []),
    ('guest', 'BULK', 5, 920, ['BULK']),
    ('member', 'BULK', 5, 820, ['MEMBER', 'BULK']),
    ('guest', ' welcome ', 1, 950, ['WELCOME']),
    ('guest', '', 1, 1000, []),
])
def test_advertised_promotions(app, customer, coupon, quantity, expected, codes):
    quote = app.service.quote(QuoteRequest('NOTEBOOK', customer, quantity, coupon=coupon))
    assert quote.unit_cents == expected
    assert quote.total_cents == expected * quantity
    assert [value.code for value in quote.adjustments] == codes


def test_category_limited_coupon(app):
    quote = app.service.quote(QuoteRequest('MUG', 'guest', coupon='DESK'))
    assert quote.unit_cents == 2500
    assert quote.adjustments == ()


def test_rounding_before_quantity(app):
    quote = app.service.quote(QuoteRequest('PEN', 'member', quantity=3))
    assert (quote.unit_cents, quote.total_cents) == (180, 540)


def test_discount_cap():
    app = build_application([Product('A', 'A', 'office', (('USD', 1000),))],
                            [Customer('member', member=True)], coupons=(Coupon('BIG', 80),))
    assert app.service.quote(QuoteRequest('A', 'member', coupon='BIG')).unit_cents == 700


def test_currencies_are_independent(app):
    usd = app.service.quote(QuoteRequest('NOTEBOOK', 'member'))
    eur = app.service.quote(QuoteRequest('NOTEBOOK', 'guest', currency='EUR'))
    assert usd.unit_cents == eur.unit_cents == 900
    assert eur.adjustments == ()
    assert app.products.reads == 2


def test_zero_price(app):
    quote = app.service.quote(QuoteRequest('SAMPLE', 'member', quantity=2))
    assert quote.total_cents == 0


def test_update_refreshes_all_currencies(app):
    app.service.quote(QuoteRequest('NOTEBOOK', 'guest'))
    app.service.quote(QuoteRequest('NOTEBOOK', 'guest', currency='EUR'))
    app.maintenance.update(Product('notebook', 'New notebook', 'office',
                                   (('USD', 1200), ('EUR', 1100))))
    usd = app.service.quote(QuoteRequest('NOTEBOOK', 'guest'))
    eur = app.service.quote(QuoteRequest('NOTEBOOK', 'guest', currency='EUR'))
    assert (usd.unit_cents, eur.unit_cents) == (1200, 1100)
    assert usd.name == 'New notebook'
    assert app.products.reads == 4


def test_update_preserves_other_entries(app):
    app.service.quote(QuoteRequest('MUG', 'guest'))
    app.maintenance.update(Product('NOTEBOOK', 'Notebook', 'office', (('USD', 1200),)))
    app.service.quote(QuoteRequest('MUG', 'guest'))
    assert app.products.reads == 1


def test_expiry(clock):
    app = build_application([Product('A', 'A', 'office', (('USD', 1000),))],
                            [Customer('guest')], Config(cache_ttl=10), clock)
    app.service.quote(QuoteRequest('A', 'guest'))
    clock.advance(10)
    app.service.quote(QuoteRequest('A', 'guest'))
    assert app.products.reads == 2


def test_response_stays_stable(app):
    first = app.service.quote(QuoteRequest('NOTEBOOK', 'guest'))
    app.service.quote(QuoteRequest('NOTEBOOK', 'member'))
    assert first.unit_cents == 1000
    assert first.adjustments == ()


@pytest.mark.parametrize('changes', [
    {'quantity': 0}, {'quantity': -1}, {'quantity': 101}, {'quantity': True},
    {'quantity': 1.5}, {'currency': 'GBP'}, {'sku': ''}, {'sku': 'A B'},
    {'customer_id': ''}, {'coupon': 123}, {'coupon': 'UNKNOWN'},
])
def test_invalid_requests(app, changes):
    with pytest.raises(InvalidRequest):
        app.service.quote(replace(QuoteRequest('NOTEBOOK', 'guest'), **changes))


@pytest.mark.parametrize('quote_request,error', [
    (QuoteRequest('MISSING', 'guest'), ProductNotFound),
    (QuoteRequest('NOTEBOOK', 'missing'), CustomerNotFound),
    (QuoteRequest('NOTEBOOK', 'disabled'), InvalidRequest),
    (QuoteRequest('ARCHIVE', 'guest'), ProductUnavailable),
    (QuoteRequest('PEN', 'guest', currency='EUR'), ProductUnavailable),
])
def test_unavailable_quotes(app, quote_request, error):
    with pytest.raises(error):
        app.service.quote(quote_request)


def test_serialization(app):
    payload = app.service.quote(QuoteRequest('NOTEBOOK', 'member')).to_dict()
    assert payload['adjustments'] == [{'code': 'MEMBER', 'percent': 10}]
    assert payload['catalog_cents'] == 1000
