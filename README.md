# tx-receipt-parser

Tx Receipt Parser reads Ethereum-style transaction receipt JSON and reports the gas used, log count, block number, and failure status for each receipt. It is a small stdlib-only tool intended for local inspection and regression fixtures.

## Quick start

Run the parser against the bundled sample:

python src/receipt_parser.py data/sample_receipts.json --failed-only

Sample output:

0x4a2b... status=failed gas=50000 logs=1 block=17 contract=0x...bb

Use the optional SQLite store when the same receipts are inspected repeatedly:

python src/receipt_parser.py data/sample_receipts.json --db receipts.sqlite

## Input model

The input file may be a JSON array of receipt objects or an object with a `receipts` array. Each receipt is normalized to a small record with these fields:

- `transactionHash`: required string identifier.
- `status`: `0x1` or `1` means success; `0x0` or `0` means failure.
- `gasUsed`: decimal integer or hexadecimal string.
- `logs`: array; only its length is used.
- `blockNumber`: optional integer or hexadecimal string.
- `contractAddress`: optional string.

Missing hashes and missing gas values are rejected before any output is produced.

## CLI reference

```
receipt PATH [--failed-only] [--db PATH]
```

| Flag | Effect |
| --- | --- |
| `PATH` | Receipt JSON file to read. |
| `--failed-only` | Print only receipts whose normalized status is `failed`. |
| `--db PATH` | Create or update a SQLite database with parsed summaries. |

The process exits with `0` on success, `2` for input or parse errors, and `3` for database errors.

## Output format

Each selected receipt is printed as one line:

```
<transactionHash> status=<status> gas=<gasUsed> logs=<count> block=<number> [contract=<address>]
```

The `contract` field appears only when the input supplies a non-empty `contractAddress`.

## SQLite store

When `--db` is present, the parser writes one row per transaction hash into the `receipts` table. Re-importing the same file updates gas, log count, block number, and contract address instead of creating duplicates.

## Development and tests

The project uses only the Python standard library. Run the test suite from the repository root:

python -m unittest discover -s tests -v

A clone for local work:

git clone https://github.com/erti1o/tx-receipt-parser

## Limitations

The parser does not verify signatures, decode event topics, or contact a node. It treats the receipt file as trusted input and validates only the fields needed for summary output.
