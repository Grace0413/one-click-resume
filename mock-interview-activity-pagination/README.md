# Support activity service

Use Python 3.11 or newer. Run these commands from this directory.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
```

Run the local demonstration:

```bash
activity-demo list --account north --limit 3 --all-pages
activity-demo list --account north --limit 30
activity-demo list --account north --limit 3 --json
```

Run tests:

```bash
python -m pytest
python -m pytest tests/test_listing.py -v
```

Without installing the console command, run the demo with:

```bash
PYTHONPATH=src python -m activity_service.cli list --account north --limit 3 --all-pages
```
