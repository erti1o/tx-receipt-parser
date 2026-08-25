'''Parse transaction receipts and summarize gas usage and log counts.'''

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable


@dataclass(frozen=True)
class Receipt:
    tx_hash: str
    status: str
    gas_used: int
    log_count: int
    block_number: int | None = None
    contract_address: str | None = None


def _as_int(value: Any, field: str) -> int:
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        text = value.strip()
        if not text:
            raise ValueError(f'{field} is empty')
        try:
            return int(text, 16) if text.lower().startswith('0x') else int(text, 10)
        except ValueError as exc:
            raise ValueError(f'{field} is not an integer: {value!r}') from exc
    raise ValueError(f'{field} has unsupported type: {type(value).__name__}')


def _normalize_status(value: Any) -> str:
    if isinstance(value, bool):
        return 'success' if value else 'failed'
    if isinstance(value, int):
        return 'success' if value == 1 else 'failed' if value == 0 else 'unknown'
    if isinstance(value, str):
        text = value.strip().lower()
        if text in {'0x1', '1', 'success', 'true'}:
            return 'success'
        if text in {'0x0', '0', 'failed', 'false'}:
            return 'failed'
    return 'unknown'


def _records(payload: Any) -> list[dict[str, Any]]:
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        for key in ('receipts', 'result'):
            value = payload.get(key)
            if isinstance(value, list):
                return value
    raise ValueError('receipt JSON must be an array or an object with a receipts array')


def load_receipts(path: str | Path) -> list[dict[str, Any]]:
    with Path(path).open('r', encoding='utf-8') as handle:
        return _records(json.load(handle))


def parse_receipt(record: dict[str, Any]) -> Receipt:
    tx_hash = record.get('transactionHash') or record.get('txHash') or record.get('hash')
    if not isinstance(tx_hash, str) or not tx_hash.strip():
        raise ValueError('receipt is missing transactionHash')
    gas_raw = record.get('gasUsed', record.get('gas_used'))
    if gas_raw is None:
        raise ValueError(f'receipt {tx_hash} is missing gasUsed')
    logs = record.get('logs') or []
    if not isinstance(logs, list):
        raise ValueError(f'receipt {tx_hash} has non-list logs')
    block_raw = record.get('blockNumber')
    contract = record.get('contractAddress')
    return Receipt(
        tx_hash=tx_hash.strip(),
        status=_normalize_status(record.get('status')),
        gas_used=_as_int(gas_raw, 'gasUsed'),
        log_count=len(logs),
        block_number=_as_int(block_raw, 'blockNumber') if block_raw is not None else None,
        contract_address=contract.strip() if isinstance(contract, str) and contract.strip() else None,
    )


def parse_receipts(records: Iterable[dict[str, Any]]) -> list[Receipt]:
    return [parse_receipt(record) for record in records]


def format_receipt(receipt: Receipt) -> str:
    block = '?' if receipt.block_number is None else str(receipt.block_number)
    parts = [
        receipt.tx_hash,
        f'status={receipt.status}',
        f'gas={receipt.gas_used}',
        f'logs={receipt.log_count}',
        f'block={block}',
    ]
    if receipt.contract_address:
        parts.append(f'contract={receipt.contract_address}')
    return ' '.join(parts)


def select_receipts(receipts: Iterable[Receipt], failed_only: bool) -> list[Receipt]:
    items = list(receipts)
    if failed_only:
        return [item for item in items if item.status == 'failed']
    return items


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog='receipt', description='Summarize transaction receipts.')
    parser.add_argument('path', help='JSON file containing receipts')
    parser.add_argument('--failed-only', action='store_true', help='print only failed receipts')
    parser.add_argument('--db', help='optional SQLite database for parsed receipts')
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        records = load_receipts(args.path)
        receipts = parse_receipts(records)
    except (OSError, ValueError) as exc:
        print(f'receipt: {exc}', file=sys.stderr)
        return 2
    if args.db:
        try:
            try:
                from .store import init_db, upsert_receipts
            except ImportError:
                from store import init_db, upsert_receipts
            connection = init_db(args.db)
            try:
                upsert_receipts(connection, receipts)
            finally:
                connection.close()
        except Exception as exc:
            print(f'receipt: database error: {exc}', file=sys.stderr)
            return 3
    selected = select_receipts(receipts, args.failed_only)
    for receipt in selected:
        print(format_receipt(receipt))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
