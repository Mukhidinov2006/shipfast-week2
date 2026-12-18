# ShipFast Week 2 implementation notes

## Reproduce the run

Copy the original data directory beside shipfast. Install the requirements from the project root with Python 3.12 and run these commands.

```sh
python -m pip install -r requirements.txt
python -m pytest -q
python mock_api/server.py --no-failures
```

In another terminal run the following command from the same folder.

```sh
python -m shipfast.main --data data --out out --api-url http://127.0.0.1:8000 --api-key dev-key
```

Append `--dsn "$DATABASE_URL"` for PostgreSQL. The database user needs permission to create the schema and table. Omit --no-failures on the server to simulate interruptions.

## How the results were calculated

- T1–T3. Validate grouping before removing punctuation. For example, 1.250 is 1250.00 while 1,25 is 1.25. Convert offset timestamps before stripping the time zone so the delivery date uses the local calendar. Invalid phones remain missing.
- T4. Track one winner per trimmed ID. The fixed ISO update format allows chronological string comparisons. Equal timestamps replace the previous winner. Validate only winners so an invalid correction cannot revive an obsolete record.
- T5–T6. Stream files alphabetically and count malformed entries before checking duplicates. Index the earliest eligible delivery per shipment. Ignore premature scans and suppress cancelled deliveries. Missing promises exclude a delivery from the punctuality denominator while retaining its transit time.
- T7. Retry transient errors only. A 404 moves the rate lookup back one calendar day, up to seven days. Cache successful results under both requested and published dates. Follow customer page pointers until null.
- T8. Start with the carrier list so idle carriers appear. Divide each charge by local currency units per dollar and round the aggregate once. Exclude cancelled shipments even from revenue.
- T9. Parameterized inserts and schema creation share a transaction. The conflict predicate compares incoming and stored timestamps strictly, preventing stale or equal updates.
- T10. Format values at export time so intermediate calculations retain precision.

## Public data verification

35,680 input versions = 5,642 superseded versions + 1,970 rejected rows + 28,068 accepted shipments. Of 113,140 nonblank event lines, 263 were malformed and 3,340 were duplicates, leaving 109,537 events. The API returned 2,500 customers.

All 12 tests passed. Two runs with temporary PostgreSQL retained 28,068 rows and the same row transaction IDs. The integration run used the supplied server with failures disabled. Unit tests simulated network errors, rate limiting and fallback. Hidden grader data was unavailable.
