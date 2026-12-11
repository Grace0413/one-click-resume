# Inconsistent product quotes

Our storefront asks a quote service for product prices. A quote includes the
catalog price, any customer or coupon discount, and a total for the requested
quantity. One long-running service handles requests from many customers.

Support reports that identical requests sometimes produce different prices.
An ordinary customer's quote can also disagree with the catalog after other
customers have used the storefront. The catalog team confirms that no product
price update occurred. Restarting the service temporarily restores expected
quotes. Independent one-off demo commands appear normal.

The candidate repository is in `mock-interview-catalog-cache/`.
Run the commands there. Run the bundled request sequence in one service instance:

```bash
catalog-demo scenario --json
```

Compare with an isolated request:

```bash
catalog-demo quote NOTEBOOK --customer guest --json
```

Restore consistent quoting. With unchanged catalog and customer data, the same
request must produce the same price and adjustments regardless of earlier
requests. Ordinary customers without a coupon must receive the catalog price.
Preserve the advertised discount rules, quantity calculation, currency handling,
validation, and account-independent catalog updates.

The demo uses integer cents: 1000 means USD 10.00. Member customers receive a
10% discount. WELCOME adds 5 percentage points; BULK adds 8 percentage points
when quantity is at least 5. Discounts add together, with a configured cap.
Compute the discount once on the unit catalog price, rounding down to whole
cents, then multiply the discounted unit price by quantity. A coupon that does
not apply to a product or quantity contributes no discount.

Catalog reads are cached to avoid unnecessary repository calls. A cache hit
reuses an available entry; a miss loads it from storage. TTL is how long an entry
remains valid. Catalog updates made through this service should be visible in
the next quote. Keep caching enabled: identical catalog reads should continue
to avoid repository access until expiry or an update. Do not alter public
request or response fields. No database or web server setup is required.

You have 75 minutes. From `mock-interview-catalog-cache/`:

```bash
python -m pip install -e '.[dev]'
python -m pytest
```
