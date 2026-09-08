import json
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

from src.receipt_parser import (
    Receipt,
    format_receipt,
    load_receipts,
    main,
    parse_receipt,
    select_receipts,
)
from src.store import failed_receipts, init_db, upsert_receipts


class ParseReceiptTests(unittest.TestCase):
    def test_parses_hex_values_and_logs(self):
        receipt = parse_receipt({
            'transactionHash': '0xabc',
            'status': '0x0',
            'gasUsed': '0x5208',
            'blockNumber': '0x10',
            'contractAddress': '0xdead',
            'logs': [{'index': 0}],
        })
        self.assertEqual(receipt.status, 'failed')
        self.assertEqual(receipt.gas_used, 21000)
        self.assertEqual(receipt.log_count, 1)
        self.assertEqual(receipt.block_number, 16)
        self.assertEqual(receipt.contract_address, '0xdead')

    def test_missing_hash_raises(self):
        with self.assertRaises(ValueError):
            parse_receipt({'gasUsed': 1})

    def test_unknown_status(self):
        receipt = parse_receipt({'transactionHash': '0x1', 'gasUsed': '1', 'status': 'pending', 'logs': []})
        self.assertEqual(receipt.status, 'unknown')

    def test_select_failed_only(self):
        receipts = [Receipt('0x1', 'success', 1, 0), Receipt('0x2', 'failed', 2, 1)]
        self.assertEqual([item.tx_hash for item in select_receipts(receipts, True)], ['0x2'])

    def test_format_includes_block_and_contract(self):
        text = format_receipt(Receipt('0x1', 'failed', 21000, 2, 7, '0xdead'))
        self.assertIn('gas=21000', text)
        self.assertIn('logs=2', text)
        self.assertIn('block=7', text)
        self.assertIn('contract=0xdead', text)


class LoadReceiptTests(unittest.TestCase):
    def test_loads_array_and_wrapped_object(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'receipts.json'
            path.write_text(json.dumps({'receipts': [{'transactionHash': '0x1'}]}), encoding='utf-8')
            self.assertEqual(len(load_receipts(path)), 1)
            path.write_text(json.dumps([{'transactionHash': '0x2'}]), encoding='utf-8')
            self.assertEqual(load_receipts(path)[0]['transactionHash'], '0x2')

    def test_rejects_scalar_payload(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'receipts.json'
            path.write_text('42', encoding='utf-8')
            with self.assertRaises(ValueError):
                load_receipts(path)


class StoreTests(unittest.TestCase):
    def test_round_trip_and_failed_query(self):
        with tempfile.TemporaryDirectory() as temp:
            connection = init_db(Path(temp) / 'receipts.sqlite')
            try:
                count = upsert_receipts(connection, [
                    Receipt('0x1', 'success', 21000, 0, 10),
                    Receipt('0x2', 'failed', 50000, 2, 11, '0xabc'),
                ])
                self.assertEqual(count, 2)
                self.assertEqual(len(failed_receipts(connection)), 1)
                upsert_receipts(connection, [Receipt('0x2', 'failed', 51000, 3, 11, '0xabc')])
                rows = failed_receipts(connection)
                self.assertEqual(rows[0][3], 51000)
                self.assertEqual(rows[0][4], 3)
            finally:
                connection.close()


class MainTests(unittest.TestCase):
    def test_failed_only_output(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'receipts.json'
            path.write_text(json.dumps([
                {'transactionHash': '0x1', 'gasUsed': '0x5208', 'status': '0x1', 'logs': []},
                {'transactionHash': '0x2', 'gasUsed': 50000, 'status': '0x0', 'logs': [{'index': 0}]},
            ]), encoding='utf-8')
            buffer = StringIO()
            with redirect_stdout(buffer):
                code = main([str(path), '--failed-only'])
            self.assertEqual(code, 0)
            output = buffer.getvalue()
            self.assertIn('0x2', output)
            self.assertNotIn('0x1', output)
