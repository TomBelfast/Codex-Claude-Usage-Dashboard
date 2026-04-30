import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from account_details import load_account_details, save_account_detail


class AccountDetailsTests(unittest.TestCase):
    def test_save_account_detail_trims_and_persists_expected_fields(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "account-details.json"

            detail = save_account_detail(
                path,
                "codex_1",
                {
                    "email": " owner@example.com ",
                    "password": " secret-pass ",
                    "added_date": "2026-04-30",
                    "purchase_link": "seller.example/order/1",
                    "ignored": "unused",
                },
            )

            self.assertEqual(
                detail,
                {
                    "email": "owner@example.com",
                    "password": "secret-pass",
                    "added_date": "2026-04-30",
                    "purchase_link": "https://seller.example/order/1",
                },
            )
            self.assertEqual(load_account_details(path)["codex_1"], detail)

    def test_save_account_detail_rejects_invalid_added_date(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "account-details.json"

            with self.assertRaisesRegex(ValueError, "added_date"):
                save_account_detail(path, "codex_1", {"added_date": "30/04/2026"})

    def test_load_account_details_ignores_unknown_json_shape(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "account-details.json"
            path.write_text(json.dumps({"bad": []}), encoding="utf-8")

            self.assertEqual(load_account_details(path), {})


if __name__ == "__main__":
    unittest.main()
