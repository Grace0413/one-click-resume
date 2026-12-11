# Atlas Search

Requires Python 3.11 or newer. Run commands from this directory.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
```

Run the demo service:

```bash
atlas-search search handbook --user alex --limit 2
atlas-search search handbook --user alex --limit 2 --all-pages
atlas-search search handbook --user alex --limit 2 --json
```

Run tests:

```bash
python -m pytest
python -m pytest tests/test_search.py -v
```
