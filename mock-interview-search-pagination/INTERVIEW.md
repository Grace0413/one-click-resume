# Search results repeat between pages

Atlas is a workspace knowledge search service. Employees search published
articles, and the service returns ranked results they are allowed to read.
Clients follow opaque continuation tokens to fetch additional pages. The same
service instance handles many users and requests.

Support reports that some employees see the same article again when they click
“More results.” In one report, an employee requested two results at a time and
saw an article from the first page appear again on the second. Other employees
searching the same phrase did not see the issue. A single large request returned
the expected articles.

Using the bundled demo data, compare:

```bash
atlas-search search handbook --user alex --limit 2 --all-pages
atlas-search search handbook --user alex --limit 20
```

Make continuation-based search reliable. Following the tokens for a fixed query
and unchanged data should return each eligible article exactly once, in the same
order as a single sufficiently large request. Pages should contain the requested
number of results whenever enough eligible articles remain. A continuation token
should be returned only when another eligible result remains. Existing query,
access-control, ranking, and token-validation behavior must be preserved.

The API must continue to support different page sizes between requests. Existing
snapshot expiration rules apply; live updates do not need to be reflected in an
already-started traversal. Do not change the public request or response schema.

You have 75 minutes.

From this directory, install and run:

```bash
python -m pip install -e '.[dev]'
python -m pytest
```
