# Catalog quote service

Requires Python 3.11 or newer. Run commands from this directory.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
```

Run the demonstration:

```bash
catalog-demo quote NOTEBOOK --customer guest
catalog-demo quote NOTEBOOK --customer member --coupon WELCOME
catalog-demo scenario --json
```

Run tests:

```bash
python -m pytest
python -m pytest tests/test_quotes.py -v
```

Run without installing the console entry point:

```bash
PYTHONPATH=src python -m catalog_service.cli scenario --json
```
