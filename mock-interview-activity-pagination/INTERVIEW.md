# Missing activity in account history

The support console combines ticket changes and customer messages into an
account's activity history. Agents load a few entries at a time, then click
“Load more.” An export uses the same service to request a larger page.

Support reports that the paged view sometimes leaves out entries that are
present in an export. Other accounts appear unaffected. The missing entries
exist in storage, and restarting the paged view produces the same outcome.

Reproduce with the bundled account history:

```bash
activity-demo list --account north --limit 3 --all-pages
activity-demo list --account north --limit 30
```

Make pagination reliable. For unchanged data and filters, following continuation
tokens must return exactly the same entries in the same order as one sufficiently
large request. Each eligible entry must appear exactly once. Fill pages to the
requested limit when enough entries remain, and return a continuation token only
when another entry remains. Preserve the existing display order, account
isolation, filters, and validation behavior. Page sizes may change between calls.

A continuation token is an opaque string returned by the service. The caller
passes it unchanged into the next request. A session preserves the selected
history for a traversal; new events need not appear in an existing session.
Expired or evicted sessions require the caller to restart. An event's occurrence
time is when it happened; its receipt time is when it entered our system.

Keep the public request and response fields intact. Internal representations may
change. Previously issued tokens do not need to survive a service upgrade.
No web server, database, or networking setup is required.

You have 75 minutes. From this directory:

```bash
python -m pip install -e '.[dev]'
python -m pytest
```
