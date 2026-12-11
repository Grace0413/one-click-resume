# Dispatch quote service

A fulfillment platform offers delivery estimates to merchant checkout pages. Merchants select a service level, provide parcel weight, and may submit a delivery credit. Prices are integer cents. The application serves multiple requests during a worker's lifetime.

Support reports that delivery prices sometimes become too low after a checkout applies a credit. Retrying an ordinary checkout can produce a different price, even though the parcel and service level have not changed. The issue was observed without simultaneous requests or changes to the service catalog.

A reported sequence uses the standard service and a 1,000 gram parcel:

1. An ordinary checkout receives a 700 cent estimate.
2. A checkout with a 200 cent delivery credit should receive a 500 cent estimate.
3. Another ordinary checkout should still receive a 700 cent estimate.

Each response must describe only the adjustments applicable to that checkout. Previously returned responses must retain their original values. Credits cannot make the total negative. The express service has a 1,000 cent base charge; standard has a 500 cent base charge. Both add 200 cents per started kilogram. Express also has a 150 cent handling charge. Unknown services and malformed requests return explicit errors.

Investigate the reported behavior, make a small maintainable correction, and add regression coverage for the behavior you consider relevant. Existing public request and response formats should continue to work.

## Running tests

From this exercise directory (`mock-03`):

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
python -m pytest -q
```

If you already have pytest installed, run `python -m pytest -q` directly from this directory. All data is in memory; no network or external services are required.
