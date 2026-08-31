'''SQLite persistence for parsed receipt summaries.'''

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any, Iterable


SCHEMA = '''
CREATE TABLE IF NOT EXISTS receipts (
    tx_hash TEXT PRIMARY KEY,
    block_number INTEGER,
    status TEXT NOT NULL,
    gas_used INTEGER NOT NULL,
    log_count INTEGER NOT NULL,
    contract_address TEXT
);
'''


def init_db(path: str | Path) -> sqlite3.Connection:
    connection = sqlite3.connect(str(path))
    connection.executescript(SCHEMA)
    return connection


def _row(receipt: Any) -> tuple[Any, ...]:
    return (
        receipt.tx_hash,
        receipt.block_number,
        receipt.status,
        receipt.gas_used,
        receipt.log_count,
        receipt.contract_address,
    )


def upsert_receipts(connection: sqlite3.Connection, receipts: Iterable[Any]) -> int:
    rows = [_row(receipt) for receipt in receipts]
    with connection:
        connection.executemany(
            '''
            INSERT INTO receipts (tx_hash, block_number, status, gas_used, log_count, contract_address)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(tx_hash) DO UPDATE SET
                block_number=excluded.block_number,
                status=excluded.status,
                gas_used=excluded.gas_used,
                log_count=excluded.log_count,
                contract_address=excluded.contract_address
            ''',
            rows,
        )
    return len(rows)


def failed_receipts(connection: sqlite3.Connection) -> list[tuple[Any, ...]]:
    cursor = connection.execute(
        '''
        SELECT tx_hash, block_number, status, gas_used, log_count, contract_address
        FROM receipts WHERE status = 'failed' ORDER BY block_number, tx_hash
        '''
    )
    return cursor.fetchall()
